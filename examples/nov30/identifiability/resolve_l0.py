"""Resolve the float16 bracket of the L0 joint metric by re-decoding the joint groups' hidden-byte items in float32.

    python resolve_l0.py STREAMS FULL_DIR OUT.json [--jobs 2] [--roles hidden|all]

Why. oracle.py ranked float32 scores in memory but stored per-frame components as float16. analyze.py therefore
reports every joint figure as a bracket. For a score made of discrete look-up values (diag), stored float16 totals
are often exactly tied, and the upper end of the bracket counts such ties as possibly strict, so it is vacuous.

What. L0 items use no randomness (make_window and score_item draw from the rng only for L2 and the null), so each
L0 item of a joint group (a group scored in all four roles) is re-decoded exactly as in the run: same streams, same
model.pkl, decoder fed from the start of the stream up to the target group. Each recomputed item is checked against
the stored run: float16(per-frame components) must equal items.npz bit for bit, and ESR must match. Strict rank 1
(truth above every other candidate; ties never count) is then tested on the float32 totals, as oracle.py computed
them, for the four components and the combined logit. params is stored exactly and needs no re-decode.

Output: per item the float32 strict flags; per group and score the number of hidden bytes at strict rank 1 and the
all-27 indicator; the raw and census-weighted all-27 rate per score; and the reproduction check.
"""
import argparse
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import (HIDDEN, SCORES, BytePrior, CandidateDecoder, DiagPrior, RATE, combined, eval_paths,  # noqa: E402
                    mode_family, score_item, totals)
from analyze import weighted_block  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('streams')
    ap.add_argument('full')
    ap.add_argument('out')
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--roles', choices=['hidden', 'all'], default='hidden')
    a = ap.parse_args()
    full = Path(a.full)
    with open(full / 'model.pkl', 'rb') as f:
        m = pickle.load(f)
    bp, dp = BytePrior(), DiagPrior()
    bp.c, dp.c = m['bp'], m['dp']
    weights = m['weights']
    assert weights == json.loads((full / 'summary.json').read_text())['weights']

    z = np.load(full / 'items.npz')
    meta = [json.loads(x) for x in z['meta']]
    pf = {k: z[f'pf_{k}'] for k in SCORES}
    esr = z['esr']
    by_group = defaultdict(dict)
    for i, mm in enumerate(meta):
        if mm['cond'] == 'L0' and not mm['null']:
            by_group[(mm['source'], mm['group'])][(mm['role'], mm['j'])] = i
    joint_groups = sorted(g for g, d in by_group.items() if all(h in d for h in HIDDEN))
    want = set(HIDDEN) if a.roles == 'hidden' else {(r, j) for r in range(4) for j in range(11)}
    todo = defaultdict(list)                                  # source -> [(group, role, j, stored index)]
    for g in joint_groups:
        for (r, j), i in sorted(by_group[g].items()):
            if (r, j) in want:
                todo[g[0]].append((g[1], r, j, i))

    rows, repro_bad = [], []
    for p in eval_paths(a.streams):
        if p.stem not in todo:
            continue
        frames = np.load(p)['frames']
        dec, fed = CandidateDecoder(rate=RATE, jobs=a.jobs), 0
        try:
            for g, r, j, i in sorted(todo[p.stem]):
                start = g * 60
                if start > fed:
                    dec.feed(frames[fed:start])
                    fed = start
                it = score_item(dec, frames, start, r, j, 'L0', bp, dp, None)
                it['family'] = meta[i]['family']
                ok = all(np.array_equal(it['per_frame'][k].astype(np.float16), pf[k][i], equal_nan=True) for k in SCORES) \
                    and np.array_equal(it['esr'], esr[i])
                if not ok:
                    repro_bad.append(dict(source=p.stem, group=g, role=r, j=j))
                t = totals(it)                                # float32 sums, as oracle.py ranked them
                t['combined'] = combined(it, weights)
                rows.append(dict(source=p.stem, group=g, role=r, j=j, reproduced=bool(ok),
                                 families=[mode_family(int(x)) for x in meta[i]['modes']],
                                 strict={k: bool((s[1:] < s[0]).all()) for k, s in t.items()},
                                 ties_at_top={k: int((s[1:] == s[0]).sum()) if not (s[1:] > s[0]).any() else None
                                              for k, s in t.items()}))
        finally:
            dec.close()
        print(f'{p.stem}: {len(todo[p.stem])} items re-decoded, reproduction failures so far {len(repro_bad)}', flush=True)

    scores = SCORES + ('combined',)
    groups = defaultdict(dict)
    for r in rows:
        groups[(r['source'], r['group'])][(r['role'], r['j'])] = r
    per_group, g27 = [], {k: [] for k in scores}
    for (src, g), d in sorted(groups.items()):
        if not all(h in d for h in HIDDEN):
            continue
        fams = [f for h in HIDDEN for f in d[h]['families']]
        entry = dict(source=src, group=g)
        for k in scores:
            n = sum(d[h]['strict'][k] for h in HIDDEN)
            entry[k] = n
            g27[k].append(dict(source=src, families=fams, v=float(n == len(HIDDEN))))
        per_group.append(entry)
    out = dict(groups=len(per_group), items=len(rows), reproduction_failures=repro_bad,
               all27_float32={k: weighted_block(v, lambda x: x['v']) for k, v in g27.items()},
               hidden_bytes_at_strict_rank1={k: dict(median=float(np.median([e[k] for e in per_group])),
                                                     max=int(max(e[k] for e in per_group))) for k in scores},
               per_group=per_group, items_detail=rows)
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k not in ('per_group', 'items_detail')}, indent=1))


if __name__ == '__main__':
    main()
