"""Exhaust the visible bits influencing the Boolean syntax and test sparse packet boundaries."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from export import extract
from fields import DIRECT, domain, exact
from observe import HERE, digest


def exhaustive():
    counts = {name:Counter() for name in ('unconditional','previous_acelp','previous_tcx')}
    representatives = {}
    word=np.zeros(33,np.uint8)
    word[0]=0xfd
    # Controls can touch word bits 51..55, 63..73. Bit 63 is outside the direct mask.
    for b6 in range(32):
        word[6]=b6
        for b8 in range(256):
            word[8]=b8
            for b9_top in range(4):
                word[9]=b9_top<<6
                acelp=domain(word,DIRECT,0)
                tcx=domain(word,DIRECT,1)
                either=domain(word,DIRECT)
                assert either==acelp|tcx
                assert (exact(either,'context')==0) == ((b6 & 0x1c)==0)
                assert (exact(either,'zero')==0) == ((b6 & 0x1e)==0)
                assert exact(either,'context')!=1 and exact(either,'zero')!=1
                for key,value in zip(counts,(either,acelp,tcx)):
                    counts[key][value]+=1
                representatives.setdefault(either,[int(x) for x in word[[6,8,9]]])
    return dict(visible_patterns=sum(counts['unconditional'].values()),domain_histograms=counts,
                unconditional_witness_octets_6_8_9=representatives,context_off_equivalent_bits_51_to_53_zero=True,
                envelope_sent_equivalent_bits_51_to_54_zero=True,unconditionally_positive_flag_impossible=True)


def sparse():
    ticks=np.array([1,3,4],np.int64)
    words=np.zeros((3,20,33),np.uint8)
    mask=np.zeros_like(words,dtype=bool)
    words[0,19,0]=0xff
    words[1,0,0]=0xfe
    words[1,1,0]=0xfd
    words[1,2,0]=0x50
    words[1,3,0]=0xfe
    words[1,5,0]=0xff
    for row,slot in ((0,19),(1,0),(1,1),(1,2),(1,3),(1,5)):
        mask[row,slot,0]=True
    mask[1,0,6]=True
    mask[1,5,6]=True
    words[1,5,6]=0x1f
    with TemporaryDirectory() as d:
        p=Path(d)/'test.npz'
        np.savez(p,ticks=ticks,direct_octets=words,direct_octet_mask=mask)
        results=extract(p)
        np.testing.assert_array_equal(results['native_word'],[39,60,61,63,65])
        np.testing.assert_array_equal(results['preceding_class'],[-1,-1,1,0,-1])
        assert results['unconditional_joint_domain'][1]==1 and results['unconditional_joint_domain'][0]==15
        with_mask=extract(p,61,64)
        np.testing.assert_array_equal(with_mask['preceding_class'],[1,0])
        words[~mask]^=255
        np.savez(p,ticks=ticks,direct_octets=words,direct_octet_mask=mask)
        for k,v in results.items():
            np.testing.assert_array_equal(v,extract(p)[k])
    return dict(sparse_modes=5,one_observed_octet_suffices_for_eligibility=True,
                previous_across_gap_unassigned=True,filler_invariant=True,clipped_selection_retains_predecessor=True)


if __name__=='__main__':
    receipt=dict(check_sha256=digest(Path(__file__)),fields_sha256=digest(HERE/'fields.py'),
                 lookup=exhaustive(),sparse=sparse())
    print(json.dumps(receipt,indent=2))
