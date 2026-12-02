"""Test one preselected low band per word and distinguish constituent lead/rank information."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly
import soundfile as sf

from build import HERE, OUT, SIZES, digest
sys.path.insert(0,str(HERE))
from score import AM_SHA, unit, PARENT

REG = '535f7a0d201ef6affd5690a6b6cbf7d18456a9d7aa40f0fabeaae431473ff892'
SET = (('74_2',2,6),('98_1',1,7))


def means(k):
    data=np.memmap(OUT/f'k{k}.i8',np.int8,'r',shape=(2,SIZES[k],16))
    result=np.zeros((2,16))
    for sign in (0,1):
        for j in range(0,SIZES[k],32768):
            result[sign]+=unit(data[sign,j:j+32768].astype(float)).sum(axis=0)
    return unit(result)


def cyclic(model,truth,strata):
    score=np.zeros(1)
    groups=[]
    for s in np.unique(strata):
        use=strata==s
        x,y=model[use],truth[use]
        x=x-x.mean(axis=0)
        y=y-y.mean(axis=0)
        groups.append(np.array([(np.roll(x,j,axis=0)*y).sum()/len(model) for j in range(len(x))]))
    total=int(np.prod([len(v) for v in groups],dtype=np.int64))
    if total<=1000000:
        for one in groups:
            score=(score[:,None]+one).ravel()
        exact=True
    else:
        rng=np.random.default_rng(26120219)
        score=np.sum([v[np.r_[0,rng.integers(0,len(v),65535)]] for v in groups],axis=0)
        exact=False
    return dict(centered_score=float(score[0]),tested=len(score),all_possible=total,exact=exact,
                tail=float(np.mean(score>=score[0]-1e-14)))


def window(z,origin,lead_by_k,y,a,b):
    priors=[];only=[];native=[];refs=[];late=[];layout=[];signs=[];half=[]
    groups={}
    for tag,g,k in SET:
        coord=z[tag+'_native']-origin
        use=(coord>=a*50)&(coord<b*50)
        t=coord[use]*256-round(5.26*12800)-326
        mu=unit(z[tag+'_mean'][use])
        lead=z[tag+'_lead'][use]
        ref,shifted=[unit(dct(y[t[:,None]+np.arange(256)+delay],type=4,norm='ortho',axis=1)[:,g*16:g*16+16]) for delay in (0,64000)]
        valid=(np.linalg.norm(ref,axis=1)>0)&(np.linalg.norm(shifted,axis=1)>0)
        mu,lead,ref,shifted=mu[valid],lead[valid],ref[valid],shifted[valid]
        simple=lead_by_k[k][lead]
        priors.append(mu);only.append(simple);native.append(coord[use][valid]);refs.append(ref);late.append(shifted)
        layout.append(np.full(len(mu),g));signs.append(lead)
        half.append(np.roll(mu,len(mu)//2,axis=0))
        groups[tag]=dict(words=len(mu),cosine=float((mu*ref).sum(axis=1).mean()) if len(mu) else None,
                         lead_only=float((simple*ref).sum(axis=1).mean()) if len(mu) else None)
    p,q,r,h,l,m,s=map(np.concatenate,(priors,only,refs,half,late,layout,signs))
    matched,base,rolled,shifted=[float((x*v).sum(axis=1).mean()) for x,v in ((p,r),(q,r),(h,r),(p,l))]
    combined=cyclic(p,r,m)
    extra=cyclic(p,r,2*m+s)
    threshold=10 if a==6 else 25
    return dict(words=len(p),per_layout=groups,signed_cosine=matched,lead_only_cosine=base,
                half=rolled,five_seconds_late=shifted,within_layout=combined,within_layout_and_sign=extra,
                timed_association=bool(len(p)>=threshold and matched>max(0,rolled,shifted)
                                       and combined['centered_score']>0 and combined['tail']<=.05),
                added_residue=bool(len(p)>=threshold and matched>base and extra['centered_score']>0 and extra['tail']<=.05))


def run():
    assert digest(HERE/'held-protocol.md')==REG
    seal=json.loads((HERE/'sealed.json').read_bytes())
    meta=seal['sources']['nov28-cf32']
    frozen=OUT/'nov28-cf32.npz'
    assert digest(frozen)==meta['archive_sha256']
    baseline={k:means(k) for _,_,k in SET}
    path=PARENT.parent/'simulcast-validation/comparison/6100.wav'
    assert digest(path)==AM_SHA
    y,sr=sf.read(path)
    assert sr==12000
    y=resample_poly(y,16,15)
    with np.load(frozen) as z:
        scores={f'{a}-{b}':window(z,meta['origin'],baseline,y,a,b) for a,b in ((76,95),(6,12),(57,76),(95,114))}
    result=dict(protocol_sha256=REG,scorer_sha256=digest(Path(__file__)),prior_archive_sha256=digest(frozen),
                am_sha256=AM_SHA,windows=scores)
    (HERE/'held-results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run()
