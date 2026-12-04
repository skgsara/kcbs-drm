#!/usr/bin/env python3
"""Compute and cache F1/F2 features (common_b.py) for every AM file of sessions 1-4 and the five keyed WAVs.

    nice -n 19 python3 examples/dec04/refdiag/impl_b/features_b.py
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common_b as C  # noqa: E402


def job(path):
    t = time.time()
    f1, f2 = C.cached_features(path)
    return str(path), f1.shape[1], f2.shape[1], round(time.time() - t, 1)


def main():
    paths = [C.ROOT/r['wav'] for key in C.AM_DIRS for r in C.am_files(*key)]
    paths += [C.KEYED[k]['dir']/'keyed.wav' for k in C.KEYED]
    with ProcessPoolExecutor(2) as pool:
        for res in pool.map(job, paths):
            print(*res, flush=True)


if __name__ == '__main__':
    main()
