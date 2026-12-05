#!/usr/bin/env python3
"""Diagnosis of the D7/D8 regression failures (light; no K=256 outcome is computed).

    python3 diag_blas.py OUT.json

For the fold that D7 computed (test dev1246, train dev0448) it compares D7's first 64 feature rows with the K=64
round's (work/v4-k64/analyse/cvfold-dev1246.pkl): keys, truth and v1 fields, and the size of the feature differences
per feature column. It then fits the K=32 recipe (A) and the K=64 refit (C64) on each pass's training rows and applies
them to its test rows (analyse.py's fit_w / apply_w), and compares picks, confidences, band tables, thresholds and
policies between the two passes, and A's per-role confidences with work/dec03-rerank/rerank-cv-v3.json (dev1246).
"""
import json
from pathlib import Path
import pickle
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))
import analyse as AN  # noqa: E402

FEATS = ('table', 'chain', 'prior', 'static', 'pair', 'nber', 'ninv')


def main():
    new = pickle.load(open(ROOT/'work/v4-k256-prep/dev-k256/cv/cvfold-dev1246.pkl', 'rb'))
    old = pickle.load(open(ROOT/'work/v4-k64/analyse/cvfold-dev1246.pkl', 'rb'))
    out = dict(fold='test dev1246, train dev0448', blocks={})
    for key in old['rows']:
        a, b = new['rows'][key], old['rows'][key]
        same_keys = all(np.array_equal(x['top'][:64], y['top'][:64]) and x['truth'] == y['truth'] and x['gid'] == y['gid']
                        and x['v1_32'] == y['v1_32'] and x['v1_64'] == y['v1_64'] and x['acc_32'] == y['acc_32']
                        and x['acc_64'] == y['acc_64'] for x, y in zip(a, b))
        Fa = np.stack([x['F'][:64] for x in a])
        Fb = np.stack([y['F'][:64] for y in b])
        fin = np.isfinite(Fa) & np.isfinite(Fb)
        nan_same = bool(np.array_equal(np.isnan(Fa), np.isnan(Fb)))
        d = np.where(fin, np.abs(Fa - Fb), 0.0)
        rel = np.where(fin, d/np.maximum(np.abs(Fb), 1e-300), 0.0)
        out['blocks'][str(key)] = dict(
            roles=len(a), keys_truth_v1_equal=bool(same_keys), nan_pattern_equal=nan_same,
            columns_bit_equal={f: bool(np.array_equal(Fa[..., j], Fb[..., j], equal_nan=True)) for j, f in enumerate(FEATS)},
            max_abs_diff={f: float(d[..., j].max()) for j, f in enumerate(FEATS)},
            max_rel_diff={f: float(rel[..., j].max()) for j, f in enumerate(FEATS)})
    res = {}
    for tag, P in (('k256_pass_omp1', new), ('k64_round', old)):
        trn, tst = P['rows'][('dev', 'dev0448')], P['rows'][('dev', 'dev1246')]
        tdr = P['rows'][('devtd', 'dev1246')]
        r = {}
        for nm, kf, ka in (('A', 32, 32), ('C64', 64, 64)):
            w, sd = AN.fit_w(AN.cv_rows(trn, kf))
            conf, hit, pick = AN.apply_w(AN.cv_rows(tst, ka), w, sd)
            ctd, _, _ = AN.apply_w(AN.cv_rows(tdr, ka), w, sd)
            r[nm] = dict(w=(w/sd), conf=conf, hit=hit, pick=pick, ctd=ctd)
        res[tag] = r
    cmp_ = {}
    ref = json.loads((ROOT/'work/dec03-rerank/rerank-cv-v3.json').read_text())['dev1246']['per_role']
    for nm in ('A', 'C64'):
        a, b = res['k256_pass_omp1'][nm], res['k64_round'][nm]
        bt_a, bt_b = AN.band_table(a['conf'], a['hit']), AN.band_table(b['conf'], b['hit'])
        cmp_[nm] = dict(picks_equal=bool(np.array_equal(a['pick'], b['pick'])), hits_equal=bool(np.array_equal(a['hit'], b['hit'])),
                        top1=[int(a['hit'].sum()), int(b['hit'].sum()), len(a['hit'])],
                        conf_max_abs_diff=float(np.abs(a['conf'] - b['conf']).max()),
                        conf_bit_equal=bool(np.array_equal(a['conf'], b['conf'])),
                        weights_max_rel_diff=float(np.max(np.abs(a['w'] - b['w'])/np.maximum(np.abs(b['w']), 1e-300))),
                        band_tables_equal=[(x['n'], x['correct']) for x in bt_a] == [(x['n'], x['correct']) for x in bt_b],
                        thresholds=[AN.band_threshold(bt_a), AN.band_threshold(bt_b)],
                        td_accept_0p7=[int((a['ctd'] >= 0.7).sum()), int((b['ctd'] >= 0.7).sum()), len(a['ctd'])],
                        td_conf_max_abs_diff=float(np.abs(a['ctd'] - b['ctd']).max()))
    a = res['k256_pass_omp1']['A']
    cmp_['A_vs_rerank_cv_v3_dev1246'] = dict(hit_equal=bool(np.array_equal(a['hit'].astype(int), np.array(ref['hit']))),
                                             conf_bit_equal=bool(np.array_equal(a['conf'], np.array(ref['conf']))),
                                             conf_max_abs_diff=float(np.abs(a['conf'] - np.array(ref['conf'])).max()))
    out['refits'] = cmp_
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
