"""Learn an absolute repeat-rate distribution and decode contiguous receiver-side trajectories."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly
from sklearn.ensemble import ExtraTreesRegressor

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'natural'))
import fit
from corpus import BASE, ROOT, VISIBLE, digest, raw, write_json

GRID=np.arange(33.,69.51,.25)
HZ=440*2**((GRID-69)/12)
LAGS=np.arange(29,232)
WORK=BASE/'music-period-trajectory'


def periods(pcm,rate):
    """Strongest positive normalized lags, with pair-specific window energy at each lag."""
    ratio={32000:(2,5),16000:(4,5)}[rate]
    x=resample_poly(np.asarray(pcm,dtype=float).ravel(),*ratio)
    n=len(x)//256
    if len(x)!=n*256:
        raise ValueError('incomplete 20 ms input')
    peak=np.zeros(n)
    strength=np.zeros(n)
    rms=np.zeros(n)
    if n<3:
        return peak,strength,rms
    windows=np.lib.stride_tricks.sliding_window_view(x,768)[::256]
    for i in range(0,len(windows),128):
        w=windows[i:i+128]
        z=w-w.mean(axis=1,keepdims=True)
        corr=np.fft.irfft(abs(np.fft.rfft(z,1536,axis=1))**2,1536,axis=1)[:,LAGS]
        cum=np.pad(np.cumsum(z*z,axis=1),((0,0),(1,0)))
        norm=np.sqrt(np.maximum(cum[:,768-LAGS]*(cum[:,-1,None]-cum[:,LAGS]),0))
        value=np.divide(corr,norm,out=np.zeros_like(corr),where=norm>0)
        ix=np.argmax(value,axis=1)
        dest=slice(i+1,i+1+len(w))
        peak[dest]=12800/LAGS[ix]
        strength[dest]=value[np.arange(len(w)),ix]
        rms[dest]=np.sqrt(np.mean(w*w,axis=1))
    return peak,strength,rms


def features(words):
    design=fit.prior.features(words)[0]
    center=np.column_stack((design[:,-36:],np.unpackbits(words[:,0,None],axis=1)))
    return np.column_stack((design,uniform_filter1d(center,5,axis=0,mode='nearest'),
                           uniform_filter1d(center,11,axis=0,mode='nearest'))).astype('f4')


def physical(words):
    support=np.zeros(len(words),bool)
    allowed=np.ones((len(words),len(GRID)),bool)
    for i in np.flatnonzero(((words[:,0]&0xfc)==0xfc) & ((words[:,6]&0x18)==0x18)):
        d=fit.prior.tcx_ltp_pitch_fields(words[i],VISIBLE)
        spans=[(HZ>=d[k][0])&(HZ<=d[k][1]) for k in ('short_hz','long_hz')]
        support[i]=True
        allowed[i]=spans[0]|spans[1]
    return support, allowed


def train():
    manifest=fit.load(BASE/'music-donor-spectrum/donors/manifest.json',fit.prior.DONORS)
    inputs=[]; targets=[]; weights=[]; receipt={}
    for name,r in manifest['sources'].items():
        with np.load(fit.prior.verified(BASE/'music-donor-spectrum/donors'/r['file'],r['sha256'])) as z:
            w,pcm=z['words'],z['stock']
        if raw(w)!=r['words_sha256'] or raw(pcm)!=r['stock_pcm_sha256']:
            raise ValueError('donor content differs')
        f,s,p=periods(pcm,32000)
        active=(s>=.55)&(p>p.max()*10**(-50/20))
        midi=69+12*np.log2(f[active]/440)
        y=np.exp(-.5*((midi[:,None]-GRID)/.7)**2)
        y/=y.sum(axis=1,keepdims=True)
        inputs.append(features(w)[active]);targets.append(y);weights.append(np.full(len(y),1/len(y)))
        receipt[name]=dict(eligible_words=len(y),source_sha256=r['sha256'])
    forest=ExtraTreesRegressor(n_estimators=96,max_depth=16,min_samples_leaf=6,max_features=.5,random_state=36321,n_jobs=1)
    forest.fit(np.concatenate(inputs),np.concatenate(targets),sample_weight=np.concatenate(weights))
    return forest,receipt


def path(distribution):
    score=np.log(np.maximum(distribution,1e-12))
    penalty=np.minimum(1.2*abs(GRID[:,None]-GRID),5)
    best=score[0]
    prev=np.empty(score.shape,np.int16)
    for i in range(1,len(score)):
        transitions=best[:,None]-penalty
        prev[i]=np.argmax(transitions,axis=0)
        best=score[i]+transitions[prev[i],np.arange(len(GRID))]
    codes=np.empty(len(score),np.int16)
    codes[-1]=np.argmax(best)
    for i in range(len(score)-2,-1,-1):
        codes[i]=prev[i+1,codes[i+1]]
    return HZ[codes]


def sonify(f):
    t=np.arange(len(f)*640)
    freq=np.interp(t,320+640*np.arange(len(f)),f)
    phase=np.cumsum(2*np.pi*freq/32000)
    return np.rint(6340*(np.sin(phase)+.2*np.sin(2*phase))).astype('<i2')


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    model,donors=train()
    ledger={}
    for name,source,pin,start,n,word_pin in fit.inputs():
        with np.load(fit.prior.verified(source,pin)) as z:
            native=(z['ticks'][:,None]*20+np.arange(20)).ravel()
            keep=(native>=start)&(native<start+n)
            w=z['direct_octets'].reshape(-1,33)[keep]
            m=z['direct_octet_mask'].reshape(-1,33)[keep]
        if not np.array_equal(native[keep],np.arange(start,start+n)) or not np.all(m==VISIBLE):
            raise ValueError('incomplete source context')
        if word_pin and raw(w)!=word_pin:
            raise ValueError('source projection mismatch')
        support,allowed=physical(w)
        conditional=np.where(allowed,1.,.04)
        scores=np.maximum(model.predict(features(w)),1e-12)*conditional
        trajectory=path(scores)
        dest=out/(name+'.npz')
        np.savez_compressed(dest,frame=HZ[np.argmax(scores,axis=1)],sequence=trajectory,uniform=path(conditional),
                            waveform=sonify(trajectory),support=support)
        ledger[name]=dict(file=dest.name,sha256=digest(dest),source_sha256=pin,words=raw(w),
                          native_first=start,native_words=n,tcx_supported=int(support.sum()))
        print(name,flush=True)
    for a,b in [('3205','6140'),('fresh-a','fresh-b'),('mixed-a','mixed-b')]:
        if ledger[a]['sha256']!=ledger[b]['sha256']:
            raise ValueError('independent frequency or filler forecast differs')
    write_json(out/'forecast.json',dict(protocol_sha256=digest(HERE/'protocol.md'),predictor_sha256=digest(Path(__file__)),
                                       training=donors,forecasts=ledger))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fresh_output',type=Path)
    run(parser.parse_args().fresh_output)
