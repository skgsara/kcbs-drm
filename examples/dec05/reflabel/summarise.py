#!/usr/bin/env python3
"""Summarise reflabel.py outputs: validation accuracy by acceptance rule, hidden-role label counts,
and the union over receivers (labels for one counter must agree across receivers).

    python summarise.py OUT.json LABELS.npz [LABELS.npz ...]

Acceptance rule (fixed before reading any hidden-role output): nframes >= 4, margin >= 10, both
split-half picks equal the full pick, and smax - null_max >= 20.
"""
import json
from pathlib import Path
import sys

import numpy as np


def accept(z):
    return ((z['nframes'] >= 4) & (z['margin'] >= 10) & (z['ev0'] == z['k0']) & (z['ev1'] == z['k1'])
            & (z['od0'] == z['k0']) & (z['od1'] == z['k1']) & (z['smax'] - z['null_max'] >= 20))


def main():
    out, paths = sys.argv[1], sys.argv[2:]
    rows = []
    for p in paths:
        z = dict(np.load(p))
        n = len(z['counter'])
        acc = accept(z)
        for i in range(n):
            rows.append(dict(file=Path(p).name, counter=int(z['counter'][i]), role=int(z['role'][i]), val=bool(z['val'][i]),
                             k=(int(z['k0'][i]), int(z['k1'][i])), t=(int(z['t0'][i]), int(z['t1'][i])),
                             nframes=int(z['nframes'][i]), margin=float(z['margin'][i]), acc=bool(acc[i]),
                             gfit=float(z['gfit'][i])))
    res = {}
    v = [r for r in rows if r['val']]
    res['validation'] = dict(records=len(v), exact=sum(r['k'] == r['t'] for r in v),
                             accepted=sum(r['acc'] for r in v),
                             accepted_exact=sum(r['acc'] and r['k'] == r['t'] for r in v),
                             accepted_wrong=sum(r['acc'] and r['k'] != r['t'] for r in v),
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
    lab = {}
    conflicts = 0
    for (f, c, rr), r in last.items():
        if not r['acc']:
            continue
        if (c, rr) in lab and lab[(c, rr)] != r['k']:
            conflicts += 1
        lab[(c, rr)] = r['k']
    res['hidden'] = dict(records=len(last), accepted=sum(r['acc'] for r in last.values()),
                         by_role={str(rr): dict(n=sum(1 for k in last if k[2] == rr),
                                                accepted=sum(1 for k, r in last.items() if k[2] == rr and r['acc']))
                                  for rr in (2, 3)},
                         unique_labels=len(lab), receiver_conflicts=conflicts,
                         unique_groups_both_roles=len({c for (c, rr) in lab if (c, 5 - rr) in lab}))
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
