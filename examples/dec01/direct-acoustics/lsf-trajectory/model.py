"""Predict acoustic endpoint trajectories with stock constraints and donor-trained differences."""
import numpy as np
from scipy.linalg import solve,solve_banded
from scipy.signal import lfilter,resample_poly

from prepare import stabilize


def fit(donors,targets,x):
    a=np.concatenate(donors)
    y=np.concatenate(targets)
    mean=a.mean(axis=0)
    scale=np.maximum(a.std(axis=0),.05)
    a=np.clip((a-mean)/scale,-8,8)
    test=np.clip((x-mean)/scale,-8,8)
    centered=a.mean(axis=0)
    a-=centered
    gram=a.T@a
    gram.flat[::len(gram)+1]+=500.
    center_y=y.mean(axis=0)
    coeff=solve(gram,a.T@(y-center_y),assume_a='pos')
    return (test-centered)@coeff+center_y


def pairs(s):
    return np.flatnonzero((s['layout'][1:]>=0) & (s['layout'][:-1]>=0) & (np.diff(s['coords'])==1))+1


def pair_features(source):
    i=pairs(source)
    x=source['features']
    return np.column_stack([x[i],x[i-1],x[i]-x[i-1]])


def smooth(anchor,delta,coords,rows):
    """Solve the least-squares position and velocity problem independently on each run."""
    out=anchor.copy()
    for run in np.split(rows,np.flatnonzero(np.diff(coords[rows])!=1)+1):
        n=len(run)
        if n<2:
            continue
        rhs=anchor[run].copy()
        rhs[1:]+=4*delta[run[1:]]
        rhs[:-1]-=4*delta[run[1:]]
        diagonals=np.zeros((3,n))
        diagonals[0,1:]=diagonals[2,:-1]=-4.
        diagonals[1]=9.
        diagonals[1,[0,-1]]=5.
        out[run]=solve_banded((1,1),diagonals,rhs)
    return out


