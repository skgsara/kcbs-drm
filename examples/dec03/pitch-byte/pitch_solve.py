#!/usr/bin/env python3
"""Pitch key byte j2 for hidden roles 2 and 3 from candidate pitch contours (development).

    python examples/dec03/pitch-byte/pitch_solve.py SYN.npz OUT.npz [--groups N]

Contours follow the layout in pitch_dev2.py, computed from the bits:
  GENERIC sf0 = 20 + i/4, sf1 relative (6 b), sf2 9 b absolute with offset 20 when sf0 < 44 and 34
  otherwise (85-88% exact on DEV), sf3 relative (6 b); VOICED sf0 = 17 + i/4, sf1-sf3 relative (5 b).
Role 2 is solved first: left anchor the role-1 word's sf3 (exact), right anchor the role-3 word's sf3
when it is GENERIC (clear bits) or the next role-0 word's sf0 (lag 2). Role 3 then uses the solved
role 2 (or its clear GENERIC sf3) on the left and the next role-0 word's sf0 on the right. Densities
of sf0(next) - sf3(previous) per (class, class) pair are histograms over DEV exact role-0 -> role-1
pairs (devvals.npz); lag-2 uses the same density with doubled spread. GENERIC adds the in-frame step
sf2 - sf1. Saved: best key, truth, per-bit flip margins.
"""
import argparse
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from pitch_dev2 import GEN, VOI, Hist, cls, field, rel  # noqa: E402

V = np.arange(256)


def contour(bits, mode, j2plain):
    p = np.asarray(j2plain).astype(np.int64)
    if mode in GEN:
        s0 = 20 + ((field(bits, 54, 2) << 8) | p)/4
        s1 = rel(s0, field(bits, 99, 6), 8, 20.0)
        i2 = field(bits, 140, 9)
        s2 = np.where(s0 < 44, 20 + i2/4, 34 + i2/4)
        s3 = rel(s2, field(bits, 184, 6), 8, 20.0)
        return s0, s1, s2, s3
    if mode in VOI:
        s0 = 17 + ((field(bits, 52, 4) << 6) | (p >> 2))/4
        s1 = rel(s0, field(bits, 97, 5), 4, 17.0)
        s2 = rel(s1, field(bits, 145, 5), 4, 17.0)
        s3 = rel(s2, field(bits, 185, 5), 4, 17.0)
        return s0, s1, s2, s3
    return None


def train(devvals):
    z = np.load(devvals)
    v, m = z['vals'], z['mode']
    h = Hist()
    for s in range(0, len(m) - 1):
        if s % 60 % 4 != 0:
            continue
        m0, m1 = int(m[s]), int(m[s+1])
        if m0 in GEN:
            h.add('intra', v[s, 22] - v[s, 21])
        if (m0 in GEN or m0 in VOI) and (m1 in GEN or m1 in VOI):
            h.add((cls(m0), cls(m1)), v[s+1, 20] - v[s, 23])
    return h


def solve_role(h, bits, modes, cipher_j2, r, known_sf3, known_sf0):
    """Score of each key for role r; known_sf3/known_sf0: dict slot -> lag of anchors."""
    score = np.zeros(256)
    n = 0
    for s in range(r, 60, 4):
        m = int(modes[s])
        if not (m in GEN or m in VOI):
            continue
        c = contour(bits[s], m, cipher_j2[s] ^ V)
        n += 1
        if s - 1 in known_sf3:
            score += h.logp((cls(int(modes[s-1])), cls(m)), c[0] - known_sf3[s-1])
        for lag in (1, 2):
            u = s + lag
            if u in known_sf0:
                d = known_sf0[u] - c[3]
                score += h.logp((cls(m), cls(int(modes[u]))), d/lag)
                break
        if m in GEN:
            score += h.logp('intra', c[2] - c[1])
    return score, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('syn')
    ap.add_argument('out')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--devvals', default=str(ROOT/'work/devsets/devvals.npz'))
    a = ap.parse_args()
    h = train(a.devvals)
    z = np.load(a.syn)
    plain, cipher, ks = z['plain'][:a.groups], z['cipher'][:a.groups], z['ks'][:a.groups]
    rec = []
    for g in range(len(plain)):
        modes = plain[g, :, 0]
        bits_plain = np.unpackbits(plain[g], axis=1)
        cj2 = cipher[g, :, 7].astype(int)
        known_sf3, known_sf0 = {}, {}
        for s in range(60):
            m = int(modes[s])
            if s % 4 in (0, 1) and (m in GEN or m in VOI):
                c = contour(bits_plain[s], m, np.array([plain[g, s, 7]]))
                known_sf3[s], known_sf0[s] = float(c[3][0]), float(c[0][0])
            elif s % 4 in (2, 3) and m in GEN:
                known_sf3[s] = float(contour(bits_plain[s], m, np.array([0]))[3][0])   # clear sf2/sf3
        for r in (2, 3):
            # bits of hidden frames: only clear fields are used by contour() besides j2
            score, n = solve_role(h, bits_plain, modes, cj2, r, known_sf3, known_sf0)
            if n == 0:
                continue
            k = int(np.argmax(score))
            flips = [score[k] - score[((V >> b) & 1) != ((k >> b) & 1)].max() for b in range(8)]
            rec.append((g, r, k, int(ks[g, 11*r + 2]), n, *flips))
            if r == 2:
                for s in range(2, 60, 4):
                    m = int(modes[s])
                    if m in GEN or m in VOI:
                        c = contour(bits_plain[s], m, np.array([cj2[s] ^ k]))
                        known_sf3[s] = float(c[3][0])
    R = np.array(rec, float)
    np.save(a.out, R)
    for r in (2, 3):
        x = R[R[:, 1] == r]
        ok = x[:, 2] == x[:, 3]
        print(f'role {r}: groups {len(x)}  byte top-1 {ok.mean():.3f}')
        for b in range(7, -1, -1):
            right = ((x[:, 2].astype(int) ^ x[:, 3].astype(int)) >> b) & 1 == 0
            fm = x[:, 5 + b]
            print(f'   key bit {b}: acc {right.mean():.3f}   flip>=4: acc {right[fm>=4].mean() if (fm>=4).any() else np.nan:.3f} cov {(fm>=4).mean():.2f}')


if __name__ == '__main__':
    main()
