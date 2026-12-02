"""Calibrated excitation and phase-preserving correction of signed INACTIVE words."""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal.windows import hann

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from support import ROOT, BAND_EDGES_HZ, MEANS, fields, factors
from stock import sha, words

PROSODY = HERE.parents[2]/"voiced-pitch/broadcast-prosody"
FIELD = ROOT/"work/dec02-spectrum"
LAB = FIELD/"gsc-low-index-bounds/waveform"
WINDOW = hann(640, sym=False)
FREQ = np.fft.rfftfreq(640, 1/32000)
POWER = np.stack([((FREQ >= a) & (FREQ < b)).astype(float) for a,b in zip(BAND_EDGES_HZ[:8], BAND_EDGES_HZ[1:9])],axis=1)
POWER /= POWER.sum(axis=0)
INTERPOLATION = np.stack([np.interp(FREQ, [0, *(.5*(BAND_EDGES_HZ[:8]+BAND_EDGES_HZ[1:9])), 3100],
                                     np.r_[int(i==0), np.eye(8)[i], 0], right=0) for i in range(8)])
EDGE = np.ones(640)
EDGE[:64] = np.sin(np.linspace(0,np.pi/2,64))**2
EDGE[-64:] = EDGE[:64][::-1]
BAND_WEIGHTS = np.diff(BAND_EDGES_HZ[:9])/2800
ARMS = ("received","marginal","mean","scrambled","level","displaced","interval")
PREDICTORS = ("received","marginal","mean","scrambled","interval")


def pcm(path):
    rate, data = wavfile.read(path,mmap=True)
    if rate != 32000 or data.dtype != np.int16 or data.ndim != 1 or len(data)%640:
        raise ValueError("Expected native 20 ms mono PCM words")
    return data.reshape(-1,640)


def levels(frames):
    energy = np.abs(np.fft.rfft(np.asarray(frames, float)*WINDOW, axis=1)/WINDOW.sum())**2
    return 10*np.log10(np.maximum(energy @ POWER, 1e-5))


def rmsdb(frames):
    return 10*np.log10(max(1e-10,np.einsum('ij,ij->',frames,frames,dtype=float)/frames.size))


def geometry(proj, first, audio):
    with np.load(proj) as z:
        coords=(20*z["ticks"].astype(np.int64)[:,None]+np.arange(20)).ravel()
        w,m=(z[k].reshape(-1,33) for k in ("direct_octets","direct_octet_mask"))
    row,start,sig=fields(w,m)
    rel=coords[row]-first
    ok=(rel>=0)&(rel<len(audio))&(sig[:,::2]==[63,48,1]).all(axis=1)
    row,rel,start,sig=(v[ok] for v in (row,rel,start,sig))
    live=audio[rel].any(axis=1)
    row,rel,start,sig=(v[live] for v in (row,rel,start,sig))
    db=levels(audio[rel])
    mean=20*MEANS[sig[:,1]].astype(float)
    x=np.c_[db, mean, start==72]
    return dict(row=rel, signature=sig, mean=mean, x=x, db=db, words=len(audio))


def truth(data, stream, carrier, stock):
    full=words(stream)
    assert len(full) == len(carrier) == len(stock)
    row,start,allkeys=fields(full,np.ones_like(full,bool))
    where=np.searchsorted(row,data["row"])
    assert np.array_equal(row[where],data["row"])
    key=allkeys[where]
    np.testing.assert_array_equal(key[:,1::2]&data["signature"][:,::2],data["signature"][:,1::2])
    from support import SHAPES,TILT
    mi,a,b=key[:,1::2].T
    exc=20*(np.c_[SHAPES[0][a],SHAPES[1][b]]+(MEANS[mi,None]-TILT)).astype(float)
    target=levels(stock[data["row"]])+rmsdb(carrier)-rmsdb(stock)
    return exc,target


def fit_line(x,y,w):
    mu=np.average(x,axis=0,weights=w)
    std=np.sqrt(np.average((x-mu)**2,axis=0,weights=w))
    std=np.maximum(std,0.2)
    center=np.average(y,axis=0,weights=w)
    xn=(x-mu)/std
    weighted=xn*w[:,None]
    coef=np.linalg.solve(weighted.T@xn + np.eye(xn.shape[1])*0.04*w.sum(), weighted.T@(y-center))
    return dict(mu=mu,std=std,center=center,coef=coef)


def apply(line,x):
    return (x-line["mu"])/line["std"]@line["coef"]+line["center"]


def fit(sources):
    collect=lambda key:np.vstack([s[key] for s in sources])
    x,exc,y=collect("x"),collect("exc"),collect("target")
    m=np.concatenate([s["mean"] for s in sources])[:,None]
    # Limit the influence of the studio speaker with three eligible words.
    w=np.concatenate([np.full(len(s["row"]),1/max(100,len(s["row"]))) for s in sources])
    return dict(proxy=fit_line(x,exc-m,w),transfer=fit_line(np.c_[x,exc-m],y-x[:,:8],w))