def infer(sources,i):
    target=sources[i]
    donors=[x for j,x in enumerate(sources) if i!=j]
    at=np.flatnonzero(target['layout']>=0)
    baseline={}
    for key,add in [('independent',False),('anchor',True)]:
        def x(s):
            values=s['features'] if not add else np.column_stack([s['features'],s['anchor']])
            return values[s['layout']>=0]
        y=[s['truth'][s['layout']>=0] for s in donors]
        raw=np.full((len(target['mode']),16),np.nan)
        raw[at]=fit([x(s) for s in donors],y,x(target))
        baseline[key]=raw
    pred=np.zeros_like(baseline['anchor'])
    index=pairs(target)
    delta=fit([pair_features(d) for d in donors],[d['truth'][pairs(d)]-d['truth'][pairs(d)-1] for d in donors],
              pair_features(target))
    pred[index]=delta
    moved=pred.copy()
    mode=target['mode']
    strata=mode[index-1].astype(int)*256+mode[index]
    changed=0
    for k in np.unique(strata):
        positions=index[strata==k]
        if len(positions)>1:
            cycle=np.random.default_rng([443,20261203,i,int(k)//256,int(k)%256]).permutation(positions)
            moved[cycle]=pred[np.roll(cycle,1)]
            changed+=len(cycle)
    for key,velocity in [('zero_change',np.zeros_like(pred)),('ordered',pred),('shuffled',moved)]:
        baseline[key]=smooth(baseline['anchor'],velocity,target['coords'],at)
    known=target['reason']!=0
    for key,values in baseline.items():
        values[at]=stabilize(values[at])
        values[known]=np.clip(values[known],target['bounds'][known,0],target['bounds'][known,2])
        if np.any(np.diff(values[at],axis=-1)<70-1.e-6):
            raise ValueError('unstable LSF order after physical clipping')
    return baseline,dict(eligible_pairs=len(index),deranged_pairs=changed)


def lsp_to_lpc(cosine):
    """Convert 16 alternating cosine frequencies to a monic stable prediction polynomial."""
    def factors(c):
        p=np.ones(c.shape[:-1]+(1,))
        for j in range(c.shape[-1]):
            q=np.zeros(c.shape[:-1]+(p.shape[-1]+2,))
            q[...,:-2]+=p
            q[...,1:-1]-=2*c[...,j,None]*p
            q[...,2:]+=p
            p=q
        return p
    a,b=factors(cosine[...,::2]),factors(cosine[...,1::2])
    lpc=(a+b)*.5
    lpc[...,1:]+=(a[...,:-1]-b[...,:-1])*.5
    return lpc


def poles(lpc):
    """First two upper-half-plane pole frequencies satisfying bandwidth and range limits."""
    order=lpc.shape[1]-1
    matrix=np.zeros((len(lpc),order,order))
    matrix[:,0,:]=-lpc[:,1:]/lpc[:,:1]
    matrix[:,np.arange(1,order),np.arange(order-1)]=1
    roots=np.linalg.eigvals(matrix)
    hz=12800*np.angle(roots)/(2*np.pi)
    bandwidth=-12800*np.log(np.maximum(np.abs(roots),1.e-20))/np.pi
    ok=(hz>=150) & (hz<=3500) & (bandwidth>=10) & (bandwidth<=600)
    first_two=np.sort(np.where(ok,hz,np.inf),axis=1)[:,:2]
    return np.where(np.isfinite(first_two),first_two,np.nan)


def endpoint_formants(lsf):
    return poles(lsp_to_lpc(np.cos(np.pi*lsf/6400.)))


def pcm_formants(pcm,centers):
    """Thirty-millisecond autocorrelation LPC at the ends of eligible 20 ms words."""
    core=lfilter([1.,-.97],[1.],resample_poly(pcm.astype(float),2,5))
    offset=(centers+1)*256-192
    keep=(offset>=0) & (offset+384<=len(core))
    window=(core[offset[keep,None]+np.arange(384)]*np.hanning(384))
    correlation=np.stack([np.sum(window[:,k:]*window[:,:384-k],axis=1) for k in range(17)],axis=1)
    toeplitz=correlation[:,np.abs(np.arange(16)[:,None]-np.arange(16))]
    # Regularize a silent or numerically singular window.
    toeplitz[:,np.arange(16),np.arange(16)]+=np.maximum(correlation[:,:1],1)*1.e-8
    lpc=np.column_stack([np.ones(len(window)),np.linalg.solve(toeplitz,-correlation[:,1:,None])[:,:,0]])
    return centers[keep],poles(lpc)


def subframe_filters(s,lsf):
    rows=np.flatnonzero(s['layout']>=0)
    previous=np.maximum(rows-1,0)
    contiguous=(rows>0) & (s['layout'][previous]>=0) & (s['coords'][rows]-s['coords'][previous]==1)
    old=np.where(contiguous[:,None],lsf[previous],lsf[rows])
    current=lsf[rows]
    weight=s['weights'][rows]
    # EVS's ordinary midpoint path first enforces ordering in the transmitted component order.
    midpoint=(1-weight)*old+weight*current
    midpoint[:,0]=np.maximum(midpoint[:,0],80.)
    for j in range(1,16):
        midpoint[:,j]=np.maximum(midpoint[:,j],midpoint[:,j-1]+80.)
    midpoint[:,-1]=np.minimum(midpoint[:,-1],6320.)
    for j in range(14,-1,-1):
        midpoint[:,j]=np.minimum(midpoint[:,j],midpoint[:,j+1]-80.)
    a,b,c=[np.cos(np.pi*z/6400.) for z in (old,midpoint,current)]
    output=np.zeros((len(s['layout']),4,17))
    output[...,0]=1
    output[rows]=lsp_to_lpc(np.stack([.5*(a+b),b,.5*(b+c),c],axis=1))
    return output
