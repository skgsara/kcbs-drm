"""Verifier: share of each masked byte's bits per bitstream region, split by source (syn-dev music vs DEV
broadcast role 0), using the study's region_map (scripts/layout_termination.py) and probe read-only.
Writes verify/byte_regions_by_source.json.  No oracle beyond the genuine frames themselves."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'scripts'))
sys.dont_write_bytecode = True
import numpy as np
from common import *  # noqa
HERE = Path(__file__).resolve().parent   # verify/ (re-set: common's star import overwrites HERE)
from layout_termination import region_map, REGIONS

out = {}
fr_m = []
for pool, name in sources('music'):
    fr, _ = load_source(pool, name); fr_m.append(fr[is_tcx20(fr)])
G, _ = dev_groups()
fb = {}
for cap, rows in G.items():
    f, _ = role0_frames(rows); fb[cap] = f[is_tcx20(f)]
with TcxPool(2) as tp:
    for nm, F in [('syn_dev_music', np.concatenate(fr_m))] + [('broadcast:' + k, v) for k, v in fb.items()]:
        R = tp.light(F, compact=1)
        ok = canonical(R, F)['ok']
        F, R = F[ok], R[ok]
        reg = region_map(R)
        d = dict(frames=int(len(F)), n_lsbs_median=float(np.median(R['n_lsbs'])),
                 n_lsbs_p95=float(np.percentile(R['n_lsbs'], 95)),
                 frames_lsb_reaching_j10=int(((R['lsb_next'].astype(int) + 1) <= 255).sum()),
                 frames_lsb_reaching_j9=int(((R['lsb_next'].astype(int) + 1) <= 231).sum()))
        for j in (8, 9, 10):
            bits = reg[:, 8 + 24*j: 16 + 24*j]
            d['j%d' % j] = {REGIONS[k]: round(float((bits == k).mean()), 4) for k in range(len(REGIONS)) if (bits == k).any()}
        out[nm] = d
        print(nm, d, flush=True)
(HERE/'byte_regions_by_source.json').write_text(json.dumps(out, indent=1))
