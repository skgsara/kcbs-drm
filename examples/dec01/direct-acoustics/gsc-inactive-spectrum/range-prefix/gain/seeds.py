"""Check the full 16-bit EVS noise set and polarity under confirmed seed resets."""
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

from bound import HERE, OUT, PREFIX, EARLIER, STREAMS, features,codebook, prefix, engine, read, ranks, digest
sys.path.insert(0,str(PREFIX.parent/'next-band/range'))
from ranks import candidates
from evs_gsc_spectral_innovation import two_pulse_tables

REG='ce549de8cd5f62febb672d2f0b99041cba1ff1667c5f91e600a12b603b86227e'
ALL=np.arange(65536,dtype=np.int32)


@lru_cache(maxsize=1)
def noise():
    seed=ALL.copy()
    seq=[]
    for j in range(96):
        seed=(seed.astype(np.int64)*31821+13849).astype(np.uint16)
        if j>=80:
            seq.append(np.float32(.35)*(seed.view(np.int16).astype(float)/32768))
    return np.asarray(seq).T.copy()


def transform(vec):
    p=0;c=0
    for value in vec[vec!=0]:
        if value>0:
            p+=1;c=c*8
        else:
            c+=3
    return min(6,p),c%65536


@lru_cache(maxsize=1024)
def tails(ranks6,sign7):
    rr=np.frombuffer(ranks6,'<i2')
    vectors=two_pulse_tables()[0][:,rr].reshape(-1,16)
    choices={transform(v) for v in vectors}
    return tuple(sorted({(min(6,p+(s==0)),(8*c if s==0 else c+3)%65536)
                         for p,c in choices for s in ((0,1) if sign7<0 else (sign7,))}))


@lru_cache(maxsize=4096)
def legal_seeds(transformed,tail):
    p,c=transformed
    classes={(1<<min(16,3*(p+q)),(c*8**q+d)%(1<<min(16,3*(p+q)))) for q,d in tail}
    if (1,0) in classes:
        return ALL
    mask=np.zeros(65536,bool)
    for modulus,r in classes:
        mask[r::modulus]=True
    return np.flatnonzero(mask).astype(np.int32)


def reset(w,m,coords,rows):
    result=np.zeros(len(rows),bool)
    for i,n in enumerate(rows):
        if n<1 or coords[n]!=coords[n-1]+1 or not m[n-1,0]:
            continue
        prev=int(w[n-1,0])>>3
        if prev in (2,7,12):
            result[i]=True
        elif n>=2 and coords[n-2]+2==coords[n] and m[n-2,0] and int(w[n-2,0])>>3<=20:
            result[i]=prev in (0,1,5,6,10,11,15,16,17,18,19,20)
    return result


@lru_cache(maxsize=4096)
def polarity(lead,packed,tail):
    axis=features(3,2736,lead,packed)['affine']
    norm=np.linalg.norm(axis)
    if norm<1e-7:
        return None
    a=axis/norm
    idx=np.frombuffer(packed,'<i4')
    all_seeds=0
    minimum=np.inf
    witness=(-1,-1)
    rng=noise()
    for r in idx:
        u0=codebook(3,2736)[lead,r].astype(np.int32)
        eligible=np.repeat(2*(u0.reshape(8,2)**2).sum(axis=1)<u0@u0,2)
        u=u0/np.linalg.norm(u0)
        phase=ALL if tail is None else legal_seeds(transform(u0),tail)
        all_seeds+=len(phase)
        w=a*eligible
        for k in range(0,len(phase),256):
            subset=phase[k:k+256]
            score=u@a+rng[subset]@w
            n=int(score.argmin())
            if score[n]<minimum:
                minimum=float(score[n]);witness=(int(r),int(subset[n]))
            if minimum< -2.**-15:
                return False,minimum,witness,all_seeds
    return bool(minimum>2.**-15),minimum,witness,all_seeds


def check_source(w,m,coords,pre):
    rows,low,mask,sign,flags=pre
    rg=candidates(w[rows],m[rows],98)
    resets=reset(w,m,coords,rows)
    out=[]
    for i,n in enumerate(rows):
        lead=int(sign[i,3])
        if lead<0:
            continue
        rr,_=ranks(flags[i,1],low[i,3],mask[i,3],4,2736)
        packed=rr.astype('<i4').tobytes()
        unconstrained=polarity(lead,packed,None)
        if unconstrained is None:
            continue
        conditioned=unconstrained
        if resets[i]:
            last=int(w[n,29]>>7) if m[n,29] else -1
            tail=tails(rg[i].astype('<i2').tobytes(),last)
            conditioned=polarity(lead,packed,tail)
        out.append((coords[n],resets[i],unconstrained[0],unconstrained[1],*unconstrained[2],
                    conditioned[0],conditioned[1],*conditioned[2]))
    return np.array(out,dtype=float).reshape(-1,10)


def counts(data):
    return dict(words=len(data),source_proven_resets=int(data[:,1].sum()),all_seed_positive=int(data[:,2].sum()),
                reset_conditioned_positive=int(data[:,6].sum()),reset_only_extra=int((data[:,6]-data[:,2]).sum()),
                negative_witness_all_seed=int((data[:,3]<-2.**-15).sum()),
                negative_witness_conditioned=int((data[:,7]<-2.**-15).sum()))


def run():
    assert digest(HERE/'seed-protocol.md')==REG
    sr=STREAMS['nov28-cf32']
    rep=json.loads((sr/'report.json').read_bytes())
    p=sr/rep['direct_slots']['file']
    with np.load(p) as z:
        w=z['direct_octets'].reshape(-1,33);m=z['direct_octet_mask'].reshape(-1,33)
        coords=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
    with np.load(EARLIER/'nov28-prefixes.npz') as z:
        rs=np.searchsorted(coords,z['98_3_native'])
        low,known,sg=(np.zeros((len(rs),5),np.int32) for j in range(3))
        low[:,3],known[:,3],sg[:,3]=[z['98_3_'+k] for k in ('low','mask','sign')]
        f=np.zeros((len(rs),3,258),np.uint8);f[:,1]=z['98_3_flags']
    data=check_source(w,m,coords,(rs,low,known,sg,f))
    path=OUT/'seeds.npz'
    np.savez_compressed(path,results=data)
    sumry=dict(protocol_sha256=REG,program_sha256=digest(Path(__file__)),archive=digest(path),
               source_profile=digest(EARLIER/'nov28-prefixes.npz'),**counts(data))
    (HERE/'seeds.json').write_text(json.dumps(sumry,indent=2)+'\n')


if __name__=='__main__':
    run()
