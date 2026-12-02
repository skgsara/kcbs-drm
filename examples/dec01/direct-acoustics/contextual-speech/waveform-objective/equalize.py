"""Time-varying residual equalization of a signed 32 kHz receiver waveform."""
import argparse
from functools import lru_cache
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import firwin, oaconvolve
from scipy.signal.windows import hann
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
AC=HERE.parents[1]
ROOT=AC.parents[2]
FIELD=ROOT/'work/dec02-spectrum'
WORK=FIELD/'contextual-speech/waveform-objective'
PROTO='44a2ffa120b11ed5087fa2b14fa963f60f123df0f6d8cce33738a6361d9fe2a1'
RATE,HOP=32000,640
CUTS=(200,400,700,1000,1500,2200,3100,4200,5000)
sys.path.insert(0,str(AC/'waveform-speech-objective'))
import estoi


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path,sha):
    if digest(path)!=sha:
        raise ValueError('different checksum for '+str(path))
    return path


def save(path,record):
    with path.open('x') as file:
        json.dump(record,file,indent=2,allow_nan=False)
        file.write('\n')


def filtered(pcm):
    """Convolve the supplied complete stream with centered adjacent low-pass differences."""
    source=np.asarray(pcm,dtype=np.float64)
    padded=np.pad(source,(128,128),mode='reflect')
    out=np.empty((len(source),len(CUTS)),dtype=np.float32)
    previous=0
    for i,hz in enumerate(CUTS):
        kernel=firwin(257,hz,window='hann',fs=RATE)
        low=oaconvolve(padded,kernel,mode='valid')
        out[:,i]=low-previous
        previous=low
    return out


def local_features(pcm):
    """Twenty-four HTK log-mel powers, centered on each native codec word."""
    n=len(pcm)//HOP
    if len(pcm)!=n*HOP or n==0:
        raise ValueError('incomplete source words')
    # For k=0 the first 1024-sample window runs from -192 through +831.
    pad=(1024-HOP)//2
    x=np.pad(np.asarray(pcm,dtype=float)/32768,pad,mode='reflect')
    window=hann(1024,sym=False)
    high_mel=2595*np.log10(1+6000/700)
    edges=700*(10**(np.linspace(0,high_mel,26)/2595)-1)
    hz=np.fft.rfftfreq(1024,1/RATE)[:,None]
    masks=np.maximum(0,np.minimum((hz-edges[:-2])/(edges[1:-1]-edges[:-2]),(edges[2:]-hz)/(edges[2:]-edges[1:-1])))
    masks*=2/(1024*np.dot(window,window))
    result=np.empty((n,24))
    frames=np.lib.stride_tricks.sliding_window_view(x,1024)[::HOP]
    for start in range(0,n,512):
        spec=np.fft.rfft(frames[start:start+512]*window)
        result[start:start+512]=np.log(np.maximum(1e-12,(abs(spec)**2)@masks))
    return result


def align(hidden,n):
    if hidden.ndim!=2 or hidden.shape[1]!=256 or len(hidden)<1:
        raise ValueError('incorrect frozen contextual state')
    # The original 16 kHz model sees 400 samples per 320-sample stride.
    t=np.clip(((HOP*np.arange(n)+320)/2-199.5)/320,0,len(hidden)-1)
    left=t.astype(int)
    f=(t-left)[:,None]
    return hidden[left]*(1-f)+hidden[np.minimum(left+1,len(hidden)-1)]*f


@lru_cache(maxsize=16)
def interpolation(n):
    position=(np.arange(n)+320)/HOP
    lower=position.astype(int)
    return lower,position-lower


def extended_knots(z,begin,end):
    return z[np.arange(begin-1,end+1).clip(0,len(z)-1)]


