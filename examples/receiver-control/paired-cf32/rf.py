"""Diagnose the original 3205 kHz CF32 and measure signed-IQ orientation and native lock."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import welch
import soundfile as sf

from analog import HERE,ROOT,OUT,am

SRC={'3205':(OUT/'3205000-12k.cf32','e5569bdc82b8d33a6e1691a254593d54f07caa2d879aab082a7aa192a4462712'),
     '6140':(ROOT/'work/dec02-spectrum/simulcast-validation/6140-12k.cf32',
             '0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0')}


def physical(x):
    rate=12000
    output=[]
    for block in x.reshape(-1,10*rate):
        hz,p=welch(block,fs=rate,nperseg=rate,noverlap=rate//2,detrend=False,return_onesided=False)
        hz,p=np.fft.fftshift(hz),np.fft.fftshift(p)
        orientation={}
        for sign in (1,-1):
            offsets=np.arange(-350,351)
            pilots=sign*np.array([750,2250,3000])
            peaks=[]
            for pilot in pilots:
                ix=np.searchsorted(hz,pilot+offsets)
                noise=np.median(p[ix])
                peaks.append(10*np.log10(np.maximum(p[ix],1e-30)/max(noise,1e-30)))
            levels=np.stack(peaks)
            # At each proposed common origin every pilot has at most one Hz error.
            stencil=np.max(np.lib.stride_tricks.sliding_window_view(levels,3,axis=1),axis=2)
            best=int(np.argmax(stencil.min(axis=0)))
            strength=stencil[:,best].tolist()
            orientation[str(sign)]=dict(offset_hz=int(offsets[1:-1][best]),line_to_local_db=strength,passes=min(strength)>=7)
        lag_result={}
        for lag in (249,256,263):
            n=((len(block)-lag)//320)*320
            a=block[:n].reshape(-1,320)
            b=block[lag:lag+n].reshape(-1,320)
            coherence=abs(np.sum(a*np.conj(b),axis=0))/np.sqrt(np.maximum(np.sum(abs(a)**2,axis=0)*np.sum(abs(b)**2,axis=0),1e-30))
            lag_result[str(lag)]=float(np.max(np.convolve(np.tile(coherence,2),np.ones(64)/64,mode='valid')[:320]))
        output.append(dict(orientation=orientation,cyclic_prefix=lag_result))
    return dict(rms=float(np.sqrt(np.mean(abs(x)**2))),complex_peak=float(abs(x).max()),blocks=output,
                line_pass={str(s):sum(row['orientation'][str(s)]['passes'] for row in output) for s in (1,-1)},
                median_cyclic_prefix={str(lag):float(np.median([r['cyclic_prefix'][str(lag)] for r in output])) for lag in (249,256,263)})


def main():
    result={}
    for name,(path,pin) in SRC.items():
        if am.digest(path)!=pin:
            raise ValueError(f'wrong original {name} RF')
        x=np.memmap(path,dtype='<c8',mode='r')
        result[name]=physical(x)
    x=np.memmap(SRC['3205'][0],dtype='<c8',mode='r')
    cases={}
    for n,sign,gain in [('conjugated',-1,1),('higher-level',1,32),('both',-1,32)]:
        pair=np.column_stack((gain*x.real,gain*sign*x.imag)).astype('f4')
        if np.max(abs(pair))>=1:
            raise ValueError('unexpected clipping')
        changed=OUT/(n+'.wav')
        sf.write(changed,pair,12000,subtype='FLOAT')
        dest=OUT/n
        with (OUT/(n+'.log')).open('x') as log:
            subprocess.run([sys.executable,'-B',str(ROOT/'scripts/receive_drm_iq.py'),changed,dest,
                            '--reacquire','--waveform-speech','--refine-music'],stdout=log,stderr=subprocess.STDOUT,check=True)
        report=json.loads((dest/'report.json').read_bytes())
        if report['sample_pairs']!=len(x) or report['consumed_sample_pairs']!=len(x):
            raise ValueError('incomplete original samples')
        cases[n]=dict(status=report['status'],native_rows=report['native_rows'],services=report['services'],
                      rate=report['sample_rate_hz'],sample_pairs=len(x))
    return dict(protocol_sha256=am.digest(HERE/'field-protocol.md'),sources=result,receiver_trials=cases)


if __name__=='__main__':
    am.dump(OUT/'rf.json',main())