@lru_cache(maxsize=2048)
def tables(key):
    _, a,b,left,right=factors(key)
    return [20*left[0].astype(float),20*right[0].astype(float)]


def expected_power(prior,choices,tau,arm):
    if arm=="scrambled":
        choices=np.column_stack([np.roll(c,(3,7,11,5)[i]) for i,c in enumerate(choices.T)])
    diff=(choices[None,:,:]-prior[:,None,:])**2
    distance=diff if arm=="marginal" else diff.sum(axis=2,keepdims=True)
    logits=-distance/(2*tau**2)
    logits-=logits.max(axis=1,keepdims=True)
    weights=np.exp(logits)
    weights/=weights.sum(axis=1,keepdims=True)
    return 10*np.log10(np.sum(weights*(10**(choices/10))[None,:,:],axis=1))


def aggregate(x):
    return 10*np.log10(10**(x/10) @ BAND_WEIGHTS)


def predict(data,model,tau):
    mean=data["mean"][:,None]
    raw=apply(model["proxy"],data["x"])+mean
    predicted={k:np.empty_like(raw) for k in PREDICTORS}
    limit=np.empty((len(raw),2))
    for q in np.unique(data["signature"],axis=0):
        sel=(data["signature"]==q).all(axis=1)
        key=tuple(map(int,q))
        arms=tables(key)
        mean_orphans=tables((*key[:2],0,0,0,0))
        powers=[10**(v/10)@BAND_WEIGHTS[4*i:4*i+4] for i,v in enumerate(arms)]
        lo=10*np.log10(sum(v.min() for v in powers))
        hi=10*np.log10(sum(v.max() for v in powers))
        limit[sel]=[lo,hi]
        for lab in ("received","marginal","scrambled","mean"):
            choices=mean_orphans if lab=="mean" else arms
            for group,table in enumerate(choices):
                cols=slice(4*group,4*group+4)
                predicted[lab][sel,cols]=expected_power(raw[sel,cols],table,tau,lab)
        level=aggregate(raw[sel])
        predicted["interval"][sel]=raw[sel]+(np.clip(level,lo,hi)-level)[:,None]
    measured=aggregate(predicted["received"])
    assert np.all((measured>=limit[:,0]-1e-5)&(measured<=limit[:,1]+1e-5))
    corrections={k:np.clip(apply(model["transfer"],np.c_[data["x"],v-mean]),-6,6) for k,v in predicted.items()}
    return predicted,corrections,raw,limit


def displace(gains,data):
    moved=gains.copy()
    # Preserve positions and approximate underlying level/word type. Small bins rotate globally within branch.
    blocks=np.c_[data["x"][:,-1], np.floor(data["mean"]/5)]
    for tag in np.unique(blocks,axis=0):
        pos=np.flatnonzero(np.all(blocks==tag,axis=1))
        moved[pos]=np.roll(gains[pos],len(pos)//2,axis=0)
    return moved


def schedules(data,gains,strength):
    out={k:strength*v for k,v in gains.items()}
    delta=aggregate(data["db"]+out["received"])-aggregate(data["db"])
    out["level"]=np.repeat(delta[:,None],8,axis=1)
    out["displaced"]=displace(out["received"],data)
    return out


def render(base,rows,gain):
    block=base[rows].astype(float)
    z=np.fft.rfft(block,axis=1)
    freq=gain@INTERPOLATION
    diff=np.fft.irfft(z*np.expm1(freq*np.log(10)/20), axis=1)
    candidate=block+EDGE*diff
    # Limit the change inside each word while keeping both edge samples and all other words identical.
    delta=candidate-block
    up=np.where(delta>0,(31456-block)/np.maximum(delta,1e-20),np.inf)
    down=np.where(delta<0,(-31456-block)/np.minimum(delta,-1e-20),np.inf)
    limit=np.clip(np.minimum(up.min(axis=1),down.min(axis=1)),0,1)
    out=np.rint(block+limit[:,None]*delta).astype("<i2")
    return out,int((limit<1).sum())


def err(pred,target):
    return float(np.sqrt(np.mean((pred-target)**2)))


def render_arms(base,data,schedule):
    """Match the broad-control low-band power to the rendered received arm."""
    rows=data["row"]
    arms={name:render(base,rows,gain) for name,gain in schedule.items() if name!="level"}
    target=aggregate(levels(arms["received"][0]))
    lo=np.full(len(rows),-6.0)
    hi=np.full(len(rows),6.0)
    for _ in range(11):
        mid=.5*(lo+hi)
        x,_=render(base,rows,np.repeat(mid[:,None],8,axis=1))
        low=aggregate(levels(x))<target
        lo=np.where(low,mid,lo)
        hi=np.where(low,hi,mid)
    arms["level"]=render(base,rows,np.repeat((.5*(lo+hi))[:,None],8,axis=1))
    difference=np.abs(aggregate(levels(arms["level"][0]))-target)
    return arms, dict(median_db=float(np.median(difference)), max_db=float(difference.max()),
                      p95_db=float(np.quantile(difference,.95)))
