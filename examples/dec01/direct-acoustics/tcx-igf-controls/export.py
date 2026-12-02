"""Export sparse joint Context-HM and IGF all-zero domains from an ordinary native direct projection."""
import argparse
from pathlib import Path

import numpy as np

from fields import DIRECT, domain, exact, previous_core


def extract(projection, start=0, end=None):
    if start < 0 or (end is not None and end <= start):
        raise ValueError('Expected a nonempty half-open native-word range')
    with np.load(projection,allow_pickle=False) as z:
        ticks, words, mask = (z[k] for k in ('ticks','direct_octets','direct_octet_mask'))
    if (ticks.ndim != 1 or ticks.dtype.kind not in 'iu' or np.any(ticks < 0)
            or np.any(ticks > 3*0xffffffff+2) or np.any(ticks[1:] <= ticks[:-1])
            or words.shape != (len(ticks),20,33) or words.dtype != np.uint8
            or mask.dtype != bool or mask.shape != words.shape or mask[:,:,~DIRECT].any()):
        raise ValueError('Invalid native KCBS direct-slot projection')
    coords = (20*ticks.astype(np.int64)[:,None]+np.arange(20)).ravel()
    words,mask = words.reshape(-1,33),mask.reshape(-1,33)
    entries = (coords >= start) & mask[:,0] & (words[:,0] >= 0xfc)
    if end is not None:
        entries &= coords < end
    indices = np.flatnonzero(entries)
    prev = np.full(len(indices),-1,np.int8)
    either = np.zeros(len(indices),np.uint8)
    conditioned = np.zeros_like(either)
    for k,i in enumerate(indices):
        prior = None
        if i and coords[i]==coords[i-1]+1 and mask[i-1,0]:
            prior = previous_core(int(words[i-1,0]))
        if prior is not None:
            prev[k] = prior
        either[k] = domain(words[i],mask[i])
        conditioned[k] = domain(words[i],mask[i],prior)
    out = dict(native_word=coords[indices],unconditional_joint_domain=either,preceding_class=prev,
               conditioned_joint_domain=conditioned)
    for prefix,values in [('unconditional',either),('conditioned',conditioned)]:
        for flag in ('context','zero'):
            out[prefix+'_'+flag] = np.array([exact(v,flag) for v in values],np.int8)
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projection',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--start-native',type=int,default=0)
    parser.add_argument('--end-native',type=int)
    args=parser.parse_args()
    data=extract(args.projection,args.start_native,args.end_native)
    with args.output.open('xb') as out:
        np.savez_compressed(out,**data)
