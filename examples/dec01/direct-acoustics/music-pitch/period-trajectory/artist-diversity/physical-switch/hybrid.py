"""Select whole-run period states with the two directly observed TCX pitch flags."""
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import runtime as r
sys.path.insert(0,str(r.PREV))
import artist_runtime as artist

CORRECTION='00671c9c0941e7b7854bd299329890552ee6aba4fb44fbe26015f40a746f3316'

def load(path=None):
    source=path if path is not None else HERE/'period-correction.npz'
    with np.load(r.checked(source,CORRECTION),allow_pickle=False) as z:
        correction={k:z[k] for k in z}
    return (artist.refine.baseline.load_model(),artist.model(),*artist.bass_models(),correction)

def sequences(words,prior_model,correction,chunk=512):
    n=len(words)
    if not n:
        return {k:np.empty(0,dtype='?' if k=='support' else 'u1') for k in ('deployed','diverse','hybrid','support')}
    baseline,_,flags=r.physical.infer(words,prior_model)
    np.testing.assert_array_equal(flags,((words[:,0]&0xfc)==0xfc)&((words[:,6]&0x18)==0x18))
    states=np.arange(len(r.physical.GRID))
    with TemporaryDirectory() as temp:
        back=np.memmap(Path(temp)/'states',dtype='u1',mode='w+',shape=(n,len(states)))
        for lo in range(0,n,chunk):
            hi=min(n,lo+chunk)
            left,right=max(0,lo-5),min(n,hi+5)
            x,_,allowed=r.physical.design(words[left:right])
            use=slice(lo-left,hi-left)
            x=x[use]
            dist=r.physical.probabilities(x,prior_model)
            prior=np.log(np.maximum(dist,1e-5))+np.where(allowed[use],0.,np.log(.04))
            scores=r.prediction(x,prior,correction)
            for i,score in enumerate(scores,lo):
                if i==0:
                    last=score.copy()
                else:
                    transition=last[:,None]-r.physical.PENALTY
                    indices=np.argmax(transition,axis=0)
                    back[i]=indices
                    last=score+transition[indices,states]
        expanded=np.empty(n,'u1')
        expanded[-1]=np.argmax(last)
        for t in range(n-1,0,-1):
            expanded[t-1]=back[t,expanded[t]]
        del back
    return dict(deployed=baseline,diverse=expanded,hybrid=np.where(flags,baseline,expanded),support=flags)

def render_run(words,coords,assets):
    base,artist_model,period,bass,correction=assets
    with threadpool_limits(limits=1):
        state=sequences(words,period,correction)['hybrid']
        with TemporaryFile() as temp:
            coarse=np.memmap(temp,dtype='<i2',mode='w+',shape=(len(words),640))
            pos=0
            for block in artist.refine.iter_run(words,coords,(base,artist_model)):
                coarse[pos:pos+len(block)]=block
                pos+=len(block)
            if pos!=len(words):
                raise ValueError('Broadband clock differs')
            yield from artist.enhance(words,coarse,r.physical.HZ[state],bass)
            del coarse

def audition(words,coords,assets):
    return np.concatenate(list(render_run(words,coords,assets)))
