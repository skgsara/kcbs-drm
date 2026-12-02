"""Data-only CPU inference for the frozen observable broadcast repeat-rate model."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.ndimage import uniform_filter1d

from evs_direct_tcx_pitch import _lag,tcx_ltp_pitch_fields
from evs_generic_pitch import generic_pitch_pairs
from evs_voiced_pitch_bounds import voiced_pitch_bounds
from project_evs_group import DIRECT_COLUMNS as VISIBLE

GRID=np.arange(33.,69.51,.25)
HZ=440*2**((GRID-69)/12)
PENALTY=np.minimum(1.2*abs(GRID[:,None]-GRID),5.)
BATCH=512


def histogram(lags):
    midi=69+12*np.log2((12800/np.asarray(lags))/440)
    low=np.floor(midi).astype(int)
    fraction=midi-low
    return (np.bincount(low%12,1-fraction,minlength=12)+np.bincount((low+1)%12,fraction,minlength=12))/len(midi)


def design(words):
    if words.dtype!=np.uint8 or words.ndim!=2 or words.shape[1]!=33 or np.any(words[:,~VISIBLE]):
        raise ValueError('Expected only the 22 received octets in their native word positions')
    mask=np.broadcast_to(VISIBLE,words.shape)
    counts=np.zeros((len(words),3,12))
    support=((words[:,0]&0xfc)==0xfc)&((words[:,6]&0x18)==0x18)
    allowed=np.ones((len(words),len(GRID)),bool)
    for octet in np.unique(words[support,6]):
        selected=support&(words[:,6]==octet)
        fields=tcx_ltp_pitch_fields(words[np.flatnonzero(selected)[0]],VISIBLE)
        allowed[selected]=False
        for kind in ('long','short'):
            lo,hi=fields[kind+'_index']
            counts[selected,0]+=histogram([_lag(v) for v in range(lo,hi+1)])/2
            lo,hi=fields[kind+'_hz']
            allowed[selected]|=(HZ>=lo)&(HZ<=hi)
    generic=generic_pitch_pairs(words,mask)
    for i in np.flatnonzero(np.isfinite(generic).any(axis=(1,2))):
        paired=[histogram(row[np.isfinite(row)]) for row in generic[i] if np.isfinite(row).any()]
        counts[i,1]=np.mean(paired,axis=0)
    lower,upper,_=voiced_pitch_bounds(words,mask)
    lo,hi=lower[:,0],upper[:,0]
    for a,b in np.unique(np.c_[lo[np.isfinite(lo)],hi[np.isfinite(lo)]],axis=0):
        counts[(lo==a)&(hi==b),2]=histogram(np.arange(a,b+.125,.25))
    visible=words[:,VISIBLE]
    local=np.column_stack((visible,np.unpackbits(visible,axis=1),counts.reshape(len(words),36))).astype(np.float32)
    context=np.column_stack((local[:,-36:],np.unpackbits(words[:,0,None],axis=1)))
    features=np.column_stack((local,uniform_filter1d(context,5,axis=0,mode='nearest'),
                              uniform_filter1d(context,11,axis=0,mode='nearest'))).astype(np.float32)
    return features,support,allowed


def load_model(path):
    with np.load(path,allow_pickle=False) as store:
        model={name:store[name] for name in store}
    if set(model)!={'roots','feature','threshold','left','right','distribution','n_features'} or (
            model['roots'].shape!=(96,) or model['distribution'].shape[1]!=len(GRID) or
            model['n_features'].item()!=322):
        raise ValueError('Unexpected repeat-rate forest')
    return model


def probabilities(x, model):
    rows=np.arange(len(x))
    total=np.zeros((len(rows),len(GRID)))
    features,threshold,left,right=(model[key] for key in ('feature','threshold','left','right'))
    for root in model['roots']:
        node=np.full(len(rows),root,dtype=np.int32)
        for _ in range(17):
            active=rows[features[node]>=0]
            if not len(active):
                break
            pos=node[active]
            go_left=x[active,features[pos]]<=threshold[pos]
            node[active]=np.where(go_left,left[pos],right[pos])
        if np.any(features[node]>=0):
            raise ValueError('Forest exceeds registered depth')
        total+=model['distribution'][-1-left[node]]
    return total/len(model['roots'])


def scores(words,model):
    for start in range(0,len(words),BATCH):
        stop=min(start+BATCH,len(words))
        lo=max(0,start-5); hi=min(len(words),stop+5)
        x,support,allowed=design(words[lo:hi])
        core=slice(start-lo,stop-lo)
        cond=np.where(allowed[core],1.,.04)
        yield start,np.maximum(probabilities(x[core],model),1e-12)*cond,support[core]


def infer(words,model):
    if not len(words):
        return (np.empty(0,np.uint8),np.empty(0,np.uint8),np.empty(0,bool))
    all_support=np.empty(len(words),bool)
    frame=np.empty(len(words),np.uint8)
    # Backpointers alone grow with run length; page them to temporary disk.
    # The grid has 147 states so an unsigned octet stores one predecessor.
    with TemporaryDirectory() as tmp:
        prior=np.memmap(Path(tmp)/'back',mode='w+',shape=(len(words),len(GRID)),dtype=np.uint8)
        for start,values,support in scores(words,model):
            frame[start:start+len(values)]=np.argmax(values,axis=1)
            all_support[start:start+len(values)]=support
            log=np.log(values)
            for j,local in enumerate(log):
                i=start+j
                if i==0:
                    best=local
                else:
                    table=best[:,None]-PENALTY
                    prev=np.argmax(table,axis=0)
                    prior[i]=prev
                    best=local+table[prev,np.arange(len(GRID))]
        sequence=np.empty(len(words),np.uint8)
        sequence[-1]=np.argmax(best)
        for i in range(len(words)-2,-1,-1):
            sequence[i]=prior[i+1,sequence[i+1]]
        del prior
    return sequence,frame,all_support


def sonification(sequence):
    freq=HZ[sequence]
    centers=320+640*np.arange(len(freq))
    phase=0.
    for start in range(0,len(freq),BATCH):
        stop=min(start+BATCH,len(freq))
        samples=np.arange(start*640,stop*640)
        interp=np.interp(samples,centers,freq)
        phases=np.cumsum(np.r_[phase,2*np.pi*interp/32000])[1:]
        phase=phases[-1]
        pcm=np.rint(6340*(np.sin(phases)+.2*np.sin(2*phases))).astype('<i2')
        yield start,pcm.reshape(-1,640)
