"""A donor-only moving acoustic shape coordinate, mapped to a phase-preserving waveform."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy import fft
from scipy.ndimage import uniform_filter1d

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'
WORK=FIELD/'rank-one-envelope'
sys.path.insert(0,str(HERE.parent/'speech-generalization'))
from physical_features import DIRECT,physical_features

PROTO='e4f3611c8784c42d947d8f9d0849537265a04da9aa7a3837dbc29a1e551fe8bf'
CLOCK='877711a3788be5193a0a51b25319e708fc6aab13a16952b1abb9f7a7564ee8c5'
HOP=640
W=1280
NFFT=2048
WIN=np.hanning(W+1)[:-1]
F=fft.rfftfreq(NFFT,1/32000.)
CENTRES=150*2**(np.arange(15)/3)
BANDS=np.stack([(F>=c/2**(1/6))&(F<c*2**(1/6)) for c in CENTRES])
BANK=(BANDS/BANDS.sum(axis=1)[:,None]).T
SEED=2026120445


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'Unrecognized input: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path,row):
    with path.open('x') as f:
        json.dump(row,f,indent=2,allow_nan=False)
        f.write('\n')


def windows(pcm):
    if pcm.dtype!=np.int16 or pcm.ndim!=1 or not len(pcm) or len(pcm)%HOP:
        raise ValueError('Signed PCM must occupy complete 20 ms words')
    padded=np.pad(pcm.astype(float),(HOP//2,HOP//2),mode='reflect')
    return np.lib.stride_tricks.sliding_window_view(padded,W)[::HOP]


def bands(pcm):
    frames=windows(pcm)
    out=np.empty((len(frames),15))
    for a in range(0,len(frames),256):
        sl=slice(a,a+256)
        t=fft.rfft(frames[sl]*WIN,n=NFFT)/((32768.*WIN.sum()))
        power=(t.real**2+t.imag**2) @ BANK
        out[sl]=.5*np.log(np.maximum(power,1e-12))
    return out


def moving(a):
    return a-uniform_filter1d(a,51,axis=0,mode='nearest')


def target(base,truth):
    diff=truth-base
    return moving(diff-diff.mean(axis=1,keepdims=True))


def design(words,logbands):
    if words.shape!=(len(logbands),33) or np.any(words[:,~DIRECT]):
        raise ValueError('Unexpected or absent direct words')
    f=physical_features(words,np.broadcast_to(DIRECT,words.shape))
    # The raw low-band portion follows [0,2,3,5] in physical_features.
    low=np.column_stack((f[:,8:32],f[:,232:304]))
    assert low.shape[1]==96
    t=np.arange(len(words))
    def idx(k):
        return np.clip(t+k,0,len(t)-1)
    common=np.column_stack((logbands,*[(logbands[idx(k)]-logbands) for k in (-4,-1,1,4)],np.eye(256,dtype='f4')[words[:,0]]))
    return common.astype('f4'),np.column_stack((low,.5*(low[idx(-2)]+low[idx(2)]))).astype('f4')


def learn(x,y):
    xm=x.mean(axis=0,dtype=float)
    xs=np.maximum(x.std(axis=0,dtype=float),.05)
    a=np.clip((x-xm)/xs,-5,5)
    am=a.mean(axis=0)
    a-=am
    ym=float(np.mean(y))
    gram=a.T @ a/len(a)
    gram.flat[::len(gram)+1]+=.05
    beta=np.linalg.solve(gram,a.T @ (y-ym)/len(y))
    return dict(xm=xm,xs=xs,am=am,beta=beta,ym=ym)


def predict(x,m):
    return moving((np.clip((x-m['xm'])/m['xs'],-5,5)-m['am']) @ m['beta']+m['ym'])


def render(pcm,variable,direction,dose):
    frames=windows(pcm)
    if variable.shape!=(len(frames),) or direction.shape!=(15,) or not np.isfinite(variable).all():
        raise ValueError('Invalid scalar or frequency direction')
    if not dose:
        return pcm.copy(),0
    profile=np.interp(np.log(np.maximum(1,F)),np.log(np.r_[90.,CENTRES,4800.]),np.r_[0.,direction,0.])
    correction=np.zeros(len(pcm)+HOP)
    denominator=np.zeros_like(correction)
    w2=WIN**2
    for a in range(0,len(frames),128):
        stop=min(a+128,len(frames))
        spectra=fft.rfft(frames[a:stop]*WIN,n=NFFT)
        factor=np.exp(np.clip(dose*variable[a:stop,None]*profile,-np.log(2),np.log(2)))
        p=spectra.real**2+spectra.imag**2
        p[:,[0,-1]]*=.5
        original=p.sum(axis=1)
        changed=(p*factor**2).sum(axis=1)
        norm=np.sqrt(np.divide(original,changed,out=np.ones_like(original),where=changed>0))
        delta=fft.irfft(spectra*(factor*norm[:,None]-1),n=NFFT)[:,:W]*WIN
        for j,fragment in enumerate(delta,a):
            region=slice(j*HOP,j*HOP+W)
            correction[region]+=fragment
            denominator[region]+=w2
    span=slice(HOP//2,-HOP//2)
    raw=np.rint(pcm.astype(float)+correction[span]/denominator[span])
    raw.reshape(-1,HOP)[~np.any(pcm.reshape(-1,HOP),axis=1)]=0
    return np.clip(raw,-32768,32767).astype('i2'),int(np.sum((raw < -32768)|(raw>32767)))


def permute(variable,modes):
    order=np.arange(len(variable))
    for m in np.unique(modes):
        rows=np.flatnonzero(modes==m)
        order[rows]=np.random.default_rng(SEED+int(m)).permutation(rows)
    return variable[order]
