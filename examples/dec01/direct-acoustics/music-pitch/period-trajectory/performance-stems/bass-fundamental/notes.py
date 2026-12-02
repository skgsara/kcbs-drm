"""Likelihood of each studio bass fundamental given observed polyphonic EVS controls."""
import numpy as np
from scipy.ndimage import uniform_filter1d

import study as s
from evs_direct_tcx_pitch import _lag

MIDI = np.arange(28,66)
RATIOS = np.array([.5,2/3,1,1.5,2,3,4])
HZ = 440*2**((MIDI-69)/12)
PROBES = MIDI[:,None] + 12*np.log2(RATIOS)


def viterbi(emission,transition):
    n,k = emission.shape
    back = np.zeros((n,k),np.uint8)
    best = emission[0].copy()
    columns = np.arange(k)
    for t in range(1,n):
        step = best[:,None]+transition
        pos = step.argmax(axis=0)
        back[t] = pos
        best = emission[t]+step[pos,columns]
    path = np.empty(n,np.uint8)
    path[-1] = np.argmax(best)
    for i in range(n-2,-1,-1):
        path[i] = back[i+1,path[i+1]]
    return path


def design(words,model):
    n,k = len(words),len(MIDI)
    emission = np.concatenate([v for _,v,_ in s.period.scores(words,model)])
    log = np.log(emission)
    previous = viterbi(log,-s.period.PENALTY)
    ordered = s.period.GRID[previous]
    # Each layout independently licenses a finite lag-index prefix. A disabled
    # layout carries no frequency evidence irrespective of its raw prefix.
    mode = words[:,0]
    tcx = (mode&0xfc)==0xfc
    octet = words[:,6]
    mats = []
    for flag,bits,nb in ((0x10,15,32),(0x08,7,64)):
        start = (octet&bits).astype(int)*nb
        low = 69+12*np.log2((12800/np.array([_lag(v+nb-1) for v in start]))/440)
        high = 69+12*np.log2((12800/np.array([_lag(v) for v in start]))/440)
        allowed = tcx&((octet&flag)!=0)
        difference = np.maximum(0,np.maximum(low[:,None,None]-PROBES,PROBES-high[:,None,None]))
        mats.append(np.where(allowed[:,None,None],np.minimum(difference,24),25))
    idx = np.clip(np.rint((PROBES-s.period.GRID[0])*4).astype(int),0,len(s.period.GRID)-1)
    measured = (PROBES>=s.period.GRID[0])&(PROBES<=s.period.GRID[-1])
    mats.append(np.where(measured[None,:,:],log[:,idx],np.log(1e-12)))
    mats.append(np.minimum(np.abs(ordered[:,None,None]-PROBES),24))
    local = np.concatenate(mats,axis=2).astype("f4")
    context = uniform_filter1d(local,11,axis=0,mode="nearest")
    flag = np.where(tcx,(octet>>3)&3,0)
    scalar = np.stack(np.broadcast_arrays(mode[:,None],flag[:,None],MIDI[None,:]),axis=2).astype("f4")
    return np.concatenate([local,context,scalar],axis=2),previous


def tree_scores(data,model):
    shape = data.shape[:2]
    x = data.reshape(-1,data.shape[-1])
    scores = np.full(len(x),float(model["base"]))
    for lo,hi in zip(model["starts"][:-1],model["starts"][1:],strict=True):
        tree = model["nodes"][lo:hi]
        ix = np.zeros(len(x),dtype="i4")
        while True:
            selected = tree[ix]
            live = np.flatnonzero(selected["is_leaf"]==0)
            if not len(live):
                break
            v = selected[live]
            left = x[live,v["feature_idx"]] <= v["num_threshold"]
            ix[live] = np.where(left,v["left"],v["right"])
        scores += tree[ix]["value"]
    return scores.reshape(shape)


def predict(words,old,new):
    x,previous = design(words,old)
    scores = tree_scores(x,new)
    prior = np.broadcast_to(new["log_prior"],scores.shape)
    return dict(new=HZ[viterbi(scores,new["transition"])],original=s.period.HZ[previous],
                prior=HZ[viterbi(prior,new["transition"])],
                both_layouts=((words[:,0]&0xfc)==0xfc)&((words[:,6]&0x18)==0x18))


def tone(hz):
    # Same oscillator, level, centre coordinates and phase convention as the
    # original renderer, extended to the wider registered bass note range.
    pieces = []
    phase = 0.
    centres = 320+640*np.arange(len(hz))
    for start in range(0,len(hz),s.period.BATCH):
        stop = min(len(hz),start+s.period.BATCH)
        sample = np.arange(start*640,stop*640)
        f = np.interp(sample,centres,hz)
        phases = np.cumsum(np.r_[phase,2*np.pi*f/32000])[1:]
        phase = phases[-1]
        pieces.append(np.rint(6340*(np.sin(phases)+.2*np.sin(2*phases))).astype("<i2"))
    return np.concatenate(pieces)