def render_block(pcm,bands,z,weights,strength):
    """Return continuous signed samples and the local Jacobian factors for a word-aligned block."""
    n=len(pcm)
    if n%HOP or bands.shape!=(n,len(CUTS)) or z.shape!=(n//HOP+2,len(weights)):
        raise ValueError('inconsistent sample, band or word-feature clock')
    state=np.tanh(z@weights)
    gain=(np.log(2)*strength)*state
    left,f=interpolation(n)
    linear=np.exp(gain[left]*(1-f[:,None])+gain[left+1]*f[:,None])
    valid=np.repeat(np.any(np.asarray(pcm).reshape(-1,HOP)!=0,axis=1),HOP)
    y=pcm+np.sum(bands*(linear-1),axis=1)
    y[~valid]=0
    return y,(state,linear,bands,valid)


def backward(cache,gradient,z,weights,strength):
    """Transpose of the complete samplewise residual EQ with respect to the gain predictor."""
    state,linear,bands,valid=cache
    left,f=interpolation(len(gradient))
    g=linear*bands*(gradient*valid)[:,None]
    knot=np.empty_like(state)
    for i in range(len(CUTS)):
        knot[:,i]=np.bincount(left,weights=g[:,i]*(1-f),minlength=len(state))
        knot[:,i]+=np.bincount(left+1,weights=g[:,i]*f,minlength=len(state))
    return z.T@(knot*(1-state**2)*(np.log(2)*strength))


def deliver(raw):
    rounded=np.rint(raw)
    return np.clip(rounded,-32768,32767).astype('<i2')


def gradient_check():
    rng=np.random.default_rng(973515)
    n=80
    t=np.arange(n*HOP)/RATE
    base=np.rint((.6+.3*np.sin(3.75*t))*23000*np.sin(2*np.pi*(185*t+19*t*t))
                 +4000*rng.standard_normal(len(t))).clip(-32768,32767).astype('<i2')
    base[11*HOP:12*HOP]=0
    truth=base.astype(float)+2800*np.sin(2*np.pi*298*t)*(1+np.cos(11*t))
    metric=estoi.Estoi(truth,28218)
    bands=filtered(base)
    z=extended_knots(rng.normal(size=(n,11)),0,n)
    directions=rng.normal(size=(7,11,len(CUTS)))
    results=[]
    for w in (np.zeros((11,len(CUTS))),rng.normal(0,.3,size=(11,len(CUTS)))):
        def loss_grad(weights):
            wave,cache=render_block(base,bands,z,weights,1)
            score,g=metric.score_gradient(np.clip(wave,-32768,32767))
            grad=backward(cache,g*((wave>=-32768)&(wave<=32767)),z,weights,1)
            return score,grad,wave
        s,g,y=loss_grad(w)
        if not w.any() and not np.array_equal(deliver(y),base):
            raise ValueError('zero weights failed exact signed identity')
        if np.any(y[11*HOP:12*HOP]):
            raise ValueError('zero received word changed')
        rel=[]
        for d in directions:
            d=d/np.linalg.norm(d)
            # At exactly integral PCM rails the clipping derivative is one-sided.
            if not w.any():
                continue
            fd=(loss_grad(w+1e-4*d)[0]-loss_grad(w-1e-4*d)[0])/(2e-4)
            exact=np.sum(g*d)
            rel.append(float(abs(exact-fd)/max(1e-6,abs(exact),abs(fd))))
        np.random.seed(28218)
        expected=estoi.stoi(truth,np.clip(y,-32768,32767),RATE,extended=True)
        if (rel and max(rel)>3e-4) or abs(s-expected)>1e-10:
            raise ValueError('eSTOI gradient or reference parity failed')
        results.append(dict(zero_weights=not bool(w.any()),score=s,official_score=float(expected),
                       raw_overs=int(np.count_nonzero((y>32767)|(y< -32768))),
                       directional_relative_errors=rel))
    if results[1]['raw_overs']==0: raise ValueError('missing saturation test')
    return dict(protocol_sha256=PROTO,implementation_sha256=digest(Path(__file__)),checks=results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args()
    checked(HERE/'protocol.md',PROTO)
    with threadpool_limits(limits=1): save(a.output,gradient_check())
