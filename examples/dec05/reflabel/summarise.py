#!/usr/bin/env python3
"""Summarise reflabel.py outputs: validation accuracy by acceptance rule, hidden-role label counts,
and the union over receivers (labels for one counter must agree across receivers).

    python summarise.py OUT.json LABELS.npz [LABELS.npz ...]

Acceptance rule (fixed before reading any hidden-role output): nframes >= 4, margin >= 10, both
split-half picks equal the full pick, and smax - null_max >= 20. Strict: also every per-bit flip
margin >= 20 and nframes >= 6. Post hoc, after one wrong standard-tier validation label: gated
(standard and gfit under the null's 1st percentile, see gated()) and checked (standard, and the
group's own validation roles exact, see checked()).
"""
import json
from pathlib import Path
import sys

import numpy as np


def accept(z):
    return ((z['nframes'] >= 4) & (z['margin'] >= 10) & (z['ev0'] == z['k0']) & (z['ev1'] == z['k1'])
            & (z['od0'] == z['k0']) & (z['od1'] == z['k1']) & (z['smax'] - z['null_max'] >= 20))


def strict(z):
    return accept(z) & (z['flips'].min(1) >= 20) & (z['nframes'] >= 6)


GFIT_NULL_P01 = 115.6   # Hz: 1st percentile of gfit in the +3-group shifted-reference null (jl1edu 22:00:59)


def gated(z):
    """Post hoc, after the one wrong standard-tier validation label: standard tier, and the group's own
    exact role-0 words fit the reference (gfit, median Hz) better than the 1st percentile of the
    shifted-reference null. The threshold comes from the null, not from validation outcomes, and gfit
    uses only keys known live, so validation can still test it (consult memo mythos-next-direction F1)."""
    return accept(z) & (z['gfit'] < GFIT_NULL_P01)


def checked(z):
    """Post hoc (added after the one wrong standard-tier validation label, edo 22:07:57 counter 44406886):
    standard tier, and every pseudo-hidden validation role of the same group recovered exactly. It uses
    only keys known live from the text, so it can be applied wherever labels are made. Validation accuracy
    cannot test it (it conditions on validation); the shifted-reference null and the withheld codec
    evidence can."""
    bad = {int(c) for c, v, k0, k1, t0, t1 in zip(z['counter'], z['val'], z['k0'], z['k1'], z['t0'], z['t1'])
           if v and (k0, k1) != (t0, t1)}
    have = {int(c) for c, v in zip(z['counter'], z['val']) if v}
    ok = np.array([int(c) in have and int(c) not in bad for c in z['counter']])
    return accept(z) & ok


def main():
    out, paths = sys.argv[1], sys.argv[2:]
    rows = []
    for p in paths:
        z = dict(np.load(p))
        n = len(z['counter'])
        acc = accept(z)
        st = strict(z)
        ck = checked(z)
        gt = gated(z)
        for i in range(n):
            rows.append(dict(file=Path(p).name, counter=int(z['counter'][i]), role=int(z['role'][i]), val=bool(z['val'][i]),
                             k=(int(z['k0'][i]), int(z['k1'][i])), t=(int(z['t0'][i]), int(z['t1'][i])),
                             nframes=int(z['nframes'][i]), margin=float(z['margin'][i]), acc=bool(acc[i]),
                             strict=bool(st[i]), checked=bool(ck[i]), gated=bool(gt[i]), gfit=float(z['gfit'][i]), inv=float(z['inv_rate'][i]),
                             base_inv=float(z['base_inv'][i]), ber=float(z['ber_rate'][i]), shift=float(z['shift'][i])))
    res = {}
    v = [r for r in rows if r['val']]
    res['validation'] = dict(records=len(v), exact=sum(r['k'] == r['t'] for r in v),
                             accepted=sum(r['acc'] for r in v),
                             accepted_exact=sum(r['acc'] and r['k'] == r['t'] for r in v),
                             accepted_wrong=sum(r['acc'] and r['k'] != r['t'] for r in v),
                             strict=sum(r['strict'] for r in v), strict_wrong=sum(r['strict'] and r['k'] != r['t'] for r in v),
                             gated=sum(r['gated'] for r in v), gated_wrong=sum(r['gated'] and r['k'] != r['t'] for r in v),
                             inv_rate_exact_mean=float(np.mean([r['inv'] for r in v if r['k'] == r['t']])) if v else None,
                             by_role={str(rr): dict(n=sum(r['role'] == rr for r in v),
                                                    exact=sum(r['role'] == rr and r['k'] == r['t'] for r in v))
                                      for rr in (0, 1)},
                             min_margin_exact=min((r['margin'] for r in v if r['k'] == r['t']), default=None),
                             wrong=[dict(file=r['file'], counter=r['counter'], role=r['role'], nframes=r['nframes'],
                                         margin=round(r['margin'], 1), acc=r['acc']) for r in v if r['k'] != r['t']])
    # hidden roles: last record per (file, counter, role) is the final pass
    last = {}
    for r in rows:
        if not r['val']:
            last[(r['file'], r['counter'], r['role'])] = r
    def union(tier):
        lab, conflicts = {}, 0
        for (f, c, rr), r in last.items():
            if not r[tier]:
                continue
            if (c, rr) in lab and lab[(c, rr)] != r['k']:
                conflicts += 1
            lab[(c, rr)] = r['k']
        return lab, conflicts
    lab, conflicts = union('acc')
    labc, conflicts_c = union('checked')
    labg, _ = union('gated')
    res['hidden'] = dict(records=len(last), accepted=sum(r['acc'] for r in last.values()),
                         by_role={str(rr): dict(n=sum(1 for k in last if k[2] == rr),
                                                accepted=sum(1 for k, r in last.items() if k[2] == rr and r['acc']))
                                  for rr in (2, 3)},
                         strict=sum(r['strict'] for r in last.values()),
                         inv_rate_accepted_mean=float(np.mean([r['inv'] for r in last.values() if r['acc']])) if last else None,
                         base_inv_accepted_mean=float(np.mean([r['base_inv'] for r in last.values() if r['acc']])) if last else None,
                         ber_rate_accepted_mean=float(np.mean([r['ber'] for r in last.values() if r['acc']])) if last else None,
                         shift=sorted({r['shift'] for r in rows}),
                         unique_labels=len(lab), receiver_conflicts=conflicts,
                         unique_groups_both_roles=len({c for (c, rr) in lab if (c, 5 - rr) in lab}),
                         checked=sum(r['checked'] for r in last.values()),
                         inv_rate_checked_mean=float(np.mean([r['inv'] for r in last.values() if r['checked']]))
                         if any(r['checked'] for r in last.values()) else None,
                         unique_labels_checked=len(labc), receiver_conflicts_checked=conflicts_c,
                         gated=sum(r['gated'] for r in last.values()), unique_labels_gated=len(labg))
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
