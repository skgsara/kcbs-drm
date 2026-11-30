"""Verifier: the study's 'random j9 costs 59% of the gain' is tcx_j9j10rand (j9 AND j10 random). Split off the
j9 increment over a random j10 alone (tcx_j10rand), per source, from the study's main_eval.json cost shares.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-value/verify/j9_increment.py
"""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
import numpy as np
V = Path(__file__).resolve().parent
M = json.loads((V.parent / 'results' / 'main_eval.json').read_text())
srcs = list(M['per_source'])
cs = lambda f, s: M['per_source'][s]['cost_share'][f]['lsd_lo']['point']
pt = lambda d, s: M['per_source'][s]['differences'][d]['lsd_lo']['point']
inc_share = [cs('tcx_j9j10rand', s) - cs('tcx_j10rand', s) for s in srcs]
inc_pts = [pt('cost_tcx_j9j10rand', s) - pt('cost_tcx_j10rand', s) for s in srcs]
gate_inc = [cs('tcx_j9j10gate', s) - cs('tcx_j10gate', s) for s in srcs]
out = dict(j9_random_increment_share=dict(per_source=dict(zip(srcs, inc_share)), median=float(np.median(inc_share))),
           j9_random_increment_points=dict(per_source=dict(zip(srcs, inc_pts)), median=float(np.median(inc_pts))),
           j9_gate_increment_share=dict(median=float(np.median(gate_inc)), range=[min(gate_inc), max(gate_inc)]),
           j9j10rand_share_median=float(np.median([cs('tcx_j9j10rand', s) for s in srcs])),
           j10rand_share_median=float(np.median([cs('tcx_j10rand', s) for s in srcs])))
(V / 'results' / 'j9_increment.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
