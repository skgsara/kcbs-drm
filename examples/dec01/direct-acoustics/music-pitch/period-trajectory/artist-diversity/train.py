"""Fit two source-balanced absolute-rate residual estimators using stock training music."""
from hashlib import sha256
import sys

import numpy as np
from threadpoolctl import threadpool_limits
import runtime as r

sys.path.insert(0,str(r.PERIOD))
from predict import periods

def sources():
    original=r.BASE/'music-donor-spectrum/donors'
    initial=r.read(original/'manifest.json',r.FIRST)['sources']
    fma=r.read(r.ART/'stock/stock.json',r.FMA)['sources']
    extra=r.read(r.ART/'recording-spectrum/sources.json',r.NEW)['sources']
    seen={row['artist_id'] for row in fma if row['role']=='training'}
    held={row['artist_id'] for row in fma+extra if row['role'] in ('test','new_test')}
    if len(seen)!=112 or len(held)!=23 or seen&held or len(initial)!=7:
        raise ValueError('Incorrect or overlapping musical rosters')
    for name,row in initial.items():
        yield name,r.checked(original/row['file'],row['sha256']),row.get('words_sha256'),row.get('stock_pcm_sha256')
    for row in fma:
        if row['role']=='training':
            name=f"{row['track_id']:06d}"
            yield 'fma-'+name,r.checked(r.ART/'stock'/(name+'.npz'),row['track_sha256']),None,None

def prepare(model):
    data=[]
    records={}
    for name,path,wp,sp in sources():
        with np.load(path,allow_pickle=False) as z:
            words=z['words']; pcm=z['stock']
        if wp and (wp!=sha256(words.tobytes()).hexdigest() or sp!=sha256(pcm.tobytes()).hexdigest()):
            raise ValueError('Changed historical donor')
        x,_,allowed=r.physical.design(words)
        hz,strength,volume=periods(pcm,32000)
        active=(strength>=.55)&(volume>max(volume)*10**(-50/20))
        records[name]=dict(file_sha256=r.digest(path),frames=len(x),eligible=int(active.sum()))
        if not active.any():
            if not name.startswith('fma-'):
                raise ValueError('Previously eligible original donor is empty')
            continue
        y=(69+12*np.log2(hz[active]/440)).astype('f4')
        xx=x[active]
        prior=np.log(np.maximum(r.physical.probabilities(xx,model),1e-5))+np.where(allowed[active],0.,np.log(.04))
        data.append((xx,prior.astype('f4'),y))
    return data,records

def fit(data):
    rng=np.random.default_rng(2026120325)
    mean=np.mean([x.mean(axis=0,dtype='f8') for x,p,y in data],axis=0)
    scale=np.sqrt(np.mean([((x-mean)**2).mean(0) for x,p,y in data],axis=0))
    mean=mean.astype('f4');scale=np.maximum(scale,.05).astype('f4')
    x=np.concatenate([np.clip((v-mean)/scale,-6,6) for v,_,_ in data])
    prior=np.concatenate([p for _,p,_ in data])
    freq=np.concatenate([y for _,_,y in data])
    ns=np.array([len(a[0]) for a in data])
    starts=np.r_[0,np.cumsum(ns)[:-1]]
    hs=128
    params=[(rng.standard_normal((x.shape[1],hs))/np.sqrt(x.shape[1])).astype('f4'),np.zeros(hs,'f4'),
            np.zeros((hs,len(r.physical.GRID)),'f4'),np.zeros(len(r.physical.GRID),'f4')]
    moments=[[np.zeros_like(v),np.zeros_like(v)] for v in params]
    grid=r.physical.GRID.astype('f4')
    losses=[]
    for step in range(1,1201):
        ids=rng.integers(len(ns),size=512)
        sel=starts[ids]+rng.integers(ns[ids])
        z=x[sel]
        target=np.exp(-.5*((freq[sel,None]-grid)/.7)**2)
        target/=target.sum(1,keepdims=True)
        h=np.tanh(z@params[0]+params[1])
        d=np.tanh((h@params[2]+params[3])/2.5)
        logits=prior[sel]+2.5*d
        p=np.exp(logits-logits.max(axis=1,keepdims=True))
        p/=p.sum(axis=1,keepdims=True)
        resid=(p-target)*(1-d*d)/len(sel)
        upstream=(resid@params[2].T)*(1-h*h)
        grads=(z.T@upstream,upstream.sum(0),h.T@resid,resid.sum(0))
        for value,grad,(m,v) in zip(params,grads,moments):
            m*=.9;m+=.1*grad
            v*=.999;v+=.001*grad**2
            value-=.001*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        if step in (1,100,400,800,1200):
            losses.append([step,float(-np.sum(target*np.log(np.maximum(p,1e-30)))/len(p))])
    out=dict(zip(('hidden','hidden_bias','out','out_bias'),params))
    return dict(mean=mean,scale=scale,**out),losses

def run():
    r.checked(r.HERE/'protocol.md',r.PROTOCOL)
    r.WORK.mkdir(exist_ok=True,parents=True)
    data,rows=prepare(r.prior())
    fits={}
    for k,roster in [('matched',data[:7]),('diverse',data)]:
        model,loss=fit(roster)
        path=r.WORK/(k+'.npz')
        with path.open('xb') as f:
            np.savez_compressed(f,**model)
        fits[k]=dict(file=path.name,sha256=r.digest(path),donors=len(roster),training_loss=loss)
        print(k,loss,flush=True)
    r.write(r.WORK/'fit.json',dict(protocol_sha256=r.PROTOCOL,train_sha256=r.digest(r.HERE/'train.py'),
           runtime_sha256=r.digest(r.HERE/'runtime.py'),prior_sha256=r.MODEL,donors=rows,fits=fits))

if __name__=='__main__':
    with threadpool_limits(1):
        run()
