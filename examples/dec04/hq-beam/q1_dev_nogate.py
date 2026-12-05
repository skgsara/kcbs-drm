#!/usr/bin/env python3
"""Q1 on DEV without the G264 gate: the envelope beam alone, as a false-accept measurement (2026-12-05).

    work/venv311/bin/python examples/dec04/hq-beam/q1_dev_nogate.py [--out OUT.json]

BUILD.md left the Q1 arm unrun (the gate needs work/h3, not restored here). This driver runs the part that does
not: the j0..j3 envelope beam on hidden role-1 HQ frames of the DEV captures (truth = the text-revealed role-1
key bytes ks[11..14]), the model fit out-of-fold on the other capture, and the n2 truth-deleted null. It reports
top-1-exact, truth-survival, and a margin-gated committer (commit when the top key's score beats the best
alternative by >= theta), with the commit rate at zero wrong commits. The G264 TCQ-termination gate is the
design's real acceptance filter and is NOT applied here, so these are the envelope-beam-alone figures; the gate
can only reduce false accepts. Development data only (work/devsets); nothing registered; v3 frozen.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'scripts'))
import data as D          # noqa: E402
import fit as FIT         # noqa: E402
import eb                 # noqa: E402

SEED = 20261204
CAPS = ('dev0448', 'dev1246')
B = (1024, 1024, 64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(HERE / 'q1-dev-nogate.json'))
    a = ap.parse_args()
    dev, dev_cal = D.build_dev()
    D.add_n3(dev, 1)
    rows = []
    for fold in CAPS:
        cal = [c for c in CAPS if c != fold][0]
        model = FIT.fit([r for r in dev if r['fold'] == cal], [c for c in dev_cal if c['fold'] == cal], cal, dev=True)
        for ro in (r for r in dev if r['fold'] == fold):
            cw = np.array([fr['cw'] for fr in ro['frames']], np.uint8)
            anchors = [dict(anchors=fr['anchors']) for fr in ro['frames']]
            truth = ro['truth'].astype(np.int32)
            rm = eb.beam(cw, anchors, model, B1=B[0], B2=B[1], Bf=B[2], seed=SEED, truth=truth, n2=False)
            rn = eb.beam(cw, anchors, model, B1=B[0], B2=B[1], Bf=B[2], seed=SEED, truth=truth, n2=True)
            rows.append(dict(fold=fold, nF=len(cw),
                             n_anchored=int(sum(bool(x['anchors']) for x in anchors)),
                             truth_rank=int(rm['info'][0]), kept_final=int(rm['info'][5]),
                             top_exact=bool(int(rm['info'][5]) and int(rm['info'][0]) == 1),
                             main_best=float(rm['S'][0]) if len(rm['S']) else None,
                             n2_best=float(rn['S'][0]) if len(rn['S']) else float('-inf')))
    report = dict(rows=rows, by_min_frames={})
    for lo in (1, 4, 9):
        s = [r for r in rows if r['n_anchored'] > 0 and r['nF'] >= lo and r['main_best'] is not None]
        correct = np.array([r['top_exact'] for r in s])
        margin = np.array([r['main_best'] - r['n2_best'] for r in s])
        zero = None
        for th in np.unique(margin):
            com = margin >= th
            if int((com & ~correct).sum()) == 0:
                zero = dict(theta=float(th), commits=int(com.sum()), of=len(s))
                break
        report['by_min_frames'][lo] = dict(roles=len(s), top1_exact=float(correct.mean()),
                                            truth_survived=float(np.mean([r['kept_final'] for r in s])),
                                            commit_0wrong=zero)
        print(f'>= {lo} HQ frames: {len(s)} roles, top-1 exact {correct.mean():.1%}, '
              f'truth-survived {np.mean([r["kept_final"] for r in s]):.1%}'
              + (f', margin-gate 0-wrong commits {zero["commits"]}/{zero["of"]} ({zero["commits"]/zero["of"]:.1%})'
                 if zero else ''))
    Path(a.out).write_text(json.dumps(report, indent=1))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
