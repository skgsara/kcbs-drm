import sys, os, json, time, numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from xc import *
def tiles(src,NW=960,tmin=None,tmax=None):
    M=src.M>0; d=np.diff(np.r_[0,M.astype(int),0]); st=np.where(d==1)[0]; en=np.where(d==-1)[0]
    w=[]
    for a,b in zip(st,en):
        for g in range(a,b-NW+1,NW):
            t=G0+HOP*(src.k0+g)
            if (tmin is None or t>=tmin) and (tmax is None or t<tmax): w.append(src.k0+g)
    return w
if __name__=='__main__':
    stream=sys.argv[1]
    tgt=Src(f'{W}/feat/stream_{stream}.npz'); tgtR=Src(f'{W}/feat/stream_{stream}.npz',reverse=True)
    res={}
    for rx in ['jl1edu','edo']:
        ref=Src(f'{W}/feat/am_{rx}.npz')
        wins=tiles(ref)
        t1=time.time()
        f=search(ref,tgt,wins); n=search(ref,tgtR,wins)
        print(rx,'windows',len(wins),'secs %.0f'%(time.time()-t1),flush=True)
        res[rx]=dict(fwd=f,null=n)
    json.dump(res,open(f'{W}/out/A_{stream}.json','w'))
