"""Mode-conditional donor lookup tables for within-frame acoustic categories."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from fields import CARDINALITIES, NAMES

SINGLES = tuple((i,) for i in range(len(NAMES)))
JOINT = tuple(combinations(range(len(NAMES)), 2)) + (tuple(range(len(NAMES))),)


def label(axes):
    return '+'.join(NAMES[i] for i in axes)


def codes(modes, keys, axes):
    """One exact code per observed tuple, keeping different first octets disjoint."""
    out = modes.astype(np.int64).copy()
    for i in axes:
        column = keys[:,i]
        if np.any((column<0)|(column>=CARDINALITIES[i])):
            raise ValueError('unavailable or out-of-range directly observed category')
        out *= CARDINALITIES[i]
        out += column
    return out


@dataclass
class Lookup:
    axes: tuple
    allowed: np.ndarray
    values: np.ndarray

    def locate(self, modes, keys):
        raw = codes(modes, keys, self.axes)
        j = np.searchsorted(self.allowed, raw)
        if not len(self.allowed):
            return np.zeros_like(j)
        ok = self.allowed[np.minimum(j,len(self.allowed)-1)]==raw
        return np.where(ok,j+1,0)


def fit(modes, keys, speakers, targets, groups, pseudocount, passes):
    error = targets.astype(np.float64,copy=True)
    lookups, encoded, inverse_counts, support = [], [], [], {}
    speakers_present=np.unique(speakers)
    for axes in groups:
        all_codes, inverse, count = np.unique(codes(modes,keys,axes),return_inverse=True,return_counts=True)
        distinct=np.zeros(len(all_codes),np.int16)
        for speaker in speakers_present:
            distinct[np.unique(inverse[speakers==speaker])] += 1
        live=distinct>=2
        rowid=np.zeros(len(all_codes), dtype=np.int32)
        rowid[live]=np.arange(1,1+int(live.sum()))
        idx=rowid[inverse]
        allowed=all_codes[live]
        values=np.zeros((len(allowed)+1,targets.shape[1]),dtype=np.float64)
        lookups.append(Lookup(axes,allowed,values))
        encoded.append(idx)
        inverse_counts.append(np.r_[0,1/(count[live]+pseudocount)])
        support[label(axes)]=dict(observed_cells=len(all_codes),multi_speaker_cells=int(live.sum()),
                                 eligible_rows=len(keys),covered_donor_rows=int(np.count_nonzero(idx)))
    for _ in range(passes):
        for lut,idx,inv_n in zip(lookups,encoded,inverse_counts,strict=True):
            error += lut.values[idx]
            for d in range(targets.shape[1]):
                lut.values[:,d] = np.bincount(idx,weights=error[:,d],minlength=len(lut.values))*inv_n
            error -= lut.values[idx]
    return lookups, targets-error, support


def predict(luts, modes, keys):
    out=np.zeros((len(keys),luts[0].values.shape[1]),dtype=np.float64)
    covered={}
    for lut in luts:
        ids=lut.locate(modes,keys)
        out+=lut.values[ids]
        covered[label(lut.axes)]=int(np.count_nonzero(ids))
    return out,covered


def attenuation(prediction, goal):
    squared=float(np.sum(prediction*prediction))
    cross=float(np.sum(prediction*goal))
    value=0. if squared==0 else float(np.clip(cross/squared,0,1))
    return value,dict(scaled_factor=value, prediction_squared_norm=squared, target_dot_product=cross)


def learned(modes, keys, speakers, target):
    group=speakers//3
    if not np.array_equal(np.unique(group),np.arange(4)):
        raise ValueError('expected four held-out donor groups of three speakers')
    add_oof=np.zeros_like(target)
    joint_oof=np.zeros_like(target)
    saved=[]
    for i in range(4):
        tr,ev=group!=i,group==i
        lut,within,_=fit(modes[tr],keys[tr],speakers[tr],target[tr],SINGLES,64,3)
        add_oof[ev]=predict(lut,modes[ev],keys[ev])[0]
        saved.append(within)
    a,audit_add=attenuation(add_oof,target)
    for i,within in enumerate(saved):
        tr,ev=group!=i,group==i
        lut,_,_=fit(modes[tr],keys[tr],speakers[tr],target[tr]-a*within,JOINT,128,2)
        joint_oof[ev]=predict(lut,modes[ev],keys[ev])[0]
    b,audit_joint=attenuation(joint_oof,target - a*add_oof)
    one,within,single_support=fit(modes,keys,speakers,target,SINGLES,64,3)
    joint,_,multi_support=fit(modes,keys,speakers,target-a*within,JOINT,128,2)
    audit=dict(additive=audit_add,joint=audit_joint,full_donor_support={**single_support,**multi_support},
               donor_oof_centered_mse={'none':float(np.mean(target**2)),
                    'additive':float(np.mean((target-a*add_oof)**2)),
                    'joint':float(np.mean((target-a*add_oof-b*joint_oof)**2))})
    return one,joint,a,b,audit
