"""Fit the single moving sub-4 kHz coordinate, freeze its two predictors and dose on donors."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from pystoi import stoi
from threadpoolctl import threadpool_limits

import envelope as h


def measure(a,b,seed):
    np.random.seed(seed)
    return float(stoi(a.astype(float),b.astype(float),32000,extended=True))


def donor(row):
    files={k:h.check(h.ROOT/row[k]['path'],row[k]['sha256']) for k in ('stock','words','protected')}
    sr,pcm=wavfile.read(files['protected'],mmap=True)
    stock=np.memmap(files['stock'],dtype='<i2',mode='r')
    w=np.load(files['words'],mmap_mode='r')
    if sr!=32000 or len(pcm)!=52*32000 or row['seconds']!=[240,292]:
        raise ValueError('Changed donor slice')
    return pcm,stock,w


def prepare(row,start,stop):
    pcm,stock,words=donor(row)
    sl=slice(start*32000,stop*32000)
    p=pcm[sl];q=stock[sl];w=words[start*50:stop*50]
    base=h.bands(p)
    target=h.target(base,h.bands(q))
    shared,extra=h.design(w,base)
    return p,q,w,target,shared,np.column_stack((shared,extra))


def fit():
    h.check(h.HERE/'protocol.md',h.PROTO)
    h.check(h.HERE/'donor-clock.md',h.CLOCK)
    h.check(h.WORK/'donors.json',h.digest(h.HERE/'donors.json'))
    data=h.read(h.WORK/'donors.json')['sources']
    cov=np.zeros((15,15))
    targets=[];common=[];direct=[]
    for name,row in data.items():
        _,_,_,r,xb,xf=prepare(row,1,35)
        cov+=r.T @ r/(len(r)*len(data))
        targets.append(r);common.append(xb);direct.append(xf)
    eig,vec=np.linalg.eigh(cov)
    v=vec[:,-1]
    v*=np.sign(v[np.argmax(np.abs(v))])
    y=np.concatenate(targets) @ v
    models={name:h.learn(np.concatenate(x),y) for name,x in [('common',common),('direct',direct)]}
    store={'direction':v}
    for k,m in models.items():
        store.update({k+'_'+p:a for p,a in m.items()})
    with (h.WORK/'model.npz').open('xb') as f:
        np.savez(f,**store)
    rows={}
    for i,(name,row) in enumerate(data.items()):
        pcm,stock,_,r,xb,xf=prepare(row,42,51)
        t=r @ v
        direct=h.predict(xf,models['direct'])
        common=h.predict(xb,models['common'])
        seed=h.SEED+100+i
        base=measure(stock,pcm,seed)
        doses={}
        for d in (.25,.5,1.):
            signed,n=h.render(pcm,direct,v,d)
            doses[str(d)]=dict(estoi=measure(stock,signed,seed),clipped=n)
        oracle,n=h.render(pcm,t,v,1.)
        rows[name]=dict(protected=base,oracle=measure(stock,oracle,seed),doses=doses,
                        direct_r=float(np.corrcoef(t,direct)[0,1]),common_r=float(np.corrcoef(t,common)[0,1]),
                        captured_fraction=float(np.sum(t**2)/np.sum(r**2)),oracle_clipped=n)
    improvements={d:float(np.median([row['doses'][str(d)]['estoi']-row['protected'] for row in rows.values()])) for d in (.25,.5,1.)}
    chosen=max(improvements,key=improvements.get)
    h.save(h.WORK/'fit.json',dict(protocol_sha256=h.PROTO,clock_sha256=h.CLOCK,donors_sha256=h.digest(h.WORK/'donors.json'),
        model_sha256=h.digest(h.WORK/'model.npz'),renderer_sha256=h.digest(h.HERE/'envelope.py'),fit_sha256=h.digest(Path(__file__)),
        training_seconds=16*34,calibration_seconds=16*9,band_centres_hz=h.CENTRES.tolist(),direction=v.tolist(),
        eigenvalues_descending=eig[::-1].tolist(),training_variance_fraction=float(eig[-1]/eig.sum()),
        calibration_median_change=improvements,dose=chosen,speakers=rows))


if __name__=='__main__':
    with threadpool_limits(1):
        fit()
