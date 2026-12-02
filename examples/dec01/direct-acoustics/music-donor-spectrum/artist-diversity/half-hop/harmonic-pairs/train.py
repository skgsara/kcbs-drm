"""Fit adjacent-bin contrasts on the 112 stock-controlled production waveforms."""
from pathlib import Path
import numpy as np
from harmonics import A, B, HERE, LOCAL, N, REGION, W, analysis, features, h, render, windows
from fit import error

BASE=h.OUT/"mode-residual"

def source(row):
    path=h.artist.checked(BASE/"training"/(row["name"]+".npy"),row["signed"])
    signed=np.load(path,mmap_mode="r")
    with np.load(h.artist.checked(h.WORK/"stock"/(row["name"]+".npz"),row["source"])) as z:
        return signed,z["words"],z["stock"]


def moments(row):
    signed,words,target=source(row)
    d=analysis(signed,words)
    if not len(d["hops"]):return None,0
    ix=np.arange(len(d["hops"]))[::4]
    frames=windows(target,N)[d["hops"][ix]]
    active=(frames**2).mean(1)>(32768*.001)**2
    ix=ix[active]
    if not len(ix):return None,0
    actual=np.log1p(abs(np.fft.rfft(frames[active]*W)))
    short=d["short"][ix]
    sub={k:v[ix] for k,v in d.items() if k in ("hz","short","long","hops")}
    x=features(sub)
    diff=(actual[:,A]-actual[:,B])-(short[:,A]-short[:,B])
    rows=[]
    for band in range(4):
        cols=REGION==band
        a=x[:,cols,:].reshape(-1,x.shape[-1])
        b=diff[:,cols].ravel()
        rows.append((a.mean(0),b.mean(),a.T@a/len(b),a.T@b/len(b)))
    return rows,len(ix)


def solve(rows):
    result={}
    for key,k in (("local",LOCAL),("complete",16)):
        for region in range(4):
            mu,off,xx,xy=[np.mean([r[region][i] for r in rows],axis=0) for i in range(4)]
            mu=mu[:k]
            cov=xx[:k,:k]-np.outer(mu,mu)
            sd=np.sqrt(np.maximum(.001,np.diag(cov)))
            gram=cov/(sd[:,None]*sd)+.03*np.eye(k)
            coef=np.linalg.solve(gram,(xy[:k]-mu*off)/sd)
            for name,value in (("mu",mu),("offset",off),("sd",sd),("coef",coef)):
                result.setdefault(key+"_"+name,[]).append(value)
    return {k:np.array(v) for k,v in result.items()}


def main():
    reg=h.read(BASE/"prepared.json")
    rows=reg["sources"];assert len(rows)==len({r["artist"] for r in rows})==112
    stats={};counts={}
    for i,row in enumerate(rows):
        item,n=moments(row)
        if n:stats[row["name"]]=item
        counts[row["name"]]=n
        if i%16==0:print(i,n,flush=True)
    learn=solve([stats[r["name"]] for r in rows if r["name"] in stats and not r["development"]])
    strengths=(.25,.5,1.)
    dev={}
    for r in rows:
        if not r["development"]:continue
        signed,words,target=source(r)
        results={"baseline":error(signed,target)}
        for a in strengths:
            waves,info=render(signed,words,learn,a)
            results[str(a)]={k:error(y,target) for k,y in waves.items()}
        dev[r["name"]]=results
    median={str(a):float(np.median([r["baseline"]-r[str(a)]["corrected"] for r in dev.values()])) for a in strengths}
    strength=max(strengths,key=lambda a:median[str(a)])
    weights=solve(list(stats.values()))
    np.savez_compressed(HERE/"weights.npz",**weights)
    h.write(HERE/"fit.json",dict(protocol=h.digest(HERE/"protocol.md"),code=h.digest(Path(__file__)),
       renderer=h.digest(HERE/"harmonics.py"),weights=h.digest(HERE/"weights.npz"),base=reg["model"],
       registry=h.digest(BASE/"prepared.json"),artists=len(stats),sampled_hops=counts,development=dev,
       median_paired_gain=median,strength=strength))
    print(strength,median,flush=True)


if __name__=="__main__":
    main()
