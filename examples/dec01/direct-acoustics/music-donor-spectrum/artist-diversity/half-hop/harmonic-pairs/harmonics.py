"""Use both allowed TCX pitch ranges to condition local signed spectral contrast predictions."""
from pathlib import Path
import sys

import numpy as np
from scipy.signal.windows import hann

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import halfhop as h
from evs_direct_tcx_pitch import _lag

N = 640
W = hann(N,sym=False)
LONG = hann(2560,sym=False)
A = np.arange(4,160,2)
B = A+1
F = 50*(A+.5)
REGION = np.searchsorted([900,2000,4100],F)
LOCAL = 8
ARMS = ("corrected","renderer","shuffle")


def windows(x,n):
    sample = x.ravel().astype(float)
    frame = np.lib.stride_tricks.sliding_window_view(np.pad(sample,(n//2,n//2)),n)[::320]
    return frame


def interpolate(spectrum, bins):
    at = np.clip(bins,0,spectrum.shape[1]-1.000001)
    i = at.astype(int)
    return np.take_along_axis(spectrum,i,axis=1)*(1-at+i)+np.take_along_axis(spectrum,i+1,axis=1)*(at-i)


def select(longs, prefix):
    hz = np.empty(len(prefix))
    salience = np.empty(len(prefix))
    for code in np.unique(prefix):
        code = int(code)
        low = np.r_[np.arange(code*32,(code+1)*32),np.arange((code&7)*64,((code&7)+1)*64)]
        candidates = 12800./np.array([_lag(i) for i in np.unique(low)])
        center = candidates[:,None]*np.arange(1,9)/12.5
        lower = center-candidates[:,None]/25.
        upper = center+candidates[:,None]/25.
        # The frequency-grid indices are common to every word of a prefix.
        for rows in np.array_split(np.flatnonzero(prefix==code),max(1,int((prefix==code).sum())//100+1)):
            band = longs[rows]
            def sample(at):
                ix=at.astype(int)
                return band[:,ix]*(1-at+ix)+band[:,ix+1]*(at-ix)
            contrasts = sample(center)-.5*(sample(lower)+sample(upper))
            values = (contrasts / np.sqrt(np.arange(1,9))).mean(2)
            best = values.argmax(1)
            hz[rows] = candidates[best]
            salience[rows] = values[np.arange(len(rows)),best]
    return hz,salience


def analysis(signed,words):
    tcx = (words[:,0]>=252)&((words[:,6]&24)==24)
    hops = np.flatnonzero(np.repeat(tcx,2))
    native = hops//2
    out = dict(hops=hops, words=len(words), eligible=tcx)
    if not len(hops):
        return out
    frames = windows(signed,N)[hops]
    coeff = np.fft.rfft(frames*W)
    short = np.log1p(abs(coeff))
    long = np.log1p(abs(np.fft.rfft(windows(signed,2560)[hops]*LONG)))
    prefix = words[native,6]&15
    hz,salience = select(long,prefix)
    energy = np.mean(frames**2,axis=1)
    shuffled = hz.copy()
    for code in np.unique(prefix):
        same = prefix==code
        high = energy>=np.median(energy[same])
        for subset in (same&high,same&~high):
            ix = np.flatnonzero(subset)
            shuffled[ix] = np.roll(hz[ix],len(ix)//2)
    return dict(**out,coeff=coeff,short=short,long=long,hz=hz,shuffled=shuffled,salience=salience)


def features(d, shuffled=False):
    short,long = d["short"],d["long"]
    hz = (d["shuffled"] if shuffled else d["hz"])[:,None]
    a,b = short[:,A],short[:,B]
    coarse = (short[:,A-2]+short[:,B+2])/2
    shape = a.shape
    columns = [a-b,long[:,4*A]-long[:,4*B],.5*(a+b)-coarse,short[:,A-1]-short[:,B+1],
               .5*(a+b)-short[:,4:160].mean(1,keepdims=True),np.broadcast_to(F/8000,shape),
               np.broadcast_to((d["hops"]%2)[:,None],shape),long[:,4*A-2]-long[:,4*B+2]]
    for q in (-2,-1,1,2):
        da = interpolate(long,4*A[None,:]+q*hz/12.5)
        db = interpolate(long,4*B[None,:]+q*hz/12.5)
        columns.append(da-db)
    angle=2*np.pi*50*np.array([A,B])[None,:,:]/hz[:,:,None]
    cos,sin = np.cos(angle),np.sin(angle)
    even,odd = cos[:,0]-cos[:,1],sin[:,0]-sin[:,1]
    strength = np.mean(np.abs(np.stack(columns[8:],axis=-1)),axis=-1)
    columns.extend((even,odd,even*strength,odd*strength))
    return np.stack(columns,axis=-1)


def predict(x, model, key):
    result=np.zeros(x.shape[:2])
    for region in range(4):
        here=REGION==region
        coef=model[key+"_coef"][region]
        xx=x[:,here,:len(coef)]
        result[:,here]=((xx-model[key+"_mu"][region])/model[key+"_sd"][region])@coef+model[key+"_offset"][region]
    return np.clip(result,-np.log(10)*12/20,np.log(10)*12/20)


def render(signed,words,model,strength):
    d=analysis(signed,words)
    if not len(d["hops"]):
        return {arm:signed.copy() for arm in ARMS},dict(eligible=0,interval_hops=0,hz=[])
    x=features(d)
    changed=dict(corrected=predict(x,model,"complete"),renderer=predict(x,model,"local"),
                 shuffle=predict(features(d,True),model,"complete"))
    out={}
    half=N//2
    n=signed.size
    # Identity reconstruction uses the full two-hop Hann overlap denominator,
    # even where the correction has been set to zero by native eligibility.
    denom=(W[:half]**2+W[half:]**2)
    z=d["coeff"]
    for arm,delta in changed.items():
        ratio=np.exp(.5*strength*delta)
        a,b=z[:,A],z[:,B]
        norm=np.sqrt((abs(a)**2+abs(b)**2)/np.maximum(1e-15,abs(a*ratio)**2+abs(b/ratio)**2))
        zz=np.zeros_like(z)
        zz[:,A]=a*(norm*ratio-1)
        zz[:,B]=b*(norm/ratio-1)
        frames=np.fft.irfft(zz)*W
        hops=d["hops"]
        effects=np.zeros((len(signed)*2+2,half))
        effects[hops]+=frames[:,:half]
        effects[hops+1]+=frames[:,half:]
        diff=(effects[1:-1]/denom).ravel()
        assert len(diff)==n
        eligible=d["eligible"]
        gain=np.repeat(eligible,N).astype(float)
        for lo,hi in np.flatnonzero(np.diff(np.r_[False,eligible,False])).reshape(-1,2):
            edge=np.sin(np.linspace(0,np.pi/2,80))**2
            gain[lo*N:lo*N+80]=edge
            gain[hi*N-80:hi*N]=edge[::-1]
        raw=np.rint(signed.ravel()+diff*gain)
        out[arm]=np.clip(raw,-32768,32767).astype("<i2").reshape(-1,N)
        np.testing.assert_array_equal(out[arm][~eligible],signed[~eligible])
    return out,dict(eligible=int(d["eligible"].sum()),interval_hops=len(d["hz"]),
            shuffle_changed=int((d["shuffled"]!=d["hz"]).sum()),hz=np.quantile(d["hz"],[0,.5,1]).tolist())
