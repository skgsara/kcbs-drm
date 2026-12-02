"""Reconstruct harmonics at the inferred period using each IQ's own coarse band amplitudes."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from predict import BASE, ROOT, WORK, digest, fit, raw, write_json

EDGES=(0,100,180,280,420,600,850,1200,1700,2400,3400,4800,5500)
WINDOW=np.hanning(2048)
HOP=320
SR=32000


def coarse_for(name,native):
    fresh=name.startswith('fresh')
    source=BASE/'music-donor-spectrum'/('calibration/forecasts' if fresh else 'forecasts')
    key=name.replace('mixed','montage')
    pin='a4ce63090d0add7f2751a106ed224cff61f9711a1f146a07a045a7d1667020cb' if fresh else '4fbd0911621964331c3f18b2599508ef483d2685ab58590e205d6266b12ee0e9'
    record=fit.load(source/'seal.json',pin)['sources'][key]
    p=source/(key+'.npz')
    with np.load(fit.prior.verified(p,record['file_sha256'] if 'file_sha256' in record else record['sha256'])) as z:
        wanted='previous' if fresh else 'candidate'
        coords=z['coordinates']
        rows=np.searchsorted(coords,native)
        if not np.array_equal(coords[rows],native):
            raise ValueError('incomplete individual music forecast')
        return z[wanted][rows].ravel().copy(),digest(p)


def render(pcm,f,eligible,zero=False):
    if len(pcm)!=len(f)*640 or len(eligible)!=len(f):
        raise ValueError('inconsistent receiver clocks')
    n=len(pcm)
    centers=320+np.arange(len(f))*640
    x=np.arange(n)
    freq=np.interp(x,centers,f)
    phase=np.cumsum(2*np.pi*freq/SR)
    source=np.zeros(n)
    for h in range(1,101):
        taper=np.clip((5500-h*freq)/1000,0,1)
        if not np.any(taper):
            break
        source+=np.cos(h*phase)*taper/np.sqrt(h)
    bins=np.fft.rfftfreq(len(WINDOW),1/SR)
    spans=[(bins>=a)&(bins<b) for a,b in zip(EDGES[:-1],EDGES[1:])]
    pad=len(WINDOW)//2
    coarse=np.pad(pcm.astype(float),(pad,pad))
    harmonic=np.pad(source,(pad,pad))
    out=np.zeros(len(coarse))
    norm=np.zeros_like(out)
    for t in range(0,n+1,HOP):
        sl=slice(t,t+len(WINDOW))
        base=np.fft.rfft(coarse[sl]*WINDOW)
        carrier=np.fft.rfft(harmonic[sl]*WINDOW)
        y=base.copy()
        strength=0 if zero else np.interp(t,centers,.30+.55*eligible)
        for sel in spans:
            p=np.linalg.norm(base[sel])
            q=np.linalg.norm(carrier[sel])
            if p<1e-12 or q<1e-12:
                continue
            local=base[sel]*np.sqrt(1-strength**2)+strength*carrier[sel]*(p/q)
            y[sel]=local*(p/max(np.linalg.norm(local),1e-12))
        out[sl]+=np.fft.irfft(y)*WINDOW
        norm[sl]+=WINDOW**2
    out=out[pad:pad+n]/norm[pad:pad+n]
    if not np.isfinite(out).all():
        raise ValueError('invalid STFT endpoints')
    return np.clip(np.rint(out),-32768,32767).astype('<i2'),int(np.count_nonzero((out<-32768)|(out>32767)))


def run(out):
    s=json.loads((WORK/'forecast/forecast.json').read_bytes())
    out.mkdir(parents=True,exist_ok=False)
    rows={}
    for name,rec in s['forecasts'].items():
        with np.load(fit.prior.verified(WORK/'forecast'/rec['file'],rec['sha256'])) as z:
            f,support=z['sequence'],z['support']
        coarse,pin=coarse_for(name,np.arange(rec['native_first'],rec['native_first']+len(f)))
        unity,_=render(coarse[:6400],f[:10],support[:10],zero=True)
        if not np.array_equal(unity,coarse[:6400]):
            raise ValueError('unity reconstruction differs')
        arms={};clipped={}
        for k,plan in [('ordered',f),('shifted',np.roll(f,100))]:
            arms[k],clipped[k]=render(coarse,plan,support)
        dest=out/(name+'.npz');np.savez_compressed(dest,coarse=coarse,**arms)
        rows[name]=dict(coarse_archive_sha256=pin,pitch_archive_sha256=rec['sha256'],file_sha256=digest(dest),
                        clipped_before_quantization=clipped,raw_pcm_sha256={k:raw(v) for k,v in (arms|{'coarse':coarse}).items()})
        print(name,flush=True)
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if rows[a]['raw_pcm_sha256']!=rows[b]['raw_pcm_sha256']:
            raise ValueError('independent receiver output differs')
    write_json(out/'forecast.json',dict(protocol_sha256=digest(HERE/'protocol.md'),renderer_sha256=digest(Path(__file__)),sources=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_output',type=Path);run(p.parse_args().fresh_output)
