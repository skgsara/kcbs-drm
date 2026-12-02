"""Fit six-second source descriptors and donor spectral errors using only authored controls."""
import argparse
import json
from pathlib import Path

import numpy as np

from fresh import HERE, OUT, WORK, digest, write


def windows(n):
    if n<50:
        return []
    if n<=300:
        return [(0,n)]
    starts=np.unique(np.r_[np.arange(0,n-299,150),n-300])
    return [(int(a),int(a)+300) for a in starts]


def descriptor(x):
    category,field,seen,coarse=np.split(x,[37,63,89],axis=1)
    if coarse.shape[1]!=26 or not np.isfinite(x).all():
        raise ValueError('Unexpected physical or coarse field layout')
    counts=seen.sum(0)
    mean=(field*seen).sum(0)/np.maximum(1,counts)
    var=(((field-mean)**2)*seen).sum(0)/np.maximum(1,counts)
    return np.r_[category.mean(0),seen.mean(0),mean,np.sqrt(var),coarse.mean(0)].astype('f4')


def prepare(out):
    previous=WORK/'temporal/training'
    rows=json.loads((previous/'manifest.json').read_bytes())['sources']
    with np.load(HERE.parent/'artist-spectrum.npz',allow_pickle=False) as z:
        basis=z['basis']
    entries=[]
    for i,r in enumerate(rows):
        path=previous/(r['name']+'.npz')
        if digest(path)!=r['prepared_sha256']:
            raise ValueError('Parent donor inputs changed')
        with np.load(path,allow_pickle=False) as z:
            x,delta,good=z['x'],z['delta'][:,:159],z['good'][:,0]
        for a,b in windows(len(x)):
            use=good[a:b]
            if use.sum()>=50:
                entries.append((i,descriptor(x[a:b]),delta[a:b][use].mean(0) @ basis))
    donor=np.array([e[0] for e in entries],dtype='i4')
    desc=np.stack([e[1] for e in entries])
    target=np.stack([e[2] for e in entries]).astype('f4')
    ids=np.unique(donor)
    if len(ids)!=119:
        raise ValueError('Empty donor source')
    mean=np.mean([desc[donor==i].mean(0,dtype='f8') for i in ids],0)
    var=np.mean([np.mean((desc[donor==i]-mean)**2,0) for i in ids],0)
    scale=np.maximum(.1,np.sqrt(var))
    norm=np.clip((desc-mean)/scale,-6,6).astype('f4')
    np.savez_compressed(out,donor=donor,norm=norm,target=target,mean=mean,scale=scale,basis=basis,
                        perm=np.random.default_rng(2026120317).permutation(len(entries)))
    write(out.with_suffix('.json'),dict(protocol_sha256=digest(HERE/'protocol.md'),trainer_sha256=digest(Path(__file__)),
          donor_manifest_sha256=digest(previous/'manifest.json'),registrations_sha256=digest(OUT/'registration.json'),
          weights_sha256=digest(out),donors=len(ids),windows=len(entries),names=[r['name'] for r in rows]))


def predict(x,weights):
    centers=[]
    corrected=[]
    control=[]
    for a,b in windows(len(x)):
        center=.5*(a+b-1)
        source=np.clip((descriptor(x[a:b])-weights['mean'])/weights['scale'],-6,6)
        dist=np.sqrt(np.mean((weights['norm']-source)**2,1))
        closest=[ix[np.argmin(dist[ix])] for i in np.unique(weights['donor'])
                 for ix in [np.flatnonzero(weights['donor']==i)]]
        selected=np.asarray(closest)[np.argsort(dist[closest],kind='stable')[:8]]
        emphasis=1/np.maximum(.10,dist[selected])
        centers.append(center)
        for index,dest in [(selected,corrected),(weights['perm'][selected],control)]:
            coeff=np.average(weights['target'][index],axis=0,weights=emphasis)
            dest.append((coeff @ weights['basis'].T).astype('f4'))
    at=(np.arange(2*len(x)+1)-1)/2
    mask=np.clip((50*np.arange(1,160)-350)/200,0,1)
    def levels(values):
        if not centers:
            return np.zeros((len(at),159))
        data=np.asarray(values)
        v=np.column_stack([np.interp(at,centers,col) for col in data.T])
        return .5*np.clip(v,-np.log(2),np.log(2))*mask
    return levels(corrected),levels(control)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path)
    prepare(p.parse_args().model)
