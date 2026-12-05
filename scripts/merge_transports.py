#!/usr/bin/env python3
"""Merge the CRC-checked data units of several receiver transports into one transport, so that
keyed_listen.py --transport (and scheduled_listen.py through it) decodes the union of what two or
more receivers heard of the same broadcast.

    python scripts/merge_transports.py OUT_TRANSPORT IN_TRANSPORT [IN_TRANSPORT ...]

Each IN_TRANSPORT is a receive_drm_iq.py transport directory (data_units.npz with counters, phases,
du). Units are keyed by (counter, phase). A unit that two inputs both hold must be byte-identical:
every unit passed its own data-unit CRC, so a difference means a CRC false pass in one receiver, and
both copies are then dropped and counted. OUT_TRANSPORT gets data_units.npz (sorted by counter and
phase) and merge.json (inputs, their SHA-256, per-input and merged unit and complete-group counts).
Only data_units.npz is merged; the per-receiver estimator archives are not.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    out, ins = Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]]
    out.mkdir(parents=True, exist_ok=False)
    units, info, conflicts = {}, [], set()
    for t in ins:
        path = t/'data_units.npz'
        with np.load(path) as z:
            c, p, du = z['counters'].astype(np.int64), z['phases'].astype(np.int64), z['du']
        mine = {}
        for ci, pi, d in zip(c, p, du):
            mine.setdefault((int(ci), int(pi)), d)
        for k, d in mine.items():
            if k in units and not np.array_equal(units[k], d):
                conflicts.add(k)
            units.setdefault(k, d)
        groups = {}
        for (ci, pi) in mine:
            groups.setdefault(ci, set()).add(pi)
        info.append(dict(transport=str(t), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), units=len(mine),
                         complete_groups=sum(1 for s in groups.values() if s == {0, 1, 2})))
    for k in conflicts:
        units.pop(k, None)
    keys = sorted(units)
    groups = {}
    for (ci, pi) in keys:
        groups.setdefault(ci, set()).add(pi)
    np.savez_compressed(out/'data_units.npz', counters=np.array([k[0] for k in keys], np.uint32),
                        phases=np.array([k[1] for k in keys], np.uint8),
                        du=np.stack([units[k] for k in keys]) if keys else np.zeros((0, 716), np.uint8))
    rep = dict(inputs=info, merged_units=len(keys), conflicting_units_dropped=len(conflicts),
               merged_complete_groups=sum(1 for s in groups.values() if s == {0, 1, 2}))
    (out/'merge.json').write_text(json.dumps(rep, indent=1) + '\n')
    print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()
