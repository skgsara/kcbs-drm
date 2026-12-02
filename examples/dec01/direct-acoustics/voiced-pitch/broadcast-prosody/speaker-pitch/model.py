"""Learn an interval-preserving absolute shift for already supported VOICED words."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
sys.path.insert(0,str(PARENT))
from forecast import AC,FIELD,ROOT,WORK as OLD,checked,read,save,sha
from voiced import voiced_pitch_bounds,generic_pitch_pairs,estimate_trajectory

WORK=OLD/'speaker-pitch'
REGISTER='9468b2ac9e3b2dd8df91dd70d9de34d065e15bca00f759d0d5444a1df7782292'
DONORS='288e742a8673a174ce1e2db246faeff359104555c1f8b4d05c7f3aa6f96b75b2'


def schedules(words,mask,coord):
    if not np.all(np.diff(coord)>0):
        raise ValueError('Native coordinates must be strictly ascending')
    lo,hi,_=voiced_pitch_bounds(words,mask)
    vi=np.flatnonzero(np.isfinite(lo).all(1))
    base=estimate_trajectory(coord[vi],lo[vi],hi[vi])
    lags=generic_pitch_pairs(words,mask)[:,:,-1]
    gi=np.flatnonzero(np.isfinite(lags).all(1)&(lags[:,0]==lags[:,1]))
    assert not np.intersect1d(vi,gi).size
    lower=(lo[vi]-base).max(1);upper=(hi[vi]-base).min(1)
    reliable=(upper-lower<=4)
    adjacent=np.diff(coord[vi])==1
    consistent=adjacent & (np.abs(np.log2(base[1:,0]/base[:-1,-1]))<1.5/12)
    if len(vi)>=3:reliable[1:-1]|=(consistent[:-1]&consistent[1:])
    visible=mask.any(1)
    boundaries=np.r_[False,(np.diff(coord)!=1)|~visible[1:]|~visible[:-1]]
    segment=np.cumsum(boundaries)
    return dict(vi=vi,gi=gi,base=base,lo=lo[vi],hi=hi[vi],lower=lower,upper=upper,
                generic=lags[gi,0],reliable=reliable,coord=coord,segment=segment)


def predictors(s):
    coord,vi=s['coord'],s['vi']
    base=s['base'];current=base[:,-1]
    rows=[]
    # Midpoints and exact GENERIC periods all describe the same 12.8 kHz core clock.
    # Keep each source family separate so that the model can learn its accuracy.
    groups=[(s['gi'],s['generic']),(vi[s['reliable']],current[s['reliable']]),(vi,current)]
    for k,index in enumerate(vi):
        t=coord[index];c=current[k]
        row=[1/c,c/128,(c/128)**2,s['lower'][k]/8,s['upper'][k]/8,
             (c-s['lo'][k,-1])/16,(base[k,0]-c)/8,
             *list(np.diff(base[k])/8),float(s['reliable'][k])]
        for ix,values in groups:
            times=coord[ix]
            left,right=np.searchsorted(times,[t-200,t+201])
            offsets=times[left:right]-t
            include=(offsets!=0)&(s['segment'][ix[left:right]]==s['segment'][index])
            offsets,z=offsets[include],values[left:right][include]
            for side in (-1,1):
                loc=np.flatnonzero(side*offsets>0)
                if len(loc):
                    p=loc[-1] if side<0 else loc[0]
                    age=abs(offsets[p]);delta=float(np.clip(z[p]-c,-24,24))
                    row.extend([np.exp(-age/5),delta*np.exp(-age/5)/8,delta*np.exp(-age/30)/8])
                else:row.extend([0.,0.,0.])
            for radius in (5,20,75,200):
                local=z[np.abs(offsets)<=radius]
                if len(local):
                    d=np.clip(np.median(local)-c,-24,24)
                    row.extend([min(1.,len(local)/4),d/8,np.clip(d,s['lower'][k],s['upper'][k])/8])
                else:row.extend([0.,0.,0.])
        rows.append(row)
    return np.array(rows,dtype=float).reshape(len(vi),65)


def corrected(s,delta):
    delta=np.clip(delta,s['lower'],s['upper'])
    zm=s['base']+delta[:,None]
    if np.any(zm<s['lo']-1e-9) or np.any(zm>s['hi']+1e-9):
        raise ValueError('Changed the observed pitch bounds')
    np.testing.assert_allclose(np.diff(zm,axis=1),np.diff(s['base'],axis=1),rtol=0,atol=1e-11)
    hz=np.full(len(s['coord']),np.nan)
    hz[s['vi']]=12800/zm[:,-1]
    hz[s['gi']]=12800/s['generic']
    return hz,delta


def fit(training,penalty):
    x=np.concatenate([z['x'] for z in training]); y=np.concatenate([z['y'] for z in training])
    # Equal total influence per training speaker irrespective of VOICED coverage.
    weight=np.concatenate([np.full(len(z['x']),1/(len(z['x'])*len(training))) for z in training])
    mu=weight@x;sd=np.sqrt(weight@(x-mu)**2);sd[sd<1e-7]=1.
    x=(x-mu)/sd
    m=weight@y
    coeff=np.linalg.solve((x.T*weight)@x+np.eye(x.shape[1])*penalty,x.T@(weight*(y-m)))
    return dict(mean=mu,scale=sd,coeff=coeff,intercept=m)


def predict(x,m):
    return ((x-m['mean'])/m['scale'])@m['coeff']+m['intercept']
