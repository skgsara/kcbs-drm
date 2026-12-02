"""Masked correlations and absolute period scores for coherent 20 ms source clocks."""
from pathlib import Path
import numpy as np

from study import checked, digest, read


def arrays(path,info):
    with np.load(checked(path/info['file'],info['sha256']),allow_pickle=False) as z:
        return {key:z[key] for key in z.files}


class Match:
    """The score of a complete query is additive before the reference normalization."""
    def __init__(self,q,r):
        self.size=len(q['valid'])
        self.positions=len(r['hz'])-self.size+1
        self.g=np.asarray(q['valid'],bool)
        self.n=int(self.g.sum())
        self.m=int(q['mask'].sum())
        if self.n==0 or self.positions<=0:
            raise ValueError('Empty query or reference')
        qr=q['rhythm']
        self.q=np.where(self.g[:,None],qr-qr[self.g].mean(axis=0),0)
        self.qnorm=np.sqrt(np.sum(self.q**2,axis=0))
        self.x=np.ascontiguousarray((r['rhythm']-r['rhythm'].mean(axis=0)).T)
        self.x2=self.x*self.x
        self.q_hz,self.r_hz=q['hz'],r['hz']
        self.q_pitch,self.r_pitch=q['mask'],r['mask']
        self.ref_cents=1200*np.log2(np.maximum(r['hz'],1))
        self.similarity={}

    def terms(self,lo,hi):
        mask=self.g[lo:hi].astype(float)
        n=len(self.r_hz)-(hi-lo)+1
        out=np.zeros((13,n))
        for j,(x,y) in enumerate(zip(self.x,self.x2)):
            out[j]=np.correlate(x,self.q[lo:hi,j],'valid')
            out[4+j]=np.correlate(x,mask,'valid')
            out[8+j]=np.correlate(y,mask,'valid')
        for slot in np.flatnonzero(self.q_pitch[lo:hi]):
            h=self.q_hz[lo+slot]
            if h not in self.similarity:
                self.similarity[h]=np.exp(-.5*((1200*np.log2(h)-self.ref_cents)/75)**2)*self.r_pitch
            out[12]+=self.similarity[h][slot:slot+n]
        return out

    def reduce(self,v):
        denominator=self.qnorm[:,None]*np.sqrt(np.maximum(0,v[8:12]-(v[4:8]**2)/self.n))
        r=np.divide(v[:4],denominator,out=np.zeros_like(v[:4]),where=denominator>1e-8).mean(axis=0)
        pitch=v[12]/max(1,self.m)
        return {'rhythm':r,'pitch':pitch,'combined':(r+pitch)*.5}

    def scores(self):
        return self.reduce(self.terms(0,self.size))

    def permutations(self,orders,label):
        if self.size%20:
            raise ValueError('Block permutation requires a whole number of 0.4 s blocks')
        blocks=[self.terms(i,i+20) for i in range(0,self.size,20)]
        all_max=[]
        for order in orders:
            v=np.zeros((13,self.positions))
            for dest,idx in enumerate(order):
                j=20*dest
                v+=blocks[idx][:,j:j+self.positions]
            scores=self.reduce(v)[label]
            all_max.append(float(scores.max()))
        return np.array(all_max)


def best(metrics,label):
    which=max(metrics,key=lambda name:float(metrics[name][label].max()))
    scores=metrics[which][label]
    index=int(np.argmax(scores))
    competing={name:dict(word=int(np.argmax(col[label])), score=float(col[label].max()))
               for name,col in metrics.items()}
    other=max(v['score'] for k,v in competing.items() if k!=which)
    rival=np.abs(np.arange(len(scores))-index)>200
    second=int(np.argmax(np.where(rival,scores,-np.inf)))
    return dict(track=which,start_word=index,start_seconds=.02*index,score=float(scores[index]),
                other_track_score=other,disjoint_word=second,disjoint_score=float(scores[second]),
                by_track=competing)


def range_query(q,start,stop):
    return {k:v[start:stop] for k,v in q.items()}


def shuffled(seed):
    rng=np.random.default_rng(seed)
    initial=np.arange(25)
    orders=[]
    while len(orders)<99:
        v=rng.permutation(initial)
        if not np.array_equal(v,initial):
            orders.append(v)
    return orders+[np.roll(initial,5)]
