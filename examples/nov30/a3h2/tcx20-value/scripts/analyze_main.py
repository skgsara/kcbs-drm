"""Step 3 (Q1-Q3): equivalent i.i.d. frame erasure per condition, paired bootstrap intervals, decisions D1-D3, D5.

    python3 work/a3h2/tcx20-value/scripts/analyze_main.py --split tuning|eval [--boot 2000]

A1's mapping (mean calibration curve over A1's 3 seeds, monotone envelope, linear interpolation, '> 75%' beyond).
Primary metric LSD below 8 kHz; ESR and LSD above 8 kHz secondary.  Intervals as work/a3h/a1-value/analyze.py:
per source, 95% percentile bootstrap resampling 1.2 s blocks of 60 output frames, the condition's draws and the
calibration seeds; differences paired.  Pooled (evaluation split only): median over sources, hierarchical bootstrap
of the mean over sources.  Writes results/main_<split>.json.
"""
import argparse
import json

from common import CACHE, RESULTS, ROOT, TUNING, EVAL, A1_SET, steady, jdump
import numpy as np
from run import SINGLE, MULTI

PS = list(steady.ERASURE)
CONDS = SINGLE + MULTI
METRICS = ('lsd_lo', 'esr_db', 'lsd_hi')
BIG = 1e3
EXACT_OF = {   # fill -> exact counterpart
    'tcx_j10gate': 'tcx_exact_conceal', 'tcx_j10rand': 'tcx_exact_conceal', 'tcx_j9j10gate': 'tcx_exact_conceal',
    'tcx_j9j10rand': 'tcx_exact_conceal', 'r1_tcx_j10gate': 'r1_tcx_exact_conceal',
    'r1_tcx_j9j10gate': 'r1_tcx_exact_conceal', 'tcx_role_k5_j10gate': 'tcx_role_k5',
    'tcx_role_k5_j10rand': 'tcx_role_k5', 'tcx_role_k5_j9j10gate': 'tcx_role_k5',
    'r1_tcx_role_k5_j10gate': 'r1_tcx_role_k5', 'r1_tcx_role_k5_j9j10gate': 'r1_tcx_role_k5',
    'clean_tcx_j10gate': 'all_exact'}
DIFFS = {f'gain_{c}': ('conceal', c) for c in CONDS if c not in ('conceal',)}
DIFFS.update({f'cost_{f}': (f, x) for f, x in EXACT_OF.items()})
DIFFS.update({'whole_role_bonus_tcx_k5': ('tcx_k5_conceal', 'tcx_role_k5'),
              'whole_role_bonus_r1_k5': ('r1_tcx_k5_conceal', 'r1_tcx_role_k5'),
              'hq_on_top_of_tcx': ('tcx_exact_conceal', 'tcx_hq_exact_conceal'),
              'hq_whole_role_on_top_of_tcx_whole_role': ('tcx_role_k5', 'tcxhq_role_k5'),
              'eligibility_loss_tcx': ('tcx_k5_conceal', 'tcx_exact_conceal')})


def fmt(x):
    return None if x is None else ('>75' if not np.isfinite(x) or x >= BIG / 2 else round(float(x), 2))


def ci(arr):
    a = np.where(np.isfinite(arr), arr, BIG)
    lo, hi = np.percentile(a, [2.5, 97.5])
    return [fmt(lo), fmt(hi)]


def dci(arr):
    a = arr[np.isfinite(arr)]
    if len(a) < 0.95 * len(arr):
        return dict(ci=None, finite_share=float(len(a) / len(arr)))
    lo, hi = np.percentile(a, [2.5, 97.5])
    return dict(ci=[round(float(lo), 2), round(float(hi), 2)], finite_share=float(len(a) / len(arr)))


def eqm(v, curve):
    yy = np.maximum.accumulate(np.asarray(curve, float))
    out = np.interp(v, yy, PS)
    return np.where(np.asarray(v) <= yy[-1], out, np.inf)


