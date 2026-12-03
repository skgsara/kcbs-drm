#!/usr/bin/env python3
"""Offline: pick the (j0, j1) key among lsf_joint.py's chain top-32 by chain + w * table score (development).

    python examples/dec03/lsf-pair/combine_top.py JOINT.npz [JOINT.npz ...]

w = 0 is lsf_joint.py's own choice (chain only); w = inf is the table argmax. Reports top-1 per file.
"""
import sys

import numpy as np

WS = (0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, np.inf)


def pick(J, w):
    keys, S, C = J['top_keys'], J['top_S'], J['top_chain']
    valid = keys >= 0
    if np.isinf(w):
        sc = np.where(valid, S, -np.inf)
    else:
        sc = np.where(valid, C + w*S, -np.inf)
    return keys[np.arange(len(keys)), np.argmax(sc, 1)]


def main():
    for path in sys.argv[1:]:
        J = np.load(path)
        truth = (J['t0'].astype(int) << 8) | J['t1'].astype(int)
        line = ' '.join(f'w={w:g}:{np.mean(pick(J, w) == truth):.3f}' for w in WS)
        print(f'{path}: n {len(truth)}  {line}')


if __name__ == '__main__':
    main()
