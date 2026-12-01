"""Step 3 of the A3.H value study: equivalent i.i.d. frame erasure per condition, bootstrap intervals, controls.

    python3 work/a3h/a1-value/analyze.py [--boot 2000]

Equivalent erasure uses A1's mapping exactly (steady.equivalent_erasure): mean calibration curve over seeds per
erasure level, monotone envelope (maximum.accumulate), linear interpolation, '> 75 %' (inf) beyond the last level.
Primary metric: LSD below 8 kHz (A1's music metric); LSD above 8 kHz and ESR are secondary.
Primary calibration: A1's own three seeds (draws 0-2, A1's RNG); the 10-seed curve is a sensitivity check.

Intervals: per source, 95 % percentile bootstrap that resamples (i) 1.2 s blocks of 60 output frames (content),
(ii) the random draws of a condition (mask values), (iii) the calibration seeds; differences are paired (same
resample for both conditions).  Pooled: median over the five sources (as A1 reports) with its range, and a
hierarchical bootstrap (sources, then blocks) of the mean over sources.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = importlib.util.spec_from_file_location('a1_steady', ROOT / 'examples/nov30/byte-sensitivity/steady.py')
steady = importlib.util.module_from_spec(spec)
spec.loader.exec_module(steady)

MUSIC = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore']
PS = list(steady.ERASURE)
PRIMARY = ['conceal', 'r1_donor', 'hq_exact', 'hq_fg_wrong', 'hq_j10_random', 'all_exact']
SECONDARY = ['hq_fg_low3', 'hq_exact_conceal', 'hq_exact_k5', 'hq_role_k5', 'hq_role_k5_fg',
             'clean_bg_fg_wrong', 'clean_bg_j10_random']
CONDS = PRIMARY + SECONDARY
DIFFS = {  # name: (a, b) -> eq(a) - eq(b)
    'gain_hq_exact_vs_no_recovery': ('r1_donor', 'hq_exact'),
    'gain_hq_exact_vs_conceal': ('conceal', 'hq_exact'),
    'cost_fine_gain_wrong': ('hq_fg_wrong', 'hq_exact'),
    'cost_j10_random': ('hq_j10_random', 'hq_exact'),
    'cost_fine_gain_low3': ('hq_fg_low3', 'hq_exact'),
    'gain_hq_fg_wrong_vs_no_recovery': ('r1_donor', 'hq_fg_wrong'),
    'gain_hq_j10_random_vs_no_recovery': ('r1_donor', 'hq_j10_random'),
    'gain_hq_exact_conceal_vs_conceal': ('conceal', 'hq_exact_conceal'),
    'gain_hq_exact_k5_vs_no_recovery': ('r1_donor', 'hq_exact_k5'),
    'gain_hq_role_k5_vs_no_recovery': ('r1_donor', 'hq_role_k5'),
    'cost_fine_gain_wrong_role_k5': ('hq_role_k5_fg', 'hq_role_k5'),
    'r1_donor_minus_conceal': ('r1_donor', 'conceal'),
    'hq_exact_donor_minus_conceal_fill': ('hq_exact', 'hq_exact_conceal'),
    'whole_role_bonus_k5': ('hq_exact_k5', 'hq_role_k5'),
    'cost_fine_gain_wrong_clean_bg': ('clean_bg_fg_wrong', 'all_exact'),
    'cost_j10_random_clean_bg': ('clean_bg_j10_random', 'all_exact'),
}
METRICS = ('lsd_lo', 'lsd_hi', 'esr_db')
BIG = 1e3   # stands for "> 75 %" inside the bootstrap


def eq_map(v, curve):
    yy = np.maximum.accumulate(np.asarray(curve, float))
    v = np.asarray(v, float)
    out = np.interp(v, yy, PS)
    return np.where(v <= yy[-1], out, np.inf)


def fmt(x):
    return None if x is None else ('>75' if not np.isfinite(x) or x >= BIG / 2 else round(float(x), 2))


def ci(arr):
    a = np.where(np.isfinite(arr), arr, BIG)
    lo, hi = np.percentile(a, [2.5, 97.5])
    return [fmt(lo), fmt(hi)]


def dci(arr):
    """CI of a difference; NaN (inf - inf) or +-inf mapped to None-safe strings."""
    a = arr[np.isfinite(arr)]
    if len(a) < 0.95 * len(arr):
        return dict(ci=None, finite_share=float(len(a) / len(arr)))
    lo, hi = np.percentile(a, [2.5, 97.5])
    return dict(ci=[round(float(lo), 2), round(float(hi), 2)], finite_share=float(len(a) / len(arr)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--boot', type=int, default=2000)
    a = ap.parse_args()
    R = json.loads((HERE / 'results/rows.json').read_text())
    rows = R['rows']
    Z = dict(np.load(HERE / 'results/perframe.npz'))
    if (HERE / 'results/rows_extra.json').exists():
        rows += json.loads((HERE / 'results/rows_extra.json').read_text())['rows']
        Z.update({k: v for k, v in np.load(HERE / 'results/perframe_extra.npz').items() if not k.endswith(('|fr', '|active'))})
    plan = json.loads((HERE / 'plan.json').read_text())
    a1 = json.loads((ROOT / 'examples/nov30/byte-sensitivity/steady.json').read_text())['rows']
    out = dict(study='a3h-a1-value', label='development measurement under A1 steady-state harness; NOT a registered A1 re-run',
               boot=a.boot, metric_primary='eq_erasure_lsd_lo (A1 music metric)', controls={}, per_source={}, pooled={})

    # ---------------- controls
    ae = {r['source']: r['bit_identical_to_clean'] for r in rows if r['strategy'] == 'all_exact'}
    out['controls']['all_exact_bit_identical'] = dict(passed=sum(ae.values()), of=len(ae), per_source=ae)
    # reproduction of A1's steady.json rows (same code, same seeds)
    a1i = {(r['source'], r['strategy'], r['draw']): r for r in a1}
    diffs, n = [], 0
    for r in rows:
        k = (r['source'], r['strategy'], r['draw'])
        if k in a1i:
            n += 1
            diffs.append(max(abs(r[m] - a1i[k][m]) for m in ('esr_db', 'lsd_lo', 'lsd_hi', 'segsnr')))
    out['controls']['reproduces_A1_steady_rows'] = dict(rows_compared=n, max_abs_diff=float(max(diffs)),
                                                        identical=int(sum(d == 0 for d in diffs)))
    # per-frame aggregation reproduces A1's metric
    agg = []
    for r in rows:
        key = f"{r['source']}|{r['strategy']}|{r['draw']}"
        act = Z[f"{r['source']}|active"]
        agg.append(abs(float(Z[f'{key}|lsd_lo'][act].mean()) - r['lsd_lo']))
    out['controls']['perframe_aggregate_vs_A1_metric_max_abs_diff_lsd_lo'] = float(max(agg))

    rng = np.random.default_rng(20261130)
    boot_store = {}
    for name in MUSIC:
        rs = [r for r in rows if r['source'] == name]
        fr = Z[f'{name}|fr'].astype(np.float64)
        act = Z[f'{name}|active']
        nfr = len(fr)
        blk = np.arange(nfr) // 60
        nb = blk.max() + 1
        A = np.bincount(blk, weights=act.astype(float), minlength=nb)
        FR = np.bincount(blk, weights=fr, minlength=nb)

        def block_sums(key):
            v = {}
            for m in ('lsd_lo', 'lsd_hi'):
                x = Z[f'{key}|{m}'].astype(np.float64)
                v[m] = np.bincount(blk, weights=np.where(act, x, 0.0), minlength=nb)
            v['fe'] = np.bincount(blk, weights=Z[f'{key}|fe'].astype(np.float64), minlength=nb)
            return v

        C = rng.multinomial(nb, np.full(nb, 1 / nb), size=a.boot).astype(float)      # (B, nb) block counts

        def rep_metric(bs):
            """(B,) per metric for one decode under the block resample."""
            o = {m: (C @ bs[m]) / (C @ A) for m in ('lsd_lo', 'lsd_hi')}
            o['esr_db'] = 10 * np.log10(((C @ bs['fe']) + 1e-3) / ((C @ FR) + 1e-3))
            return o

        # calibration: seeds available
        cal = {}
        for p in PS:
            seeds = sorted(r['draw'] for r in rs if r['strategy'] == f'erasure_{p}')
            cal[p] = seeds
        res = dict(calibration={}, conditions={}, differences={})
        curves = {}
        for tag, seedset in (('a1_3seeds', [0, 1, 2]), ('10seeds', cal[PS[0]])):
            mono = {}
            pt_curve = {}
            for m in METRICS:
                c = np.array([np.mean([r[m] for r in rs if r['strategy'] == f'erasure_{p}' and r['draw'] in seedset])
                              for p in PS])
                pt_curve[m] = c
                mono[m] = bool(np.all(np.diff(c) > 0))
            curves[tag] = pt_curve
            res['calibration'][tag] = dict(seeds=seedset, monotone=mono,
                                           curve={m: [round(float(v), 4) for v in pt_curve[m]] for m in METRICS})
        # bootstrap calibration curves (resample seeds within the primary seed set)
        calrep = {}
        for p in PS:
            bs_list = [rep_metric(block_sums(f'{name}|erasure_{p}|{s}')) for s in (0, 1, 2)]
            pick = rng.integers(0, 3, (a.boot, 3))
            calrep[p] = {m: np.stack([b[m] for b in bs_list], 1)[np.arange(a.boot)[:, None], pick].mean(1) for m in METRICS}
        eq_rep = {}
        for cond in CONDS:
            crs = sorted([r for r in rs if r['strategy'] == cond], key=lambda r: r['draw'])
            draws = [r['draw'] for r in crs]
            pt = {m: float(np.mean([r[m] for r in crs])) for m in METRICS}
            ent = dict(draws=len(crs), metric_mean=pt, info={k: crs[0].get(k) for k in
                                                             ('exact_hidden', 'donor', 'erased', 'j10_modified')})
            for tag in ('a1_3seeds', '10seeds'):
                ent[f'eq_{tag}'] = {m: fmt(eq_map(pt[m], curves[tag][m])) for m in METRICS}
            ent['eq_per_draw_a1_3seeds_lsd_lo'] = [fmt(eq_map(r['lsd_lo'], curves['a1_3seeds']['lsd_lo'])) for r in crs]
            # bootstrap
            bs_list = [rep_metric(block_sums(f'{name}|{cond}|{d}')) for d in draws]
            pick = rng.integers(0, len(draws), (a.boot, len(draws)))
            eq_rep[cond] = {}
            for m in METRICS:
                v = np.stack([b[m] for b in bs_list], 1)[np.arange(a.boot)[:, None], pick].mean(1)
                e = np.empty(a.boot)
                for i in range(a.boot):
                    e[i] = eq_map(v[i], [calrep[p][m][i] for p in PS])
                eq_rep[cond][m] = e
                if cond == 'all_exact':
                    eq_rep[cond][m] = np.zeros(a.boot) if m != 'esr_db' else e
            ent['ci95_a1_3seeds'] = {m: ci(eq_rep[cond][m]) for m in METRICS}
            res['conditions'][cond] = ent
        for dn, (x, y) in DIFFS.items():
            d = {}
            for m in METRICS:
                px = eq_map(res['conditions'][x]['metric_mean'][m], curves['a1_3seeds'][m])
                py = eq_map(res['conditions'][y]['metric_mean'][m], curves['a1_3seeds'][m])
                diff = eq_rep[x][m] - eq_rep[y][m]
                d[m] = dict(point=None if not (np.isfinite(px) and np.isfinite(py)) else round(float(px - py), 2),
                            **dci(diff),
                            raw_metric_diff=round(res['conditions'][x]['metric_mean'][m] -
                                                  res['conditions'][y]['metric_mean'][m], 4))
            res['differences'][dn] = d
        boot_store[name] = eq_rep
        ps = plan['sources'][name]
        res['hq_share'] = dict(hidden_hq_share=ps['hidden_hq_share'], hidden_hq_frames=ps['hidden_hq_lr_frames'],
                               hidden_frames=ps['hidden_role_frames'], all_frames_hq_share=ps['all_frames_hq_share'],
                               role_groups_eligible_k5={r: ps['role_groups_eligible_k5'][r] for r in ('1', '2', '3')},
                               role_groups_hidden=ps['role_groups_hidden'],
                               groups=ps['groups'],
                               groups_all_three_hidden_roles_eligible_k5=ps['groups_all_three_hidden_roles_eligible_k5'])
        out['per_source'][name] = res
        print(name, 'hq share %.3f' % ps['hidden_hq_share'],
              {c: res['conditions'][c]['eq_a1_3seeds']['lsd_lo'] for c in CONDS},
              {k: res['differences'][k]['lsd_lo']['point'] for k in ('gain_hq_exact_vs_no_recovery', 'cost_fine_gain_wrong',
                                                                     'cost_j10_random')}, flush=True)

    # ---------------- pooled
    for cond in CONDS:
        out['pooled'][cond] = {}
        for m in METRICS:
            pts = [out['per_source'][s]['conditions'][cond]['eq_a1_3seeds'][m] for s in MUSIC]
            num = [BIG if p == '>75' else p for p in pts]
            med = float(np.median(num))
            out['pooled'][cond][m] = dict(median_over_sources=fmt(med), per_source=dict(zip(MUSIC, pts)),
                                          range=[fmt(min(num)), fmt(max(num))])
    out['pooled_differences'] = {}
    for dn, (x, y) in DIFFS.items():
        out['pooled_differences'][dn] = {}
        for m in METRICS:
            pts = [out['per_source'][s]['differences'][dn][m]['point'] for s in MUSIC]
            fin = [p for p in pts if p is not None]
            # hierarchical bootstrap of the mean over sources
            hb = []
            for i in range(a.boot):
                pick = rng.integers(0, len(MUSIC), len(MUSIC))
                vals = [boot_store[MUSIC[k]][x][m][i] - boot_store[MUSIC[k]][y][m][i] for k in pick]
                hb.append(np.mean(vals))
            hb = np.array(hb)
            ent = dict(per_source=dict(zip(MUSIC, pts)),
                       median_over_sources=None if len(fin) < len(pts) else round(float(np.median(fin)), 2),
                       mean_over_sources=None if len(fin) < len(pts) else round(float(np.mean(fin)), 2),
                       mean_hier_ci95=dci(hb),
                       sources_ci_excludes_zero_positive=sum(
                           1 for s in MUSIC if (out['per_source'][s]['differences'][dn][m]['ci'] or [0, 0])[0] > 0),
                       sources_ci_excludes_zero_negative=sum(
                           1 for s in MUSIC if (out['per_source'][s]['differences'][dn][m]['ci'] or [0, 0])[1] < 0))
            out['pooled_differences'][dn][m] = ent
    # HQ share vs census
    shares = {s: out['per_source'][s]['hq_share']['hidden_hq_share'] for s in MUSIC}
    gains = {s: out['per_source'][s]['differences']['gain_hq_exact_vs_no_recovery']['lsd_lo']['point'] for s in MUSIC}
    out['hq_share_vs_census'] = dict(
        these_sources_hidden_hq_share=shares, pooled_hidden_hq_share=plan['totals']['hidden_hq_share_pooled'],
        pooled_all_frames_hq_share=plan['totals']['all_frames_hq_share_pooled'],
        census=dict(hq_F8_FB_share_of_frames_pooled=22.52, hq_F8_share=21.93, per_session_hq_share_range=[0.3, 80.7],
                    hq_only_k5_groups_pooled_pct=26.07, hq_only_k5_per_session_range_pct=[0, 87],
                    per_role_k5_pct=27.3, source='work/handoff-check/census/summary.json and README.md'),
        gain_per_10pt_hq_share={s: None if gains[s] is None else round(gains[s] / (100 * shares[s]) * 10, 2) for s in MUSIC},
        a1_pool_note='A1 protocol: eval pool (speech + music) is 10% HQ')
    # A1 context rows (oracle role-level strategies, from A1's own receipt)
    ctx = {}
    for s in MUSIC:
        ctx[s] = {r['strategy']: fmt(r['eq_erasure_lsd_lo']) for r in a1 if r['source'] == s and r['draw'] == 0
                  and r['strategy'] in ('conceal', 'r1_donor', 'r1_exact', 'r12_exact', 'prefix_9')}
    out['a1_context_eq_lsd_lo'] = ctx
    (HERE / 'results.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out['controls'], indent=1))
    for dn in ('gain_hq_exact_vs_no_recovery', 'cost_fine_gain_wrong', 'cost_j10_random', 'cost_fine_gain_low3',
               'cost_fine_gain_wrong_clean_bg', 'cost_j10_random_clean_bg',
               'gain_hq_role_k5_vs_no_recovery', 'gain_hq_exact_k5_vs_no_recovery'):
        print(dn, json.dumps(out['pooled_differences'][dn]['lsd_lo']))


if __name__ == '__main__':
    main()