def analyze_source(name, rows, Z, rng, boot):
    rs = [r for r in rows if r['source'] == name]
    fr = Z[f'{name}|fr'].astype(np.float64)
    act = Z[f'{name}|active']
    blk = np.arange(len(fr)) // 60
    nb = blk.max() + 1
    A = np.bincount(blk, weights=act.astype(float), minlength=nb)
    FR = np.bincount(blk, weights=fr, minlength=nb)
    C = rng.multinomial(nb, np.full(nb, 1 / nb), size=boot).astype(float)

    def rep(key):
        o = {}
        for m in ('lsd_lo', 'lsd_hi'):
            x = Z[f'{key}|{m}'].astype(np.float64)
            o[m] = (C @ np.bincount(blk, weights=np.where(act, x, 0.0), minlength=nb)) / (C @ A)
        fe = np.bincount(blk, weights=Z[f'{key}|fe'].astype(np.float64), minlength=nb)
        o['esr_db'] = 10 * np.log10(((C @ fe) + 1e-3) / ((C @ FR) + 1e-3))
        return o

    res = dict(calibration={}, conditions={}, differences={})
    curve = {m: np.array([np.mean([r[m] for r in rs if r['strategy'] == f'erasure_{p}' and r['draw'] in (0, 1, 2)])
                          for p in PS]) for m in METRICS}
    res['calibration'] = {m: dict(curve=[round(float(v), 4) for v in curve[m]], monotone=bool(np.all(np.diff(curve[m]) > 0)))
                          for m in METRICS}
    calrep = {}
    for p in PS:
        bl = [rep(f'{name}|erasure_{p}|{s}') for s in (0, 1, 2)]
        pick = rng.integers(0, 3, (boot, 3))
        calrep[p] = {m: np.stack([b[m] for b in bl], 1)[np.arange(boot)[:, None], pick].mean(1) for m in METRICS}
    eq_rep = {}
    for cond in CONDS:
        crs = sorted([r for r in rs if r['strategy'] == cond], key=lambda r: r['draw'])
        pt = {m: float(np.mean([r[m] for r in crs])) for m in METRICS}
        ent = dict(draws=len(crs), metric_mean=pt,
                   info={k: crs[0].get(k) for k in ('exact_hidden', 'exact_hidden_tcx', 'erased', 'j9_modified',
                                                    'j10_modified', 'j10_modified_tcx')},
                   bit_identical=[r['bit_identical_to_ref'] for r in crs])
        ident = all(ent['bit_identical'])
        ent['eq'] = {m: (0.0 if ident else fmt(eqm(pt[m], curve[m]))) for m in METRICS}
        bl = [rep(f"{name}|{cond}|{r['draw']}") for r in crs]
        pick = rng.integers(0, len(crs), (boot, len(crs)))
        eq_rep[cond] = {}
        for m in METRICS:
            v = np.stack([b[m] for b in bl], 1)[np.arange(boot)[:, None], pick].mean(1)
            e = np.array([eqm(v[i], [calrep[p][m][i] for p in PS]) for i in range(boot)], float)
            eq_rep[cond][m] = np.zeros(boot) if ident else e
        ent['ci95'] = {m: ci(eq_rep[cond][m]) for m in METRICS}
        res['conditions'][cond] = ent
    for dn, (x, y) in DIFFS.items():
        d = {}
        for m in METRICS:
            px, py = res['conditions'][x]['eq'][m], res['conditions'][y]['eq'][m]
            fin = px not in (None, '>75') and py not in (None, '>75')
            d[m] = dict(point=round(px - py, 2) if fin else None, **dci(eq_rep[x][m] - eq_rep[y][m]))
        res['differences'][dn] = d
    # cost shares: (eq(F) - eq(X)) / (eq(conceal) - eq(X))
    res['cost_share'] = {}
    for f, x in EXACT_OF.items():
        if x == 'all_exact':
            continue
        out = {}
        for m in METRICS:
            pf, px, pc = (res['conditions'][k]['eq'][m] for k in (f, x, 'conceal'))
            if any(v in (None, '>75') for v in (pf, px, pc)) or pc - px <= 0:
                out[m] = dict(point=None)
                continue
            num = eq_rep[f][m] - eq_rep[x][m]
            den = eq_rep['conceal'][m] - eq_rep[x][m]
            ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
            r = num[ok] / den[ok]
            out[m] = dict(point=round((pf - px) / (pc - px), 4),
                          ci=[round(float(v), 4) for v in np.percentile(r, [2.5, 97.5])] if ok.mean() > 0.95 else None)
        res['cost_share'][f] = out
    return res, eq_rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['tuning', 'eval'], required=True)
    ap.add_argument('--boot', type=int, default=2000)
    a = ap.parse_args()
    srcs = [n for _, n in (TUNING if a.split == 'tuning' else EVAL)]
    rows = json.loads((RESULTS / f'rows_main_{a.split}.json').read_text())['rows']
    plan = json.loads((RESULTS / f'plan_{a.split}.json').read_text())['sources']
    rng = np.random.default_rng(20261201)
    out = dict(study='a3h2-tcx20-value main', split=a.split, boot=a.boot,
               label='development measurement under A1 steady-state harness; ORACLE exact bytes on committed frames',
               metric_primary='equivalent i.i.d. frame erasure on LSD below 8 kHz', per_source={}, controls={})
    store = {}
    for name in srcs:
        Z = dict(np.load(CACHE / f'pf_main_{name}.npz'))
        res, eq_rep = analyze_source(name, rows, Z, rng, a.boot)
        p = plan[name]
        res['shares'] = {k: p[k] for k in ('hidden_frames', 'hidden_tcx', 'hidden_tcx_share', 'hidden_hq', 'hidden_hq_share',
                                           'tcx_eligible_role_groups', 'hq_eligible_role_groups', 'hidden_role_groups',
                                           'tcx_frames_in_tcx_eligible_roles', 'hidden_frames_in_tcx_eligible_roles',
                                           'lsb_reaches_j10_share_all_roles', 'j10gate_changes_absx_share_roles012',
                                           'gate_pinned_d0', 'gate_class')}
        out['per_source'][name] = res
        store[name] = eq_rep
        print(name, 'tcx share %.3f' % p['hidden_tcx_share'],
              {c: res['conditions'][c]['eq']['lsd_lo'] for c in ('conceal', 'tcx_exact_conceal', 'tcx_j10gate',
                                                                 'tcx_j9j10gate', 'tcx_role_k5', 'tcxhq_role_k5')}, flush=True)
    # controls
    out['controls']['all_exact_bit_identical'] = {s: out['per_source'][s]['conditions']['all_exact']['bit_identical'][0] for s in srcs}
    a1 = json.loads((ROOT / 'examples/nov30/byte-sensitivity/steady.json').read_text())['rows']
    a1i = {(r['source'], r['strategy'], r['draw']): r for r in a1}
    diffs = [max(abs(r[m] - a1i[(r['source'], r['strategy'], r['draw'])][m]) for m in ('esr_db', 'lsd_lo', 'lsd_hi', 'segsnr'))
             for r in rows if (r['source'], r['strategy'], r['draw']) in a1i]
    out['controls']['reproduces_A1_steady_rows'] = dict(rows_compared=len(diffs), identical=int(sum(d == 0 for d in diffs)),
                                                        max_abs_diff=float(max(diffs)) if diffs else None)
    out['controls']['calibration_monotone'] = {s: {m: out['per_source'][s]['calibration'][m]['monotone'] for m in METRICS}
                                               for s in srcs}
    # pooled + decisions (evaluation split)
    pooled = {}
    for dn, (x, y) in DIFFS.items():
        pooled[dn] = {}
        for m in METRICS:
            pts = [out['per_source'][s]['differences'][dn][m]['point'] for s in srcs]
            fin = [p for p in pts if p is not None]
            hb = []
            for i in range(a.boot):
                pick = rng.integers(0, len(srcs), len(srcs))
                hb.append(np.mean([store[srcs[k]][x][m][i] - store[srcs[k]][y][m][i] for k in pick]))
            pooled[dn][m] = dict(per_source=dict(zip(srcs, pts)),
                                 median=None if len(fin) < len(pts) else round(float(np.median(fin)), 2),
                                 mean=None if len(fin) < len(pts) else round(float(np.mean(fin)), 2),
                                 mean_hier_ci95=dci(np.array(hb)),
                                 ci_above_zero=sum(1 for s in srcs if (out['per_source'][s]['differences'][dn][m]['ci'] or [0, 0])[0] > 0),
                                 ci_below_zero=sum(1 for s in srcs if (out['per_source'][s]['differences'][dn][m]['ci'] or [0, 0])[1] < 0))
    out['pooled_differences'] = pooled
    out['pooled_conditions'] = {c: {m: dict(per_source={s: out['per_source'][s]['conditions'][c]['eq'][m] for s in srcs},
                                            median=fmt(np.median([BIG if v == '>75' else v for v in
                                                                  [out['per_source'][s]['conditions'][c]['eq'][m] for s in srcs]])))
                                    for m in METRICS} for c in CONDS}
    out['cost_share_median'] = {f: {m: (None if any(out['per_source'][s]['cost_share'][f][m]['point'] is None for s in srcs)
                                        else round(float(np.median([out['per_source'][s]['cost_share'][f][m]['point'] for s in srcs])), 4))
                                    for m in METRICS} for f in EXACT_OF if f != 'clean_tcx_j10gate'}
    nsrc = len(srcs)
    need = 7 if a.split == 'eval' else 1
    dec = {}
    for c in ('tcx_exact_conceal', 'tcx_k5_conceal', 'r1_tcx_exact_conceal', 'r1_tcx_k5_conceal', 'tcx_role_k5',
              'r1_tcx_role_k5', 'tcx_hq_exact_conceal', 'tcxhq_role_k5'):
        dec[f'D1_{c}'] = dict(ci_above_zero=pooled[f'gain_{c}']['lsd_lo']['ci_above_zero'], of=nsrc,
                              value=pooled[f'gain_{c}']['lsd_lo']['ci_above_zero'] >= need)
    for f, x in EXACT_OF.items():
        if x == 'all_exact':
            continue
        share = out['cost_share_median'][f]['lsd_lo']
        gpos = pooled[f'gain_{f}']['lsd_lo']['ci_above_zero']
        verdict = ('cheap' if share is not None and share <= 0.10 and gpos >= need else
                   'costly but positive' if share is not None and gpos >= need else 'not acceptable')
        dec[f'D2_{f}'] = dict(median_cost_share_lsd_lo=share, fill_gain_ci_above_zero=gpos, of=nsrc, verdict=verdict)
    line = {}
    for c in CONDS:
        for s in srcs:
            e = out['per_source'][s]['conditions'][c]
            hits = [m for m in ('lsd_lo', 'esr_db') if e['eq'][m] not in (None, '>75') and e['eq'][m] < 25]
            rob = [m for m in ('lsd_lo', 'esr_db') if e['ci95'][m][1] not in (None, '>75') and e['ci95'][m][1] < 25]
            if hits and c not in ('all_exact', 'clean_tcx_j10gate'):
                line.setdefault(c, {})[s] = dict(reaches_on=hits, robust_on=rob,
                                                 eq_lsd_lo=e['eq']['lsd_lo'], ci_lsd_lo=e['ci95']['lsd_lo'],
                                                 eq_esr=e['eq']['esr_db'], ci_esr=e['ci95']['esr_db'])
    dec['D3_25pct_line'] = line
    tg, hg, both = (pooled[k]['lsd_lo'] for k in ('gain_tcx_exact_conceal', 'gain_hq_exact_conceal', 'gain_tcx_hq_exact_conceal'))
    dec['D5_additivity'] = {s: dict(tcx=tg['per_source'][s], hq=hg['per_source'][s], sum=None if None in (tg['per_source'][s], hg['per_source'][s]) else round(tg['per_source'][s] + hg['per_source'][s], 2),
                                    joint=both['per_source'][s]) for s in srcs}
    out['decisions'] = dec
    out['a1_context_eq_lsd_lo'] = {s: {r['strategy']: fmt(r['eq_erasure_lsd_lo']) for r in a1 if r['source'] == s and r['draw'] == 0
                                       and r['strategy'] in ('conceal', 'r1_exact', 'r12_exact', 'prefix_8', 'prefix_9')}
                                   for s in srcs if s in A1_SET}
    jdump(out, RESULTS / f'main_{a.split}.json')
    print(json.dumps(out['controls'], indent=1))
    print(json.dumps(dec, indent=1)[:6000])


if __name__ == '__main__':
    main()
