"""Assemble complete three-phase groups from per-data-unit archives (counters, phases, du).

    python scripts/du_groups.py data-units.npz groups.npz

Writes counters (N,) and du (N, 3, 716) for every counter with all three phases. Conflicting
copies of one (counter, phase) are dropped.
"""
import sys

import numpy as np


def complete_groups(counters, phases, du):
    seen, bad = {}, set()
    for c, p, d in zip(np.asarray(counters, np.int64), np.asarray(phases), np.asarray(du, np.uint8)):
        k = (int(c), int(p))
        if k in seen and not np.array_equal(seen[k], d):
            bad.add(k)
        seen.setdefault(k, d)
    for k in bad:
        seen.pop(k)
    full = sorted(c for c in {c for c, _ in seen} if all((c, p) in seen for p in range(3)))
    out = np.zeros((len(full), 3, 716), np.uint8)
    for i, c in enumerate(full):
        for p in range(3):
            out[i, p] = seen[(c, p)]
    return np.array(full, np.uint32), out


def main():
    z = np.load(sys.argv[1])
    c, du = complete_groups(z['counters'], z['phases'], z['du'])
    np.savez_compressed(sys.argv[2], counters=c, du=du)
    print(f'{len(c)} complete groups')


if __name__ == '__main__':
    main()
