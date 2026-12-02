"""Evaluate the six frozen native prefix forecasts against an independent, fixed-clock AM recording."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly
import soundfile as sf

from probe import HERE,OUT,PARAMS,digest
from receive import WORK


def unit(a):
    norm=np.linalg.norm(a,axis=1,keepdims=True)
    return np.divide(a,norm,out=np.zeros_like(a,dtype=float),where=norm>1e-14)


def metric(a,b):
    if len(a)==0:
        return dict(words=0)
    good=(np.linalg.norm(a,axis=1)>1e-12)&(np.linalg.norm(b,axis=1)>1e-14)
    a,b=a[good],b[good]
    if not len(a):
        return dict(words=0)
    d=float(np.sum(a*b)/len(a))
    half=float(np.sum(np.roll(a,len(a)//2,axis=0)*b)/len(a))
    x,y=a-a.mean(axis=0),b-b.mean(axis=0)
    perm=np.array([(np.roll(x,i,axis=0)*y).sum()/len(x) for i in range(len(x))])
    return dict(words=len(a),matched=d,half=half,centered=float(perm[0]),
                n_shifts=len(perm),tail=float((perm>=perm[0]-1e-14).mean()))


def compare():
    seal=json.loads((HERE/'sealed.json').read_bytes())
    pre=json.loads((HERE/'prefixes.json').read_bytes())
    assert digest(HERE/'prefixes.json')==seal['prefix_receipt'] and digest(HERE/'certify.py')==seal['certificate_code']
    src=OUT/'nov28-certified.npz'
    assert digest(src)==seal['archive']
    path=WORK.parent/'simulcast-validation/comparison/6100.wav'
    am_sha='c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
    assert digest(path)==am_sha
    wave,fs=sf.read(path)
    assert fs==12000 and wave.ndim==1
    y=resample_poly(wave,16,15)
    result={}
    with np.load(src,allow_pickle=False) as z:
        for a,b in ((57,76),(95,114),(76,95),(6,12)):
            byband={}
            for st in PARAMS:
                for j in range(2,5):
                    g,k,size,p,width=PARAMS[st][j]
                    tag=f'{st}_{j}'
                    ix=z[tag+'_native']-pre['origin']
                    use=(ix>=50*a)&(ix<50*b)
                    times=ix[use]*256-round(5.26*12800)-326
                    target={}
                    for shift,n in ((0,'fixed'),(64000,'late')):
                        frame=y[times[:,None]+np.arange(256)+shift]
                        target[n]=unit(dct(frame,type=4,norm='ortho',axis=1)[:,g*16:g*16+16])
                    groups={}
                    for mode in ('full','back'):
                        basis=unit(z[f'{tag}_{mode}_affine'][use])
                        signed=unit(z[f'{tag}_{mode}_mean'][use])
                        power=z[f'{tag}_{mode}_energy'][use]
                        groups[mode]={n:dict(signed=metric(signed,r),magnitude=metric(power,r**2),
                                             certified_direction=metric(basis,r)) for n,r in target.items()}
                    byband[tag]=dict(group=g,pulses=k,words=int(use.sum()),metrics=groups)
            result[f'{a}-{b}']=byband
    receipt=dict(seal_sha256=digest(HERE/'sealed.json'),program_sha256=digest(Path(__file__)),am_sha256=am_sha,
                 windows=result)
    (HERE/'am.json').write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    compare()
