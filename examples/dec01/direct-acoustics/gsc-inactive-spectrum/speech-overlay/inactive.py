"""Continuous signed INACTIVE-pulse waveform estimate from a single received range."""
from functools import lru_cache
from hashlib import file_digest
from pathlib import Path
import json
import sys

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
STUDIES=HERE.parent.parent
ROOT=HERE.parents[4]
WORK=ROOT/'work/dec02-spectrum/gsc-inactive-spectrum/speech-overlay'
PRIOR=STUDIES/'gsc-spectral-pulses/speech-overlay'
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(HERE.parent))
from read import read as physical
from evs_direct_gsc_envelope import gsc_envelope
from project_evs_group import DIRECT_COLUMNS

PROTOCOL='cf7dfd2843e25e7ae59dc8660fd9c8535a33bc745e6c7973d8eb31fc771baaeb'
READER='5037f3ff0b12928a7666cbae89c41c9fed81662a1aa492d809affee5cea46cb0'
PARENT_SEAL='236b68d71b7dd217858549fc4e61c90ff2ef8b2a798aa4a06cbd20ea895d2ffe'
ARMS=('matched','flipped','displaced')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def get(path):
    return json.loads(path.read_bytes())


def save(path,x):
    path.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')


def check(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'Changed file {path}')
    return path


def entry(path):
    return dict(path=str(path.relative_to(ROOT)),sha256=digest(path))


def pinned(row):
    return check(ROOT/row['path'],row['sha256'])


def registration():
    check(HERE/'protocol.md',PROTOCOL)
    check(HERE.parent/'read.py',READER)
    check(HERE.parent/'sealed.json',PARENT_SEAL)


def core(x):
    if x.ndim!=1 or len(x)%640:
        raise ValueError('Incomplete PCM frame')
    return resample_poly(x.astype(float),2,5).reshape(-1,256)


@lru_cache(9)
def basis(delay):
    if delay not in range(9):
        raise ValueError('Unknown donor delay')
    n=np.arange(256-delay)+.5
    k=np.arange(112,144)+.5
    v=np.zeros((32,256))
    v[:,delay:]=np.sqrt(2/256)*np.cos(np.pi/256*k[:,None]*n)
    return v/np.linalg.norm(v,axis=1,keepdims=True)


def direction(bins,sign,delay):
    return basis(delay)[bins-112]*sign[:,None]


def parts(words,source):
    if words.shape!=(len(words),33) or words.dtype!=np.uint8 or len(source)!=len(words)*640 or np.any(words[:,~DIRECT_COLUMNS]):
        raise ValueError('Expected complete native received word grid')
    mask=np.broadcast_to(DIRECT_COLUMNS,words.shape)
    f=physical(words,mask)
    bins=np.full(len(words),-1,np.int16)
    signs=np.zeros(len(words),np.int8)
    valid=(f['pulse']!=0)&np.isin(f['group'],[7,8])
    row=f['row'][valid]
    bins[row]=f['physical_bin'][valid]
    signs[row]=f['pulse'][valid]
    descriptors={}
    if not len(row):
        return bins,signs,descriptors
    samples=core(source)
    spec=dct(samples[row],type=4,norm='ortho',axis=1)
    _,abs_log=gsc_envelope(words[row],mask[row])
    for g in (7,8):
        use=bins[row]//16==g
        if not use.any():
            continue
        i=row[use]
        energy=10.0**abs_log[use,g+1].astype(float)
        band_norm=np.linalg.norm(spec[use,16*g:16*g+16],axis=1)
        rms=np.sqrt(np.mean(samples[i]**2,axis=1))
        x=np.column_stack([np.ones(len(i)),energy,band_norm,4*rms])
        if not np.isfinite(x).all():
            raise ValueError('Gain unavailable on certified direction')
        descriptors[g]=(i,bins[i],signs[i],samples[i],x)
    return bins,signs,descriptors


def render(words,source,fit,arms=ARMS):
    bins,sign,groups=parts(words,source)
    active=bins>=0
    window=np.ones(640)
    window[:16]=np.sin(np.pi/2*(np.arange(16)+.5)/16)**2
    window[-16:]=window[:16][::-1]
    output={}
    for arm in arms:
        wave=source.copy()
        limit=0
        if groups:
            corr=np.zeros((len(words),256))
            for g,(idx,bin_index,polarity,old,design) in groups.items():
                model=fit['groups'][str(g)]
                predicted=np.clip(design@model['weights'],0,model['maximum'])
                if arm=='displaced':
                    v=direction(np.roll(bin_index,len(idx)//2),np.roll(polarity,len(idx)//2),model['delay'])
                elif arm in ('matched','flipped'):
                    v=direction(bin_index,polarity if arm=='matched' else -polarity,model['delay'])
                else:
                    raise ValueError(arm)
                before=np.einsum('ij,ij->i',old,v)
                corr[idx]=.5*(predicted-before)[:,None]*v
            up=resample_poly(corr.ravel(),5,2).reshape(-1,640)
            frames=wave.reshape(-1,640)
            val=np.rint(frames[active].astype(float)+up[active]*window)
            limit=int(np.count_nonzero(abs(val)>32767))
            frames[active]=np.clip(val,-32767,32767).astype('<i2')
        output[arm]=(wave,limit)
    return bins,sign,output
