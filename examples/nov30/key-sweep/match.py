"""Score predicted text-tail keys against the verified corpus.

A hypothesis supplies predicted ks[0..15] for every corpus counter (or a subset). The statistics are chosen
so that a construction that is right only up to a simple post-processing step still stands out:

  exact16        rows whose 16 predicted bytes all equal the verified key (chance 2^-128 per row)
  byte_equal     per-position equality count; chance N/256 per position
  xor_const      per position, the most frequent value of pred XOR true; a construction that is right up to a fixed
                 XOR whitening byte puts nearly every row in one bin (chance max about N/256 + 4 sigma)
  add_const      the same for (true - pred) mod 256
  perm_equal     equality count for every (pred position, true position) pair: catches byte reordering

Every count has a one-sided binomial tail probability against the uniform model. `flag` applies a Bonferroni
correction over the number of statistics computed for this hypothesis times `family_size`, the number of
hypotheses in the sweep. Exact 16-byte matches on two or more rows need no correction (chance below 2^-250).
"""
from pathlib import Path

import numpy as np
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / 'work/key-sweep/corpus.npz'


def load(path=CORPUS):
    z = np.load(path)
    return {k: z[k] for k in z.files}


def _max_bin(values):
    """values: (N, P) uint8 -> per-column max bin count."""
    out = np.empty(values.shape[1], np.int64)
    for j in range(values.shape[1]):
        out[j] = np.bincount(values[:, j], minlength=256).max()
    return out


def _tail_max_of_256(count, n):
    """P(max of 256 multinomial bins >= count), Bonferroni over the 256 bins (conservative)."""
    return min(1.0, 256 * binom.sf(count - 1, n, 1 / 256))


def score(pred, true, family_size=1):
    pred = np.asarray(pred, np.uint8)
    true = np.asarray(true, np.uint8)
    assert pred.shape == true.shape and pred.shape[1] == 16
    n = len(pred)
    eq = pred == true
    exact16 = int(eq.all(axis=1).sum())
    byte_equal = eq.sum(axis=0)
    xor_const = _max_bin(pred ^ true)
    add_const = _max_bin((true.astype(np.int16) - pred).astype(np.uint8))
    perm = np.array([[(pred[:, i] == true[:, j]).sum() for j in range(16)] for i in range(16)])
    tests = []
    tests += [('byte_equal', j, int(c), float(binom.sf(c - 1, n, 1 / 256))) for j, c in enumerate(byte_equal)]
    tests += [('xor_const', j, int(c), _tail_max_of_256(c, n)) for j, c in enumerate(xor_const)]
    tests += [('add_const', j, int(c), _tail_max_of_256(c, n)) for j, c in enumerate(add_const)]
    tests += [('perm_equal', (i, j), int(perm[i, j]), float(binom.sf(perm[i, j] - 1, n, 1 / 256)))
              for i in range(16) for j in range(16) if i != j]
    m = len(tests) * max(1, family_size)
    worst = min(tests, key=lambda t: t[3])
    p_bonf = min(1.0, worst[3] * m)
    return dict(rows=n, exact16=exact16, byte_equal_total=int(byte_equal.sum()),
                byte_equal_expected=round(n * 16 / 256, 1), strongest=dict(stat=worst[0], where=worst[1],
                count=worst[2], p_raw=worst[3], p_bonferroni=p_bonf),
                flag=bool(exact16 >= 2 or p_bonf < 0.01))


def planted_check(make_pred, counters, rng, transform=None):
    """Positive control: plant the hypothesis' own output (optionally post-transformed) as the 'true' keys."""
    planted = np.asarray(make_pred(counters), np.uint8)
    if transform is not None:
        planted = transform(planted, rng)
    return score(np.asarray(make_pred(counters), np.uint8), planted)


def negative_check(make_pred, counters, rng):
    """Negative control: uniform random 'true' keys must not flag."""
    return score(np.asarray(make_pred(counters), np.uint8), rng.integers(0, 256, (len(counters), 16), dtype=np.uint8))
