#!/usr/bin/env python3
"""Block bootstrap of score_ref.py results over separate stretches (windows overlap at hop < window, so
windows are not independent; a stretch is a run of windows whose starts are one hop apart).

    python bootstrap.py SCORE.json [--reps 10000] [--pairs a-b,c-d]
"""
import argparse
import json

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('score')
    ap.add_argument('--reps', type=int, default=10000)
    ap.add_argument('--pairs', default='')
    a = ap.parse_args()
    d = json.load(open(a.score))
    rows = d['rows']
    s0 = [r['slot0'] for r in rows]
    hop = min(np.diff(sorted(s0))) if len(rows) > 1 else 1
    blocks, cur = [], [0]
    for i in range(1, len(rows)):
        if rows[i]['slot0'] - rows[i-1]['slot0'] == hop:
            cur.append(i)
        else:
            blocks.append(cur)
            cur = [i]
    blocks.append(cur)
    names = [k for k in rows[0] if k not in ('slot0', 'acelp', 'L')]
    rng = np.random.default_rng(20261205)
    out = dict(score=a.score, windows=len(rows), stretches=len(blocks), hop_slots=int(hop), reps=a.reps, ci95={})
    stats = {n: (lambda n: lambda idx: np.mean([rows[i][n] for i in idx]))(n) for n in names}
    for p in [x for x in a.pairs.split(',') if x]:
        x, y = p.split('-')
        stats[p] = (lambda x, y: lambda idx: np.mean([rows[i][x] - rows[i][y] for i in idx]))(x, y)
    draws = [sum((blocks[j] for j in rng.integers(0, len(blocks), len(blocks))), []) for _ in range(a.reps)]
    for n, f in stats.items():
        full = f(range(len(rows)))
        bs = np.array([f(idx) for idx in draws])
        out['ci95'][n] = dict(mean=round(float(full), 4), lo=round(float(np.percentile(bs, 2.5)), 4),
                              hi=round(float(np.percentile(bs, 97.5)), 4))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
