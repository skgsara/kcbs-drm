"""Survey the original IQ passbands for corroborating AM reception without using DRM playback."""
from hashlib import file_digest
from importlib.util import module_from_spec,spec_from_file_location
from math import gcd
from pathlib import Path
import argparse
import json

import numpy as np
from scipy.signal import butter, hilbert, resample_poly, sosfiltfilt
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FILE=ROOT/'examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/receive_am.py'
spec=spec_from_file_location('fixed_am_physics',FILE)
am=module_from_spec(spec)
spec.loader.exec_module(am)
INPUTS={
 'member':(ROOT/'work/dec02-spectrum/nov28-3205-long/3205.wav','bda3f500aaab2032de0e93c493e87650767be1504b29085679cf7082e4b5b952',3205),
 'edogawa':(ROOT/'examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac',
            'e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df',6140)}


def measure(x,rate,offset):
    t=np.arange(len(x))/rate
    tuned=x*np.exp(-2j*np.pi*offset*t)
    bins=np.fft.fftfreq(rate,1/rate)
    search=np.flatnonzero(abs(bins)<=180)
    peaks=[]
    for second in range(1,5):
        power=abs(np.fft.fft(tuned[second*rate:(second+1)*rate]*np.hanning(rate)))
        peaks.append(float(bins[search[np.argmax(power[search])]]))
    residual=float(np.median(peaks))
    div=gcd(rate,am.FS)
    base=resample_poly(tuned*np.exp(-2j*np.pi*residual*t),am.FS//div,rate//div)
    carrier=am.filt(base,12,'lowpass')
    aligned=base*np.conj(carrier)/np.maximum(abs(carrier),1e-30)
    audio=am.filt(aligned,(70,5200),'bandpass')
    side=hilbert(audio.imag).imag
    upper,lower=audio.real-side,audio.real+side
    combined=am.filt((upper+lower)*.5,(100,3400),'bandpass')
    ix=slice(2*am.FS,4*am.FS)
    data=am.check_region(upper[ix],lower[ix],combined[ix],carrier[ix],base[ix])
    return dict(residual_hz=residual,residuals_hz=peaks,**data)


def controls():
    results={}
    for rate in (44100,48000):
        rng=np.random.default_rng(rate)
        t=np.arange(6*rate)/rate
        noise=rng.normal(size=len(t))+1j*rng.normal(size=len(t))
        speech=sosfiltfilt(butter(4,(250,3200),btype='bandpass',fs=rate,output='sos'),rng.normal(size=len(t)))
        signal=(1+.28*speech/speech.std())*np.exp(2j*np.pi*15073*t)+.15*noise
        good=measure(signal,rate,15000)
        bad=measure(noise,rate,15000)
        if good['residual_hz']!=73 or not good['eligible'] or bad['eligible']:
            raise ValueError('AM channelizer failed an authored independent control')
        results[rate]=dict(authored_modulation=good,independent_noise=bad)
    return results


def scan():
    result={}
    for name,(path,pin,center) in INPUTS.items():
        with path.open('rb') as f:
            if file_digest(f,'sha256').hexdigest()!=pin:
                raise ValueError('unexpected original IQ')
        with sf.SoundFile(path) as f:
            rate=f.samplerate
            offsets=[n*5000 for n in range(-4,5) if 10000<=abs(n*5000)<=rate/2-3500]
            entries={str(k):[] for k in offsets}
            for second in range(8,len(f)//rate-5,26):
                f.seek(second*rate)
                raw=f.read(6*rate,dtype='float32')
                iq=raw[:,0]+1j*raw[:,1]
                for k in offsets:
                    entries[str(k)].append(dict(start_sample=second*rate,**measure(iq,rate,k)))
        summary={}
        for k,rows in entries.items():
            good=[r for r in rows if r['eligible']]
            summary[k]=dict(center_khz=center+int(k)/1000,blocks=len(rows),pass_count=len(good),
                            eligible_seconds=[r['start_sample']/rate+2 for r in good],
                            median_carrier_db=float(np.median([r['carrier_db'] for r in rows])),
                            reaches_next_test=len(good)>=4)
        result[name]=dict(sha256=pin,sample_rate=rate,summary=summary,events=entries)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    result=dict(protocol_sha256=am.digest(HERE/'protocol.md'),controls=controls(),survey=scan())
    am.dump(args.output,result)
