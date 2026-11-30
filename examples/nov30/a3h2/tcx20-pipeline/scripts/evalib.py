"""Decision-rule application and statistics shared by calibrate.py and evaluate.py (no probe needed)."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import beta

STUDY = Path(__file__).resolve().parent.parent
RESULTS = STUDY/'results'
BINS = [(4, 7), (8, 10), (11, 13), (14, 15)]


def load(path):
    return [json.loads(l) for l in open(path)]


def decision(s, zstar):
    """Frozen rule (protocol section 3, steps 5-6)."""
    if s is None or s.get('status') != 'ok':
        return 'abstain'
    z = s.get('z')
    if z is None or not np.isfinite(z):
        return 'abstain'
    return 'accept' if (s['agree'] and z >= zstar) else 'abstain'


def outcome(s, zstar, truth=None):
    """truth: the case's true (v5..v9); needed for exact j5..j8 as protocol section 4 defines it (the selected set
    holds a single j5..j8 combination, equal to the truth).  Without truth, falls back to 'correct and unique'."""
    d = decision(s, zstar)
    if d == 'abstain':
        return dict(accept=False, correct=False, fa=False, exact58=False, unique59=False)
    corr = bool(s['correct'])
    if truth is None:
        ex58 = corr and s['v58_unique']
    else:
        ex58 = s['v58_unique'] and list(s['v58'][0]) == list(truth[:4])
    return dict(accept=True, correct=corr, fa=not corr, exact58=bool(ex58),
                unique59=corr and s['class_size'] == 1)


def cp(k, n, alpha=0.05):
    """Two-sided 95% Clopper-Pearson interval; for k == 0 also the one-sided 95% upper bound."""
    if n == 0:
        return dict(k=k, n=n, rate=None, ci95=None)
    lo = 0.0 if k == 0 else float(beta.ppf(alpha/2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha/2, k + 1, n - k))
    out = dict(k=int(k), n=int(n), rate=round(k/n, 4), ci95=[round(lo, 4), round(hi, 4)])
    if k == 0:
        out['upper95_one_sided'] = round(float(beta.ppf(1 - alpha, 1, n)), 4)
    return out


def bin_of(n):
    for a, b in BINS:
        if a <= n <= b:
            return '%d-%d' % (a, b)
    return 'other'
