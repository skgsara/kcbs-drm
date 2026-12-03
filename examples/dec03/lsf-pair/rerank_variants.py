#!/usr/bin/env python3
"""Sign-constrained re-ranker variants on DEV folds, hyun02 and the am02 diagnosis groups (development; README Toward v2)."""
import pickle, sys, numpy as np
sys.path.insert(0, 'examples/dec03/lsf-pair')
import rerank as RR
from scipy.optimize import minimize
SIGN = np.array([1, 1, 1, 1, 1, -1, -1])           # table chain prior static pair nber ninv
VARS = {'free, all (v2)': (list(range(7)), False), 'signed, all': (list(range(7)), True),
        'signed, no static': ([0, 1, 2, 4, 5, 6], True), 'signed, no static/prior': ([0, 1, 4, 5, 6], True),
        'signed, intrinsic': ([0, 1, 5, 6], True)}
class A: skip, groups, min_acelp = 0, 10**9, 0.5
def rows_of(J, Cs, frames, st, pr, ps):
    out = []
    for c in Cs:
        F = RR.features(c, J, frames[c['gid']], st, pr, ps)
        ok = np.isfinite(F).all(1)
        y = np.flatnonzero(c['top'][ok] == c['truth'])
        out.append((F[ok], int(y[0]) if len(y) else -1, c['top'][ok], c['truth']))
    return out
def fitw(rows, cols, signed):
    tr = [(F[:, cols], y) for F, y, _, _ in rows if y >= 0]
    sd = RR.standardise([F for F, _ in tr])
    b = [(0, None) if SIGN[c] > 0 else (None, 0) for c in cols] if signed else None
    w = minimize(RR.nll, np.zeros(len(cols)), args=([F/sd for F, _ in tr], [y for _, y in tr]), jac=True, method='L-BFGS-B', bounds=b).x
    return w/sd
def acc(rows, cols, w):
    return np.mean([top[np.argmax(F[:, cols] @ w)] == t for F, y, top, t in rows])
data = {}
for cap in RR.CAPS:
    data[cap] = (np.load(f'work/dec03-rerank/joint-{cap}-r1.npz'), pickle.load(open(f'work/dec03-rerank/cands-{cap}-r1.pkl', 'rb')), RR.ciphers(cap))
res = {k: {} for k in VARS}
for test in RR.CAPS:
    train = [c for c in RR.CAPS if c != test][0]
    st, pa = RR.fit_densities(np.arange(*RR.CAPS[train]))
    pr = RR.train_prior([f'work/devsets/{train}.npz'])
    R = {cap: rows_of(*data[cap], st, pa, pr) for cap in RR.CAPS}
    for k, (cols, sg) in VARS.items():
        res[k][test] = acc(R[test], cols, fitw(R[train], cols, sg))
st, pa = RR.fit_densities(np.concatenate([np.arange(*RR.CAPS[c]) for c in RR.CAPS]))
pr = RR.train_prior([f'work/devsets/{c}.npz' for c in RR.CAPS])
pa2 = dict(pa); pa2[2] = pa[3]
Rall = sum((rows_of(*data[cap], st, pa, pr) for cap in RR.CAPS), [])
sets = {}
fr = {G['gid']: G['frames'] for G in RR.load_groups('syn', 'work/syn/hyun02/syn.npz', A)}
sets['hyun02'] = sum((rows_of(dict(np.load(f'work/dec03-rerank/joint-syn-s{sk}.npz')), pickle.load(open(f'work/dec03-rerank/cands-syn-s{sk}.pkl', 'rb')), fr, st, pa2, pr) for sk in (0, 250)), [])
fr = {G['gid']: G['frames'] for G in RR.load_groups('syn', 'work/syn/am02/syn.npz', A)}
sets['am02 (100 g, diag)'] = rows_of(dict(np.load('work/dec03-rerank/diag-am02-g100.npz')), pickle.load(open('work/dec03-rerank/diag-am02-g100.pkl', 'rb')), fr, st, pa2, pr)
for k, (cols, sg) in VARS.items():
    w = fitw(Rall, cols, sg)
    for name, rows in sets.items():
        res[k][name] = acc(rows, cols, w)
    res[k]['w'] = dict(zip([RR.FEATS[c] for c in cols], np.round(w, 3).tolist()))
res['v1 chain'] = {name: np.mean([top[np.argmax(F[:, 1])] == t for F, y, top, t in rows]) for name, rows in sets.items()}
for k, v in res.items():
    print(f'{k:26s}', {kk: (round(float(vv), 3) if not isinstance(vv, dict) else vv) for kk, vv in v.items()})
