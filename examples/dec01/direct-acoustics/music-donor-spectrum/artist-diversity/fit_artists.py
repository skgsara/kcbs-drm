"""Fit the published seven-source model with additional disjoint FMA artists."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prepare_artists import HERE, WORK, digest, write
sys.path.insert(0,str(HERE.parent))
import model
import common as c


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    original=c.read(c.WORK/'donors/manifest.json')['sources']
    rows=c.read(WORK/'stock/stock.json')['sources']
    arrays={}
    for name in c.ALL:
        r=original[name]
        arrays[name]=model.training_rows(c.checked(c.WORK/'donors'/r['file'],r['sha256']))
    for r in rows:
        if r['role']!='training':
            continue
        name=f"fma-{r['track_id']:06d}"
        src=c.checked(WORK/'stock'/f"{r['track_id']:06d}.npz",r['track_sha256'])
        arrays[name]=model.training_rows(src)
    with threadpool_limits(limits=1):
        old=model.fit(arrays,c.ALL)
        with np.load(c.WORK/'models/3-candidate.npz') as prior:
            for k,arr in old.items():
                np.testing.assert_array_equal(arr,prior[k])
        new=model.fit(arrays,list(arrays))
    dest=out/'augmented.npz'
    np.savez_compressed(dest,**new,basis=c.old.U)
    write(out/'fit.json',dict(protocol_sha256=digest(HERE/'protocol.md'),algorithm_sha256=digest(Path(model.__file__)),
                              source_digest=digest(WORK/'stock/stock.json'),fit_sha256=digest(Path(__file__)),
                              weights_sha256=digest(dest),seven_source_fit_exact=True,active_rows={k:len(v[2]) for k,v in arrays.items()}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_dir',type=Path)
    run(p.parse_args().fresh_dir)
