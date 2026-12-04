#!/usr/bin/env python3
"""R for line D (PLAN.md section 10): an independent recomputation of line D's decision figures from saved arrays.
Development data only. Written separately from dev_analyse.py (no import of it or of analyse.py).

    python3 recompute.py --out work/v4-k256-prep/dev-k256/dev/recompute.json

From the fold features (cv/cvfold-<test>.pkl), the per-variant raw-scale weights in dev/report.json and D5's tie table
it recomputes, for A (K=32) and C256 (K=256): every role's pick and softmax confidence (rows with a non-finite
feature dropped, as rerank_k does), the three scoring conventions, top-1, the band table and band rule (live-v2: scan
from the top band, stop at the first non-empty band under 0.40), v2's policy rule, correct among accepted, and the
truth-deleted acceptance. Intervals use its own cluster bootstrap (rng.integers within each capture, seed 7302,
B = 10,000, as critique.py). It checks that counts, point estimates, thresholds and policies equal dev/report.json
exactly, that the picks and confidences equal dev/per-role.npz (confidence to 1e-12), and that each decision comes out
the same; intervals are compared, not required to be equal (different resampling).
"""
import json
from pathlib import Path
import pickle
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
PD = ROOT/'work/v4-k256-prep/dev-k256'
CAPS = ('dev1246', 'dev0448')
BANDS = ((0.9, None), (0.8, 0.9), (0.7, 0.8), (0.6, 0.7), (0.5, 0.6), (0.0, 0.5))


def wilson_hi(k, n, z=1.96):
    p = k/n
    return (p + z*z/(2*n) + z*np.sqrt(p*(1 - p)/n + z*z/(4*n*n)))/(1 + z*z/n)


def boot(strata, cols, stat, B=10000, seed=7302):
    rng = np.random.default_rng(seed)
    cols = np.asarray(cols, float)
    tot = np.zeros((B, cols.shape[1]))
    for s in np.unique(strata):
        G = cols[strata == s]              # one role per (capture, gid) on DEV: units are rows
        for b0 in range(0, B, 2000):
            nb = min(2000, B - b0)
            idx = rng.integers(0, len(G), (nb, len(G)))
            tot[b0:b0 + nb] += G[idx].sum(1)
    with np.errstate(invalid='ignore', divide='ignore'):
        est = stat(tot)
    lo, hi = np.nanquantile(est, [0.025, 0.975])
    return float(stat(cols.sum(0)[None])[0]), float(lo), float(hi)


def band_rule(conf, hit):
    thr = None
    for lo, hi in BANDS:
        m = (conf >= lo) & ((conf < hi) if hi is not None else True)
        if m.sum() and hit[m].mean() < 0.40:
            break
        thr = lo
    return 1.0 + 1e-9 if thr is None else thr


def picks(rows, w, K):
    pk, cf, ok_y = [], [], []
    for r in rows:
        F, top = r['F'][:K], r['top'][:K]
        m = np.isfinite(F).all(1)
        u = F[m] @ w
        e = np.exp(u - u.max())
        e /= e.sum()
        b = int(np.argmax(u))
        pk.append(int(top[m][b]))
        cf.append(float(e.max()))
    return np.array(pk), np.array(cf)


