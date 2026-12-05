#!/usr/bin/env python3
"""GF(2) affine-relation and byte-function tests of labelled hidden key bits against known material
(development; design from docs/consult/mythos-reflabel.md, Q3).

    python gf2.py OUT.json --pair LABELS.npz KEYED_DIR [--pair ...] [--tier strict|standard]

Rows: groups with a label of the given tier for the target byte (role 2: ks[22], ks[23]; role 3:
ks[33], ks[34]) and an accepted text key ks[0..15]. Receivers are pooled per counter (conflicting
labels drop the counter). Per target bit and regressor set:
  R1  the 128 bits of ks[0..15] + constant
  R2  counter bits (big and little endian, Gray code) + counter offset from the first row + constant
  R3  R1 + the 32 big-endian counter bits
A system is solved on random subsets of (unknowns + 30) rows (200 draws); a consistent solution is
validated on the rows outside the subset. Agreement near 1 is a hit; near 0.5 is nothing.
Controls: a planted affine relation in R1 with 1% flips (must be found) and deranged targets.
Byte-function test: is a labelled key byte a function of one known byte, or of the XOR of two?
(pairs of rows sharing that input value; chance of equal outputs 1/256).
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from summarise import accept, strict  # noqa: E402

RNG = np.random.default_rng(20261205)


def solve_gf2(A, b):
    """Gaussian elimination over GF(2); returns a solution x or None if inconsistent."""
    A = A.copy().astype(np.uint8)
    b = b.copy().astype(np.uint8)
    n, m = A.shape
    piv_cols = []
    r = 0
    for c in range(m):
        rows = np.flatnonzero(A[r:, c]) + r
        if not len(rows):
            continue
        p = rows[0]
        if p != r:
            A[[r, p]] = A[[p, r]]
            b[[r, p]] = b[[p, r]]
        others = np.flatnonzero(A[:, c])
        others = others[others != r]
        A[others] ^= A[r]
        b[others] ^= b[r]
        piv_cols.append(c)
        r += 1
        if r == n:
            break
    if b[r:].any():
        return None
    x = np.zeros(m, np.uint8)
    for i, c in enumerate(piv_cols):
        x[c] = b[i]
    return x


def ransac(X, y, draws=200, extra=30):
    n, m = X.shape
    k = m + extra
    if n < k + 10:
        return dict(rows=n, unknowns=m, tested=False)
    best = 0.0
    consistent = 0
    for _ in range(draws):
        idx = RNG.choice(n, k, replace=False)
        x = solve_gf2(X[idx], y[idx])
        if x is None:
            continue
        consistent += 1
        rest = np.setdiff1d(np.arange(n), idx)
        agree = float(((X[rest] @ x) % 2 == y[rest]).mean())
        best = max(best, agree)
    return dict(rows=n, unknowns=m, tested=True, consistent_draws=consistent, best_holdout_agreement=best)


def bits(arr, nbits):
    return ((arr[:, None] >> np.arange(nbits - 1, -1, -1)) & 1).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out')
    ap.add_argument('--pair', nargs=2, action='append', required=True)
    ap.add_argument('--tier', default='strict', choices=('strict', 'standard'))
    a = ap.parse_args()
    keys, labs, bad = {}, {}, set()
    for lab_path, kd in a.pair:
        with np.load(Path(kd)/'keys.npz') as z:
            for c, k, ok in zip(z['counters'], z['ks'], z['accepted']):
                if ok:
                    keys[int(c)] = bytes(k[:16])
        z = dict(np.load(lab_path))
        sel = strict(z) if a.tier == 'strict' else accept(z)
        last = {}
        for i in range(len(z['counter'])):
            if not z['val'][i]:
                last[(int(z['counter'][i]), int(z['role'][i]))] = (int(z['k0'][i]), int(z['k1'][i]), bool(sel[i]))
        for (c, r), (k0, k1, ok) in last.items():
            if not ok:
                continue
            if (c, r) in labs and labs[(c, r)] != (k0, k1):
                bad.add((c, r))
            labs[(c, r)] = (k0, k1)
    for k in bad:
        labs.pop(k, None)
    res = dict(tier=a.tier, conflicts_dropped=len(bad), tests={}, byte_function={})
    for role in (2, 3):
        cs = sorted(c for (c, r) in labs if r == role and c in keys)
        if not cs:
            continue
        K = np.array([list(keys[c]) for c in cs], np.uint8)
        Kb = np.unpackbits(K, axis=1)
        C = np.array(cs, np.uint64)
        cb = bits(C.astype(np.int64), 32)
        cl = bits(np.array([int.from_bytes(int(c).to_bytes(4, 'big'), 'little') for c in cs], np.int64), 32)
        cg = bits((C ^ (C >> np.uint64(1))).astype(np.int64), 32)
        co = bits((C - C.min()).astype(np.int64), 32)
        one = np.ones((len(cs), 1), np.uint8)
        R = {'R1': np.hstack([Kb, one]), 'R2': np.hstack([cb, cl, cg, co, one]), 'R3': np.hstack([Kb, cb, one])}
        T = np.array([labs[(c, role)] for c in cs], np.uint8)
        Tb = np.unpackbits(T, axis=1)          # 16 target bits: k0 then k1
        for name, X in R.items():
            out = []
            for b in range(16):
                out.append(ransac(X, Tb[:, b]))
            res['tests'][f'role{role}_{name}'] = dict(rows=len(cs), unknowns=X.shape[1],
                                                       max_holdout_agreement=max((o.get('best_holdout_agreement', 0) for o in out), default=None),
                                                       tested=all(o['tested'] for o in out), per_bit=out)
        # controls on R1
        X = R['R1']
        w = RNG.integers(0, 2, X.shape[1]).astype(np.uint8)
        y = (X @ w) % 2
        flip = RNG.random(len(y)) < 0.01
        res['tests'][f'role{role}_R1_planted_control'] = ransac(X, (y ^ flip).astype(np.uint8))
        res['tests'][f'role{role}_R1_deranged_control'] = ransac(X, Tb[RNG.permutation(len(cs)), 0])
        # byte-function test
        bf = {}
        for t in range(2):
            tgt = T[:, t]
            best = (0, None, 0)
            for j in range(16):
                for j2 in range(j, 16):
                    inp = K[:, j] if j == j2 else K[:, j] ^ K[:, j2]
                    pairs = eq = 0
                    for v in np.unique(inp):
                        ix = np.flatnonzero(inp == v)
                        if len(ix) > 1:
                            vals = tgt[ix]
                            pairs += len(ix)*(len(ix)-1)//2
                            _, cnt = np.unique(vals, return_counts=True)
                            eq += int((cnt*(cnt-1)//2).sum())
                    if pairs and eq/pairs > best[0]:
                        best = (eq/pairs, (j, j2), pairs)
            bf[f'k{t}'] = dict(best_equal_rate=best[0], inputs=best[1], pairs=best[2], chance=1/256)
        res['byte_function'][f'role{role}'] = bf
    Path(a.out).write_text(json.dumps(res, indent=1) + '\n')
    summ = {k: (v.get('max_holdout_agreement', v.get('best_holdout_agreement')), v.get('rows'), v.get('unknowns'), v.get('tested'))
            for k, v in res['tests'].items()}
    print(json.dumps(dict(summary=summ, byte_function=res['byte_function']), indent=1))


if __name__ == '__main__':
    main()
