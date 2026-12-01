"""Baseline for the accept rule in the 8 truth-absent, non-vacuous Stage-4 pools.

    python3 work/a3h/beam/verify/copula_baseline.py   # -> verify/copula_baseline.json

P(the top-prev class is also strictly top-self) if (prev, self) over classes followed a Gaussian copula with
the pool's observed Spearman correlation (from recheck.json). This is the wrong-accept probability the rule
would have from the observed prev/self association alone, with no truth signal. Monte Carlo, 20,000 draws/pool.
"""
import json
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
rc = json.loads((HERE/'recheck.json').read_text())['accept_rule_baseline_truth_absent']
rng = np.random.default_rng(5)
rows, tot_ind, tot_cop = [], 0.0, 0.0
for p in rc['pools']:
    n, rs = p['n_classes'], p['spearman_prev_self']
    r = 2*np.sin(np.pi*rs/6)
    D = 20000
    x = rng.standard_normal((D, n)).astype(np.float32)
    y = (r*x + np.sqrt(1 - r*r)*rng.standard_normal((D, n))).astype(np.float32)
    pr = float((x.argmax(1) == y.argmax(1)).mean())
    rows.append(dict(tag=p['tag'], n_classes=n, spearman=round(rs, 3), p_indep=round(1/n, 5), p_copula=round(pr, 5)))
    tot_ind += 1/n
    tot_cop += pr
out = dict(rows=rows, expected_wrong_accepts_independent=round(tot_ind, 3), expected_wrong_accepts_copula=round(tot_cop, 3),
           p_zero_wrong_accepts_copula=round(float(np.prod([1 - r['p_copula'] for r in rows])), 3))
(HERE/'copula_baseline.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
