#!/usr/bin/env python3
"""Write a receiver-style transport directory from a DEV group set (development data only).

    work/venv311/bin/python examples/dec04/scheduler/devset_transport.py work/devsets/dev1246.npz OUT_DIR

The DEV group sets (work/devsets/dev0448.npz, dev1246.npz) hold the CRC-checked data units of two DEV
captures as (groups, 3 phases, 716) arrays. keyed_listen.py --transport reads a receiver transport
directory (data_units.npz with one row per received data unit: counters, phases, du). This writes that
file, one row per (group, phase), so keyed_listen.py runs unchanged on the DEV captures: it re-solves
ks[0..15] itself; the set's own ks/accepted columns are not used.
"""
import argparse
from pathlib import Path

import numpy as np


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('devset')
    ap.add_argument('out')
    a = ap.parse_args()
    z = np.load(a.devset)
    counters, du = z['counters'].astype(np.int64), z['du']
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(out/'data_units.npz', counters=np.repeat(counters, 3),
                        phases=np.tile(np.arange(3, dtype=np.int64), len(counters)),
                        du=du.reshape(-1, du.shape[-1]))
    print(f'{a.devset}: {len(counters)} groups -> {out}/data_units.npz')


if __name__ == '__main__':
    main()
