"""Fit source-disjoint bounded music-band corrections through the fixed phase renderer."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(HERE.parent/'synthesis'),str(ROOT/'scripts')]
from score import spectral_labels
from evs_direct_tcx import tcx_envelope_fields
from loss import check, loss_gradient, phases, reference

SOURCES=('librosa-brahms','librosa-fishin','librosa-vibeace')
PROTOCOL_SHA='c6ecb6371cdc4e523bef617944644e6a4858b132ebb4e9d8278a2e5a444f77f6'
ARMS=('candidate','mse','calibrated')
BLOCK=24
VISIBLE=np.arange(33)%3!=1


def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def direct_parameters(words,mask):
    tcx=words[:,0]>=0xfc
    hq=(words[:,0]>=0xf8)&~tcx
    params=np.zeros((len(words),9),np.float32)
    params[:,0]=tcx
    params[:,1]=hq
    params[:,2]=~(tcx|hq)
    for i in np.flatnonzero(tcx):
        fields=tcx_envelope_fields(words[i],mask[i])
        g1,g2=fields['gain_index_low'],fields['gain_index_high']
        n1,n2=fields['noise_index_low'],fields['noise_index_high']
        flag=fields.get('ltp_enabled')
        params[i,3:]=[(g1+g2)/254,(g2-g1)/127,(n1+n2)/14,(n2-n1)/7,
                      0 if flag is None else flag,flag is not None]
    return params


def read_input(path):
    with np.load(path,allow_pickle=False) as z:
        base,words,mask,runs=(z[k] for k in ('bands','words','observed','runs'))
        coords=z['coords']
    if (words.shape!=(len(base),33) or base.shape!=(len(coords),32) or not np.isfinite(base).all()
            or words[:,~VISIBLE].any() or not np.array_equal(mask,np.broadcast_to(VISIBLE,words.shape))):
        raise ValueError('invalid initial music spectrum or direct projection')
    features=np.empty((len(words),32,19),np.float32)
    parameters=direct_parameters(words,mask)
    N=np.arange(32)
    for start,end in runs:
        b=base[start:end]
        ix=np.arange(len(b))
        near=b[np.clip(ix[:,None]+np.arange(-2,3),0,len(ix)-1)]
        mean=b.mean(axis=1,keepdims=True)
        x=features[start:end]
        x[:,:,0]=N/31.
        x[:,:,1]=b
        x[:,:,2]=b-mean
        x[:,:,3]=b-b[:,np.maximum(N-1,0)]
        x[:,:,4]=b-b[:,np.minimum(N+1,31)]
        x[:,:,5]=b-near[:,1]
        x[:,:,6]=b-near[:,3]
        x[:,:,7]=near.mean(axis=1)-b
        x[:,:,8]=near.std(axis=1)
        x[:,:,9]=near[:,1:4].mean(axis=2).std(axis=1)[:,None]
        x[:,:,10:]=parameters[start:end,None,:]
    return coords,base,features,runs


@dataclass
class Donor:
    base: np.ndarray
    feat: np.ndarray
    runs: np.ndarray
    mel: np.ndarray
    ref_db: np.ndarray
    active: np.ndarray


class Estimator:
    def __init__(self, n_features, seed, scalar):
        self.scalar=scalar
        if scalar:
            self.weights=[np.zeros(1,np.float64)]
        else:
            rng=np.random.default_rng(seed)
            self.weights=[(rng.standard_normal((n_features,24))/np.sqrt(n_features)).astype(np.float32),
                          np.zeros(24,np.float32),np.zeros(24,np.float32),np.zeros(1,np.float32)]
        self.m=[np.zeros_like(v) for v in self.weights]
        self.v=[np.zeros_like(v) for v in self.weights]
        self.steps=0

    def forward(self,x,b):
        if self.scalar:
            t=np.tanh(self.weights[0]/1.5)
            return b+1.5*t,(None,t)
        w,bias,v,offset=self.weights
        h=np.tanh(x @ w+bias)
        t=np.tanh((h @ v+offset)/1.5)
        return b+1.5*t,(h,t)

    def step(self,x,back_state,d_band,rate):
        h,t=back_state
        g=(d_band*(1-t**2)).ravel()
        if self.scalar:
            grads=[np.array([g.sum()])]
        else:
            h=h.reshape(-1,h.shape[-1])
            dx=x.reshape(-1,x.shape[-1])
            dh=g[:,None]*self.weights[2]*(1-h*h)
            grads=[dx.T @ dh,dh.sum(axis=0),h.T@g,np.asarray([g.sum()])]
        self.steps+=1
        for w,m,v,grad in zip(self.weights,self.m,self.v,grads,strict=True):
            m*=.9
            m+=.1*grad
            v*=.999
            v+=.001*grad**2
            w-=rate*(m/(1-.9**self.steps))/(np.sqrt(v/(1-.999**self.steps))+1e-8)


def fit(work,index):
    if digest(HERE/'protocol.md')!=PROTOCOL_SHA:
        raise ValueError('wrong frozen training protocol')
    folder=work/'input'/f'fold-{index if index<3 else "rf"}'
    train_names=[s for i,s in enumerate(SOURCES) if index!=i]
    test_names=[SOURCES[index]] if index<3 else ['3205','6140']
    donors=[]
    records={}
    blocks=[]
    for k,name in enumerate(train_names):
        path=folder/(name+'.npz')
        _,b,x,runs=read_input(path)
        pcm_path=work/'input/pcm'/(name+'.npy')
        pcm=np.load(pcm_path,allow_pickle=False)
        if pcm.dtype!=np.int16 or pcm.shape!=(len(b),640):
            raise ValueError('invalid donor stock PCM')
        log,hits=reference(pcm)
        donors.append(Donor(b,x,runs,spectral_labels(pcm.ravel()),log,hits))
        records[name]=dict(input_sha256=digest(path),pcm_file_sha256=digest(pcm_path),
                           frames=len(b),active=int(hits.sum()))
        blocks.extend((k,s) for lo,hi in runs for s in range(lo,hi-BLOCK+1,BLOCK))
    values=np.vstack([r.feat.reshape(-1,19) for r in donors])
    mean=values.mean(axis=0,dtype=np.float64).astype(np.float32)
    scale=np.maximum(values.std(axis=0,dtype=np.float64),.1).astype(np.float32)
    del values
    for row in donors:
        row.feat=np.clip((row.feat-mean)/scale,-6,6)
    models={key:Estimator(19,20270103+index,key=='calibrated') for key in ARMS}
    trace=[]
    for epoch in range(18):
        ordering=np.random.default_rng([20270103,index,epoch]).permutation(len(blocks))
        total={k:0. for k in ARMS}
        for j in range(0,len(blocks),6):
            batch=[blocks[q] for q in ordering[j:j+6]]
            def stack(key):
                return np.stack([getattr(donors[i],key)[s:s+BLOCK] for i,s in batch])
            x,b,y=stack('feat'),stack('base'),stack('mel')
            phi=np.stack([phases((BLOCK,),np.random.default_rng([20270103,index,epoch,SOURCES.index(train_names[i]),s]))
                          for i,s in batch])
            db,active=stack('ref_db'),stack('active')
            for key,net in models.items():
                estimate,cache=net.forward(x,b)
                if key=='mse':
                    error=estimate-y
                    val,dy=np.mean(error**2),2*error/error.size
                else:
                    val,dy=loss_gradient(estimate,y,phi,db,active)
                net.step(x,cache,dy,.002 if epoch<12 else .0007)
                total[key]+=len(batch)*val
        trace.append({key:float(val/len(blocks)) for key,val in total.items()})
        if (epoch+1)%6==0:
            print(index,epoch+1,trace[-1],flush=True)
    out=work/'models'
    out.mkdir(exist_ok=True)
    arrays={f'{key}_{i}':w for key,net in models.items() for i,w in enumerate(net.weights)}
    weights=out/f'weights-{index}.npz'
    with weights.open('xb') as dest:
        np.savez_compressed(dest,mean=mean,scale=scale,**arrays)
    results={}
    for name in test_names:
        inp=folder/(name+'.npz')
        coord,b,x,_=read_input(inp)
        x=np.clip((x-mean)/scale,-6,6)
        estimates={k:net.forward(x,b)[0].astype(np.float32) for k,net in models.items()}
        if any(v.shape!=b.shape or not np.isfinite(v).all() for v in estimates.values()):
            raise ValueError('invalid test envelope')
        path=out/(name+'.npz')
        with path.open('xb') as f:
            np.savez_compressed(f,coordinates=coord,ridge=b,**estimates)
        results[name]=dict(input_sha256=digest(inp),output_sha256=digest(path),rows=len(b))
    report=dict(fold=index,donors=records,gradient_check=check(),blocks=len(blocks),epochs=trace,predictions=results,
                scalar_log_shift=float(1.5*np.tanh(models['calibrated'].weights[0][0]/1.5)),
                weights_sha256=digest(weights),protocol_sha256=PROTOCOL_SHA,
                training_code_sha256=digest(Path(__file__)),loss_code_sha256=digest(HERE/'loss.py'))
    with (out/f'fit-{index}.json').open('x') as dest:
        json.dump(report,dest,indent=2,allow_nan=False)
        dest.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('fold',type=int,choices=range(4))
    a=p.parse_args()
    fit(a.work,a.fold)
