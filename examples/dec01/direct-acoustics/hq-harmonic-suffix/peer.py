"""Count overlapping directly received mode coordinates on the member and Edogawa captures."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

from census import BASE,sha


def run(census,dest):
    original=json.loads(census.read_bytes())['sources']
    observed=[]
    for name in ('nov28-3205-long','edogawa-6140-peer'):
        r=original[name]
        p=BASE/r['receiver']/'diversity/transport/direct-slots.npz'
        assert sha(p)==r['passes']['combined']['projection_sha256']
        with np.load(p,allow_pickle=False) as z:
            row,slot=np.nonzero(z['direct_octet_mask'][:,:,0])
            coords=20*z['ticks'][row]+slot
            mode=z['direct_octets'][row,slot,0]
            observed.append((coords,mode))
    (a,m),(b,n)=observed
    shared,ai,bi=np.intersect1d(a,b,return_indices=True)
    d=dict(census_sha256=sha(census),shared_mode_words=len(shared),mode_disagreements=int(np.sum(m[ai]!=n[bi])),
           member_f9_total=int((m==0xf9).sum()),edogawa_f9_total=int((n==0xf9).sum()),
           member_f9_shared=int((m[ai]==0xf9).sum()),edogawa_f9_shared=int((n[bi]==0xf9).sum()))
    with dest.open('x') as f:json.dump(d,f,indent=2);f.write('\n')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__);p.add_argument('census',type=Path);p.add_argument('new_result',type=Path)
    a=p.parse_args();run(a.census,a.new_result)
