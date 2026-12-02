"""Local conservation of analysis-band power and direct onset features on the 5 ms grid."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from envelope import CHUNK, GAIN_BASIS, MASK, NFFT, PAD, SIZE, STEP, WINDOW, framed

GROUP = 16


def designs(x):
    """Construct restricted and full models, plus positive directly observed onset weight."""
    if x.ndim!=2 or x.shape[1]!=70 or len(x)%4:
        raise ValueError('expected complete four-subframe feature tuples')
    fields=x[:,-6:].reshape(-1,4,6)
    count,pitch,factor,known,energy,_ = fields.transpose(2,0,1)
    valid=count>=4
    density=np.log((1.+energy)/(1.+known))
    rise=np.zeros((*count.shape,5))
    for j in range(1,4):
        previous=np.max(np.where(valid[:,:j],np.arange(j),-1),axis=1)
        row=np.flatnonzero((previous>=0)&valid[:,j])
        k=previous[row]
        rise[row,j,0]=np.log(factor[row,j]/factor[row,k])
        rise[row,j,1]=pitch[row,j]-pitch[row,k]
        rise[row,j,2]=1
        seen=(known[:,j]>0)&(known[:,j-1]>0)
        rise[seen,j,3]=density[seen,j]-density[seen,j-1]
        rise[seen,j,4]=1
    rise=rise.reshape(-1,5)
    onset=1.+np.clip(np.maximum(0,rise[:,0])+.5*np.maximum(0,rise[:,3]),0.,1.)
    small=np.column_stack((x[:,:36],x[:,60:64]))
    return small,np.column_stack((x,rise)),onset


def normalized(proposal,power,eligible):
    """One group of at most sixteen hops. Return positive band scales; unity on all other hops."""
    gain=np.ones_like(proposal)
    if not eligible.any():
        return gain,0.
    base=power[eligible]
    candidate=np.exp(proposal[eligible])
    old=base.sum(axis=0)
    new=(base*candidate**2).sum(axis=0)
    supported=old>0
    norm=np.sqrt(np.divide(old,new,out=np.ones_like(old),where=supported))
    gain[eligible]=np.where(supported,candidate*norm,1.)
    delivered=(base*gain[eligible]**2).sum(axis=0)
    diff=np.divide(abs(delivered-old),old,out=np.zeros_like(old),where=supported)
    return gain,float(diff.max())


def render(pcm,proposal,take,*,old=False):
    """Return PCM, rounded clipping locations, and maximum relative group-band power error."""
    frames=framed(pcm)
    if proposal.shape!=(len(frames),6) or take.shape!=(len(frames),) or not np.isfinite(proposal).all():
        raise ValueError('incomplete subframe proposals')
    if proposal[~take].any() or CHUNK%GROUP:
        raise ValueError('unsupported proposal or group boundary')
    added=np.zeros(len(pcm)+2*PAD)
    norm=np.zeros_like(added)
    max_error=0.
    for i in range(0,len(frames),CHUNK):
        span=slice(i,min(len(frames),i+CHUNK))
        spec=np.fft.rfft(frames[span]*WINDOW,n=NFFT)
        p=proposal[span]
        if old:
            multiplier=np.expm1(p @ GAIN_BASIS)
        else:
            power=abs(spec)**2 @ MASK
            gain=np.ones_like(p)
            for j in range(0,len(p),GROUP):
                g=slice(j,j+GROUP)
                gain[g],error=normalized(p[g],power[g],take[span][g])
                max_error=max(max_error,error)
            # Bands exclude DC and Nyquist, so their equal real-FFT power multiplicity cancels.
            multiplier=(gain-1.) @ MASK.T
        delta=np.fft.irfft(spec*multiplier,n=NFFT)[:,:SIZE]*WINDOW
        for j,d in enumerate(delta,i):
            area=slice(j*STEP,j*STEP+SIZE)
            added[area]+=d
            norm[area]+=WINDOW**2
    area=slice(PAD,PAD+len(pcm))
    rounded=np.rint(pcm+added[area]/norm[area])
    return np.clip(rounded,-32767,32767).astype('<i2'),np.flatnonzero(abs(rounded)>32767),max_error
