#!/usr/bin/env python3
"""Q2 population P2 (PLAN.md 6.1) and the tau_D calibration roles (6.3). Light; development data only.

    work/venv311/bin/python examples/dec04/hq-beam/q2-evidence/population.py

P2: DEV role 1 (pseudo-hidden), accepted groups, with at least 2 searched (0xF8/0xF9) HQ frames and at least 4 ACELP
frames (the npz `acelp` flags of the 15 role-1 slots), taken from work/hq-beam/data-dev.pkl exactly as data.py
counted it. For each role: capture, counter, npz group index (gid, the index lsf_solve.load_groups and the v4-k64 runs
use), searched HQ frames, anchored frames (n_a, main anchors), ACELP frames, and whether the role is in the saved v4-k64
runs work/v4-k64/dev32 (= devtd32). Those runs hold every accepted group whose ACELP share over all 60 slots is
>= 0.5 (lsf_solve.load_groups, --min-acelp 0.5); PLAN 6.1 calls that stratum ">= 8 ACELP frames".

Calibration roles for tau_D: every Q1 DEV role (>= 1 searched HQ frame) that is not in P2.

Writes work/hq-beam/q2-evidence/population.json.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'work/hq-beam'
OUT = WORK/'q2-evidence'
CAPS = ('dev1246', 'dev0448')
SEED = 20261204


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = pickle.load(open(WORK/'data-dev.pkl', 'rb'))
    roles = data['roles']
    out = dict(p2=[], calib=[], checks={})
    for cap in CAPS:
        z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
        c2i = {int(c): i for i, c in enumerate(z['counters'])}
        saved = set(np.load(ROOT/'work/v4-k64/dev32'/f'joint-{cap}-r1.npz')['gid'].tolist())
        saved_td = set(np.load(ROOT/'work/v4-k64/devtd32'/f'joint-{cap}-r1.npz')['gid'].tolist())
        assert saved == saved_td
        for ro in roles:
            if ro['unit'] != cap:
                continue
            g = c2i[int(ro['group'])]
            m = z['modes'][g][1::4]
            n_acelp_modes = int(((m >= 0x50) & (m < 0xa0)).sum())      # lsf_solve.acelp() on the role-1 mode octets
            rec = dict(id=f"dev:{cap}:{int(ro['group'])}:r1", cap=cap, counter=int(ro['group']), gid=int(g),
                       n_frames=len(ro['frames']), n_anchored=int(sum(bool(f['anchors']) for f in ro['frames'])),
                       n_acelp=int(ro['n_acelp']), n_acelp_modes=n_acelp_modes,
                       group_acelp_share=float(z['acelp'][g].mean()), in_saved=bool(g in saved))
            if rec['n_frames'] >= 2 and rec['n_acelp'] >= 4:
                rec['stratum'] = 'saved' if rec['in_saved'] else 'new'
                rec['acelp_stratum'] = 'ge8' if rec['n_acelp'] >= 8 else '4-7'
                out['p2'].append(rec)
            else:
                out['calib'].append(rec)
    p2 = out['p2']
    rng = np.random.default_rng([SEED, 62])
    saved_ids = [r['id'] for r in p2 if r['in_saved']]
    out['regression_roles'] = sorted(rng.choice(saved_ids, size=5, replace=False).tolist())
    out['checks'] = dict(
        p2_total=len(p2), p2_per_cap={c: sum(r['cap'] == c for r in p2) for c in CAPS},
        p2_saved=sum(r['in_saved'] for r in p2), p2_new=sum(not r['in_saved'] for r in p2),
        p2_acelp_ge8=sum(r['n_acelp'] >= 8 for r in p2), p2_acelp_4_7=sum(r['n_acelp'] < 8 for r in p2),
        saved_with_acelp_4_7=[r['id'] for r in p2 if r['in_saved'] and r['n_acelp'] < 8],
        new_with_acelp_ge8=[r['id'] for r in p2 if (not r['in_saved']) and r['n_acelp'] >= 8],
        acelp_flag_vs_mode_mismatch=sum(r['n_acelp'] != r['n_acelp_modes'] for r in p2 + out['calib']),
        p2_min_anchored=min(r['n_anchored'] for r in p2),
        p2_with_1_anchored=[r['id'] for r in p2 if r['n_anchored'] < 2],
        p2_frames_hist={str(k): sum(r['n_frames'] == k for r in p2) for k in range(2, 16)},
        calib_total=len(out['calib']), calib_per_cap={c: sum(r['cap'] == c for r in out['calib']) for c in CAPS},
        calib_n_a0=sum(r['n_anchored'] == 0 for r in out['calib']),
        q1_roles=len(roles),
        # coverage (the number of roles Q2 could affect): DEV role-1 roles of accepted groups with >= 4 ACELP frames
    )
    cov = {}
    for cap in CAPS:
        z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
        acc = np.flatnonzero(z['accepted'])
        na = z['acelp'][acc][:, 1::4].sum(1)
        cov[cap] = dict(accepted_groups=int(len(acc)), roles_ge4_acelp=int((na >= 4).sum()),
                        p2=sum(r['cap'] == cap for r in p2),
                        saved_run_roles=int(len(np.load(ROOT/'work/v4-k64/dev32'/f'joint-{cap}-r1.npz')['gid'])))
    out['coverage'] = cov
    (OUT/'population.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out['checks'], indent=1))
    print(json.dumps(cov, indent=1))
    print('regression roles', out['regression_roles'])


if __name__ == '__main__':
    sys.exit(main())
