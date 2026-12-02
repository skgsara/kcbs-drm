"""Fit a bounded 19-band correction through the normalized carrier and exact waveform eSTOI."""
import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from carrier import PulseBlock, HOP
from data import (ACOUSTICS, DONORS, END, HERE, PROTOCOL, ROOT, SPECTRUM, START, WORK,
                  causal, check, context, digest, donor_registry, raw, read, seoul, store, write)
from estoi import Estoi

BLOCK=80
SEED=20270114
HELD_SEOUL=('s02','s11','s27','s36')


def design(features, modes, mean, scale, dtype):
    z=np.empty((len(features),129),dtype=dtype)
    z[:,:96]=np.clip((features.astype(dtype)-mean)/scale,-6,6)
    z[:,96:128]=0
    z[np.arange(len(z)),96+(modes>>3)]=1
    z[:,128]=1
    return z


@dataclass
class Block:
    x: np.ndarray
    baseline: np.ndarray
    truth: np.ndarray
    wave: PulseBlock
    metric: Estoi


def load_blocks(fold,work):
    directory=work/'donors'/f'fold-{fold}'
    pins=read(directory/'manifest.json')
    if (tuple(pins['donors'])!=DONORS or pins['protocol_sha256']!=PROTOCOL
            or pins['fold']!=fold or pins['center_frames']!=[START,END]):
        raise ValueError('donor preparation differs from registration')
    files={n:check(directory/(n+'.npz'),p['file_sha256']) for n,p in pins['donors'].items()}
    # Statistics use exactly the centers, excluding the guard rows.
    center=[]
    for path in files.values():
        with np.load(path,allow_pickle=False) as z:
            center.append(z['continuous'][1:-1])
    features=np.concatenate(center).astype(float)
    mean,scale=features.mean(axis=0),np.maximum(features.std(axis=0),.10)
    blocks=[]
    for ordinal,path in enumerate(files.values()):
        with np.load(path,allow_pickle=False) as z:
            x=design(z['continuous'],z['modes'],mean,scale,float)
            carrier,eligible=z['carrier'],z['eligible']
            base,truth,stock=z['baseline'].astype(float),z['truth'].astype(float),z['stock']
        if (base.shape!=(2402,32) or truth.shape!=(2400,19) or stock.shape!=(2400*HOP,)
                or carrier.shape!=(2403*HOP,) or eligible.shape!=(2402,)):
            raise ValueError('incorrect donor crop or carrier guards')
        for t in range(0,len(truth),BLOCK):
            guard=slice(t,t+BLOCK+2)
            pulse=PulseBlock(carrier[t*HOP:(t+BLOCK+3)*HOP],eligible[guard],fold,START+t-1)
            metric=Estoi(stock[t*HOP:(t+BLOCK)*HOP],SEED+10000*fold+100*ordinal+t//BLOCK)
            blocks.append(Block(x[guard],base[guard],truth[t:t+BLOCK],pulse,metric))
    if len(blocks)!=360:
        raise ValueError('registered 360 blocks missing')
    return blocks,mean,scale


def corrected(x, baseline, weights):
    delta=np.tanh(x@weights)
    low=baseline[:,:19]+delta
    bands=baseline.copy()
    bands[:,:19]=np.clip(low,0,20)
    return bands,delta,(low>0)&(low<20)


def loss_gradient(b, weights, gain, waveform):
    bands,delta,inside=corrected(b.x,b.baseline,weights)
    error=bands[1:-1,:19]-b.truth
    mse=np.mean(error**2)
    if waveform:
        wav,amp=b.wave.forward(bands)
        level=gain*wav
        score,grad=b.metric.score_gradient(np.clip(level,-32767,32767))
        dlow=-b.wave.backward(grad*gain*(np.abs(level)<32767),amp)[:,:19]
        factor=.02
    else:
        score=0.
        dlow=np.zeros_like(delta)
        factor=1.
    dlow[1:-1]+=factor*2/error.size*error
    g=b.x.T @ (dlow*inside*(1-delta**2))
    return g,score,float(mse)


class Adam:
    def __init__(self):
        self.weights=np.zeros((129,19))
        self.first=np.zeros_like(self.weights)
        self.second=np.zeros_like(self.weights)
        self.step=0

    def update(self, gradient, rate):
        if not np.isfinite(gradient).all():
            raise ValueError('non-finite adapter gradient')
        self.step+=1
        self.first=.9*self.first+.1*gradient
        self.second=.999*self.second+.001*gradient**2
        self.weights-=rate*(self.first/(1-.9**self.step))/(np.sqrt(self.second/(1-.999**self.step))+1e-8)


def test_modes(name,n,registry,fold):
    if name in HELD_SEOUL:
        _,words=seoul.read_test_projection(SPECTRUM/'korean-word-wave'/name/'rx/native')
        return words[:n,0]
    info=registry['folds'][fold]['heldout_check']
    if name!=info['source']:
        raise ValueError('A1 test source differs from original fold')
    path=ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'speech.192'
    return causal.direct_words(check(path,info['stream_sha256']))[:n,0]


def predict(fold, out, registry, mean, scale, waveform, mse):
    # Open only frozen receiver spectra and direct mode octets after both weights freeze.
    directory=SPECTRUM/'speech-donor-duration/out'
    previous=read(directory/f'fold-{fold}.json')
    names=(registry['folds'][fold]['target'],)+(HELD_SEOUL if fold==0 else ())
    if set(names)!=set(previous['predictions']) or previous['fold']!=fold:
        raise ValueError('previous fold source names mismatch')
    predictions={}
    for name in names:
        pin=previous['predictions'][name]
        with np.load(check(directory/(name+'.npz'),pin['sha256']),allow_pickle=False) as z:
            base=z['candidate']
        modes=test_modes(name,len(base),registry,fold)
        if base.shape!=(pin['frames'],32) or base.dtype!=np.float32 or len(modes)!=len(base):
            raise ValueError('invalid held-out receiver inputs')
        x=design(context(base),modes,mean,scale,np.float32)
        candidate,delta,_=corrected(x,base,waveform)
        matched,_,_=corrected(x,base,mse)
        order=np.arange(len(base))
        rng=np.random.default_rng([SEED,93,fold])
        for mode in np.unique(modes):
            idx=np.flatnonzero(modes==mode)
            order[idx]=rng.permutation(idx)
        shuffled=base.copy()
        shuffled[:,:19]=np.clip(base[:,:19]+delta[order],0,20)
        path=out/(name+'.npz')
        store(path,baseline=base,waveform=candidate,mse=matched,shuffled=shuffled,residual=delta)
        predictions[name]=dict(frames=len(base),sha256=digest(path),baseline_bands_sha256=raw(base),
                               frozen_prior_archive_sha256=pin['sha256'],residual_sha256=raw(delta))
    return predictions


def fit(fold, work):
    registry=donor_registry()
    cal=read(check(SPECTRUM/'intelligibility-training/calibration.json',
                   '109f09ffe17ecd101a8c4bd7e605081325b4e34ca2e8bcbeeeec16d174e5d597'))['folds'][fold]
    if cal['target']!=registry['folds'][fold]['target'] or cal['fold']!=fold:
        raise ValueError('wrong fixed gain')
    blocks,mean,scale=load_blocks(fold,work)
    print(f'fold {fold}: 360 guarded block objectives ready',flush=True)
    wave,mse=Adam(),Adam()
    history=[]
    for epoch in range(4):
        permutation=np.random.default_rng([SEED,fold,epoch]).permutation(len(blocks))
        metrics=[]
        for batch in permutation.reshape(-1,6):
            gw=np.zeros_like(wave.weights)
            gm=np.zeros_like(mse.weights)
            for i in batch:
                g,score,anchor=loss_gradient(blocks[i],wave.weights,cal['gain'],True)
                m,_,ordinary=loss_gradient(blocks[i],mse.weights,cal['gain'],False)
                gw+=g
                gm+=m
                metrics.append([score,anchor,ordinary])
            rate=.002 if epoch<3 else .0006
            wave.update(gw/len(batch),rate)
            mse.update(gm/len(batch),rate)
        avg=np.mean(metrics,axis=0)
        row=dict(epoch=epoch,updates=wave.step,mean_in_batch_waveform_estoi=float(avg[0]),
                 waveform_low_log_magnitude_mse=float(avg[1]),matched_low_log_magnitude_mse=float(avg[2]))
        history.append(row)
        print(f'fold {fold} epoch {epoch} donor eSTOI {avg[0]:.5f}, MSE {avg[1]:.5f}/{avg[2]:.5f}',flush=True)
    usable=sum(bool(b.metric.usable) for b in blocks)
    del blocks
    out=work/'out'
    path=out/f'weights-{fold}.npz'
    mean,scale=mean.astype(np.float32),scale.astype(np.float32)
    w,m=wave.weights.astype(np.float32),mse.weights.astype(np.float32)
    store(path,mean=mean,scale=scale,waveform=w,mse=m)
    predictions=predict(fold,out,registry,mean,scale,w,m)
    write(out/f'fold-{fold}.json',dict(fold=fold,target=cal['target'],donors=list(DONORS),gain=cal['gain'],
          protocol_sha256=PROTOCOL,weights_sha256=digest(path),predictions=predictions,epochs=history,
          updates_per_arm=wave.step,unique_blocks=360,usable_waveform_blocks=usable,
          unique_donor_seconds=12*(END-START)/50,donor_manifest_sha256=digest(work/'donors'/f'fold-{fold}/manifest.json'),
          code_sha256={f:digest(HERE/f) for f in ('data.py','carrier.py','estoi.py','train.py')}))
    print(f'fold {fold} forecasts frozen',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fold',type=int,choices=range(4))
    p.add_argument('--work',type=Path,default=WORK)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        fit(args.fold,args.work)
