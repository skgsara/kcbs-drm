#!/usr/bin/env python3
"""Can a masked FCB key byte be identified from pulse/pitch-pulse alignment? (development probe)

    python examples/dec03/fcb/fcb_probe.py SYN.npz OUT.npz [--groups N] [--policy exact|base]

Decodes the synthetic stream (exact, or the live 'base' stream with roles 2-3 erased... exact only for
now) with the FCB dump decoder. For every GENERIC/VOICED subframe and every masked byte j that overlaps
its FCB index, the 256 XOR deltas d of byte j give candidate pulse sets (d = 0 is the truth). Scores per
candidate: A = sum over pulses of |v[p]| / rms(v), v the adaptive excitation; B = sum of sign*v[p] / rms.
Per (group, role, j) the scores are summed over the role's frames and the rank of d = 0 is reported,
with deltas restricted to the FCB bits of byte j (other bits do not change any candidate).
"""
import argparse
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/fcb'))
import fcb_dump as F  # noqa: E402


def cand_scores(bits, rec, j):
    pos, nb = int(rec['pos']), int(rec['nbits'])
    lo, hi = 8 + 24*j, 16 + 24*j
    if hi <= pos or lo >= pos + nb:
        return None
    v = rec['v'].astype(float)
    rms = np.sqrt((v**2).mean()) + 1e-9
    out = np.full((256, 2), np.nan)
    b = bits.copy()
    for d in range(256):
        b[lo:hi] = bits[lo:hi] ^ ((d >> np.arange(7, -1, -1)) & 1)
        c = F.pulses(F.words_of(b, pos, nb), nb)
        if c is None:
            continue
        nz = np.flatnonzero(c)
        out[d, 0] = (np.abs(v[nz]) * np.abs(c[nz])).sum() / rms
        out[d, 1] = (v[nz] * c[nz]).sum() / rms
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('syn')
    ap.add_argument('out')
    ap.add_argument('--groups', type=int, default=20)
    a = ap.parse_args()
    z = np.load(a.syn)
    plain = z['plain'][:a.groups]
    G = len(plain)
    R = F.dump(plain.reshape(-1, 33), np.ones(G*60, bool))
    bits = np.unpackbits(plain.reshape(-1, 33), axis=1)
    agg = {}
    for rec in R:
        f = int(rec['frame'])
        g, s = divmod(f, 60)
        for j in range(2, 10):
            sc = cand_scores(bits[f], rec, j)
            if sc is None:
                continue
            key = (g, s % 4, j)
            agg[key] = agg.get(key, 0) + np.nan_to_num(sc, nan=-1e3)
    rows = []
    for (g, r, j), S in agg.items():
        for m in range(2):
            x = S[:, m]
            rows.append((g, r, j, m, (x > x[0]).sum(), len(np.unique(x)), x.max() - np.sort(x)[-2] if x.argmax() == 0 else x[0] - x.max()))
    rows = np.array(rows, float)
    np.savez(a.out, rows=rows)
    for m, name in enumerate(('A |v| at pulses', 'B signed')):
        print(name)
        for j in range(2, 10):
            x = rows[(rows[:, 2] == j) & (rows[:, 3] == m)]
            if len(x):
                print(f'  j{j}: n {len(x)}  top-1 {np.mean(x[:,4]==0):.2f}  median rank {np.median(x[:,4]):.0f} of ~{np.median(x[:,5]):.0f} distinct')


if __name__ == '__main__':
    main()