def main():
    out_p = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else PD/'dev/recompute.json'
    rep = json.loads((PD/'dev/report.json').read_text())
    per = np.load(PD/'dev/per-role.npz')
    tz = np.load(PD/'ties/dev.npz')
    lsf, aud = set(), set()
    for c, g, k, le, pe in zip(tz['cap'], tz['gid'], tz['key'], tz['lsf_equal_slots'], tz['pcm_equal']):
        if le:
            lsf.add((int(c), int(g), int(k)))
            if pe:
                aud.add((int(c), int(g), int(k)))
    R = {}
    chk = {}
    for nm, K in (('A', 32), ('C256', 256)):
        P, C, T, PT, CT, CAP, GID = [], [], [], [], [], [], []
        for ci, test in enumerate(CAPS):
            f = pickle.load(open(PD/'cv'/f'cvfold-{test}.pkl', 'rb'))
            w = np.array(list(rep['variants'][nm]['weights'][test].values()))
            p, c = picks(f['rows'][('dev', test)], w, K)
            pt, ct = picks(f['rows'][('devtd', test)], w, K)
            P.append(p); C.append(c); PT.append(pt); CT.append(ct)
            T.append(np.array([r['truth'] for r in f['rows'][('dev', test)]]))
            CAP.append(np.full(len(p), ci)); GID.append(np.array([r['gid'] for r in f['rows'][('dev', test)]]))
        P, C, T, CT, CAP, GID = map(np.concatenate, (P, C, T, CT, CAP, GID))
        assert np.array_equal(CAP, per['cap']) and np.array_equal(GID, per['gid'])
        chk[f'{nm}_picks_equal_per_role'] = bool(np.array_equal(P, per[f'{nm}_pick']))
        chk[f'{nm}_conf_close_per_role'] = bool(np.allclose(C, per[f'{nm}_conf'], rtol=0, atol=1e-12))
        ex = P == T
        hits = dict(exact=ex, lsf=ex | np.array([(int(a), int(b), int(k)) in lsf for a, b, k in zip(CAP, GID, P)]),
                    audio=ex | np.array([(int(a), int(b), int(k)) in aud for a, b, k in zip(CAP, GID, P)]))
        R[nm] = dict(hits=hits, conf=C, td_conf=CT)
    out = dict(checks=chk, conv={})
    for cv in ('exact', 'lsf', 'audio'):
        hA, hC = R['A']['hits'][cv], R['C256']['hits'][cv]
        cA, cC = R['A']['conf'], R['C256']['conf']
        thrC = band_rule(cC, hC)
        rejC = hC[cC < thrC]
        polC = 'solver_all_p_g' if (len(rejC) and rejC.mean() >= 0.5) else 'solver_p_g'
        d = boot(per['cap'], np.stack([hA, hC], 1), lambda S: (S[:, 1] - S[:, 0])/len(hA))
        e = rep['variants']['C256']['conv'][cv]
        o = dict(top1_A=int(hA.sum()), top1_C256=int(hC.sum()), n=len(hA), diff=d, fixed=int((~hA & hC).sum()),
                 lost=int((hA & ~hC).sum()), thr_C256=thrC, policy_C256=polC)
        o['equal_report'] = bool(e['top1']['pooled']['k'] == o['top1_C256']
                                 and rep['variants']['A']['conv'][cv]['top1']['pooled']['k'] == o['top1_A']
                                 and e['band_rule_threshold'] == thrC and e['policy'] == polC
                                 and abs(rep['paired']['C256-A'][cv]['pooled']['sboot']['d'] - d[0]) < 1e-15
                                 and rep['paired']['C256-A'][cv]['pooled']['mcnemar']['fixed'] == o['fixed']
                                 and rep['paired']['C256-A'][cv]['pooled']['mcnemar']['lost'] == o['lost'])
        out['conv'][cv] = o
    b = out['conv']['exact']['diff'][1] > 0 and out['conv']['audio']['diff'][1] > 0
    thr = out['conv']['audio']['thr_C256']
    hA, hC = R['A']['hits']['audio'], R['C256']['hits']['audio']
    aA, aC = R['A']['conf'] >= 0.7, R['C256']['conf'] >= thr
    c_diff = hC[aC].mean() - hA[aA].mean()
    tA, tC = R['A']['td_conf'] >= 0.7, R['C256']['td_conf'] >= thr
    tdcap = per['td_cap']
    dd = boot(tdcap, np.stack([tA, tC], 1), lambda S: (S[:, 1] - S[:, 0])/len(tA))
    d_fail = tC.mean() > wilson_hi(int(tA.sum()), len(tA)) or dd[1] > 0
    out['decisions'] = dict(b256=bool(b), c256=bool(c_diff >= 0), c256_diff=float(c_diff), d256=bool(not d_fail),
                            td_A_0p7=[int(tA.sum()), len(tA)], td_C256_thr=[int(tC.sum()), len(tC)],
                            td_A_wilson_hi=float(wilson_hi(int(tA.sum()), len(tA))), td_paired=dd)
    D = rep['decisions']
    out['decisions_agree'] = dict(b256=out['decisions']['b256'] == D['b256']['pass_'],
                                  c256=out['decisions']['c256'] == D['c256']['pass_'] and abs(c_diff - D['c256']['diff']) < 1e-15,
                                  d256=out['decisions']['d256'] == D['d256']['pass_']
                                  and out['decisions']['td_A_0p7'] == [D['d256']['A_0p7']['k'], D['d256']['A_0p7']['n']]
                                  and out['decisions']['td_C256_thr'] == [D['d256']['C256_thr']['k'], D['d256']['C256_thr']['n']])
    out['pass'] = bool(all(chk.values()) and all(v['equal_report'] for v in out['conv'].values())
                       and all(out['decisions_agree'].values()))
    out_p.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
