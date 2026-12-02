"""Estimate the acoustic branch of a received GENERIC lag pair from subframe continuity."""
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT/"scripts"))
from evs_direct_subframe_pitch import _index_bounds, _relative
from evs_generic_pitch import generic_pitch_pairs
from evs_pitch_trajectory import estimate_trajectory
from evs_voiced_pitch_bounds import voiced_pitch_bounds


def sf1_bounds(words, known):
    """Direct sf0/sf1 bounds, including the stock reset path for invalid first indices."""
    a,b = _index_bounds(words,known,54,10)
    lo,hi = 20+a/4,20+b/4
    wholly_reset,may_reset = lo>231.5,hi>231.5
    lo = np.where(wholly_reset,64,np.where(may_reset,np.minimum(lo,64),lo))
    hi = np.where(wholly_reset,64,np.minimum(hi,231.5))
    i,j = _index_bounds(words,known,99,6)
    return _relative(lo,i,8,18),_relative(hi,j,8,18)


def cost(period, other):
    return np.minimum(12.,np.abs(12*np.log2(period/other)))**2


@dataclass
class Evidence:
    pairs: np.ndarray
    modes: np.ndarray
    coordinates: np.ndarray
    local: np.ndarray
    first: np.ndarray
    last: np.ndarray
    first_subframe: np.ndarray
    last_subframe: np.ndarray
    generic: np.ndarray
    ambiguous: np.ndarray


def prepare(words, mask, coordinates=None):
    if words.ndim!=2 or words.shape[1]!=33 or mask.shape!=words.shape:
        raise ValueError("expected a single sequence of 33-octet words and receipt masks")
    n=len(words)
    coords = np.arange(n) if coordinates is None else np.asarray(coordinates)
    if coords.shape!=(n,) or coords.dtype.kind not in "iu" or np.any(coords[1:]<=coords[:-1]):
        raise ValueError("native coordinates must be strictly increasing integers")
    pairs=generic_pitch_pairs(words,mask)
    first=pairs[:,:,0].astype(np.float64)
    last=np.where(np.isfinite(pairs[:,:,1]),pairs[:,:,1],first)
    first_sub=np.full(n,2)
    last_sub=np.where(np.isfinite(pairs[:,:,1]).any(axis=1),3,2)
    low,high=sf1_bounds(words,mask)
    allowed_lo=np.column_stack((np.maximum(low,18),np.maximum(low,50)))
    allowed_hi=np.column_stack((np.minimum(high,49.75),np.minimum(high,231.75)))
    feasible=np.isfinite(first)
    if np.any(feasible & (allowed_lo>allowed_hi)):
        raise ValueError("inconsistent admissible sf1 interval and late branch")
    local=cost(first,np.clip(first,allowed_lo,allowed_hi))
    local[~feasible]=np.inf
    generic=feasible.any(axis=1)
    ambiguous=np.isfinite(pairs).all(axis=(1,2)) & (pairs[:,0]!=pairs[:,1]).any(axis=1)

    lo,hi,_=voiced_pitch_bounds(words,mask)
    voiced=np.flatnonzero(np.isfinite(lo).all(axis=1))
    if len(voiced):
        anchor=estimate_trajectory(coords[voiced],lo[voiced],hi[voiced])
        first[voiced,1],last[voiced,1]=anchor[:,0],anchor[:,3]
        local[voiced,1]=0.
        first_sub[voiced],last_sub[voiced]=0,3
    return Evidence(pairs,words[:,0].copy(),coords,local,first,last,first_sub,last_sub,generic,ambiguous)


def best_choices(data, shuffle_seed=None):
    n=len(data.coordinates)
    order=np.arange(n)
    if shuffle_seed is not None:
        rng=np.random.default_rng(shuffle_seed)
        for mode in np.unique(data.modes[data.ambiguous]):
            rows=np.flatnonzero(data.ambiguous & (data.modes==mode))
            order[rows]=rng.permutation(rows)
    # Each permuted word keeps its own local constraints and both physical trajectories.
    present=np.flatnonzero(np.isfinite(data.local[order]).any(axis=1))
    choice=np.full(n,-1,np.int8)
    if not len(present):
        return choice
    coordinates=data.coordinates[present]
    source=order[present]
    local=data.local[source]
    elapsed=4-data.last_subframe[source[:-1]]+data.first_subframe[source[1:]]
    edge=cost(data.last[source[:-1],:,None],data.first[source[1:],None,:])/elapsed[:,None,None]
    edge[~np.isfinite(edge)]=np.inf
    limits=np.r_[0,1+np.flatnonzero(np.diff(coordinates)!=1),len(source)]
    back=np.zeros((len(source),2),np.int8)
    for start,stop in zip(limits[:-1],limits[1:],strict=True):
        total=local[start]
        for i in range(start+1,stop):
            cumulative=total[:,None]+edge[i-1]
            # Branch 1 (restrained) wins a tie.
            back[i]=(cumulative[0]>=cumulative[1]).astype(np.int8)
            total=local[i]+np.minimum(cumulative[0],cumulative[1])
        branch=int(total[0]>=total[1])
        for i in range(stop-1,start-1,-1):
            choice[source[i]]=branch
            branch=back[i,branch]
    choice[~data.generic]=-1
    return choice


def estimate(words, mask, coordinates=None, shuffle_seed=None):
    evidence=prepare(words,mask,coordinates)
    return evidence.pairs,best_choices(evidence,shuffle_seed),evidence.ambiguous
