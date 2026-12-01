"""Diagnostic: per-frame strict-gate pass counts over all 65,536 (j8, j9) values, under the true j5..j7 prefix and
under random prefixes, on a few evaluation-source roles.  Explains why wrong prefixes leave empty pools.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/scripts/gate_diag.py [--roles 3] [--frames 4]
Writes results/gate_diag.json.  Truth only labels which prefix is the true one.
"""
import argparse, json
import numpy as np
from pipelib import TcxPool, SPLIT, RESULTS, CaseRun, build_cases, in_base, canonical, jdump


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--roles', type=int, default=3)
    ap.add_argument('--frames', type=int, default=4)
    ap.add_argument('--random-prefixes', type=int, default=3)
    a = ap.parse_args()
    rng = np.random.default_rng(909)
    out = []
    with TcxPool(2) as tp:
        cases, _ = build_cases(tp, SPLIT['eval'])
        pool = [c for c in cases if in_base(c) and c['n_tcx'] == 15]
        for i in rng.choice(len(pool), a.roles, replace=False):
            c = pool[i]
            cr = CaseRun(tp, c, 777)
            t = cr.truth
            prefixes = [('true', t[:3])] + [('random', tuple(int(x) for x in rng.integers(0, 256, 3)))
                                             for _ in range(a.random_prefixes)]
            for kind, p in prefixes:
                base = cr.frames(cr.gate_cyc[:a.frames], {5 + q: v for q, v in enumerate(p)})
                rows = []
                alive = np.ones(65536, bool)
                for k in range(len(base)):
                    al = np.arange(65536)
                    fr = np.broadcast_to(base[k], (65536, 33)).copy()
                    fr[:, 25] ^= (al >> 8).astype(np.uint8)
                    fr[:, 28] ^= (al & 255).astype(np.uint8)
                    g = canonical(tp.light(fr, compact=1), fr)
                    rows.append({x: int(g[x].sum()) for x in ('ok', 'term', 'lastnz', 'noovf', 'hm')})
                    alive &= g['ok']
                out.append(dict(src=c['src'], g=c['g'], prefix_kind=kind, per_frame=rows,
                                survivors_all_frames=int(alive.sum()),
                                truth_survives=bool(alive[(t[3] << 8) | t[4]]) if kind == 'true' else None))
                print(c['src'], c['g'], kind, [r['ok'] for r in rows], [r['noovf'] for r in rows], flush=True)
    summ = dict(true_prefix_pass_per_frame=[r['ok'] for o in out if o['prefix_kind'] == 'true' for r in o['per_frame']],
                random_prefix_pass_per_frame=[r['ok'] for o in out if o['prefix_kind'] == 'random' for r in o['per_frame']],
                random_prefix_noovf_per_frame=[r['noovf'] for o in out if o['prefix_kind'] == 'random' for r in o['per_frame']],
                candidates_per_frame=65536,
                random_prefix_survivors_all_frames=[o['survivors_all_frames'] for o in out if o['prefix_kind'] == 'random'],
                true_prefix_survivors_all_frames=[o['survivors_all_frames'] for o in out if o['prefix_kind'] == 'true'],
                truth_survives=[o['truth_survives'] for o in out if o['prefix_kind'] == 'true'])
    jdump(dict(summary=summ, items=out, note='frames = first gate frames of each role (frames without ctx-HM first)'),
          RESULTS/'gate_diag.json')
    print(json.dumps(summ))


if __name__ == '__main__':
    main()
