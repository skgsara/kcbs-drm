"""Step 3 (Q4): role-0 j10 / j9 damage against the exact decode, in equivalent erased share of role-0 TCX20 frames.

    python3 work/a3h2/tcx20-value/scripts/analyze_q4.py --split tuning|eval|bcast [--boot 2000]
    python3 work/a3h2/tcx20-value/scripts/analyze_q4.py --summary

Per stream: damage of each arm = metric of the arm's decode against the E decode (role 0 exact, roles 1-3 erased):
LSD below 8 kHz over E-active windows (primary) and ESR.  EQ-T = equivalent erased share (%) of role-0 TCX20 frames,
read off the stream's own C_q curve (q = 0: E itself; monotone envelope; linear interpolation; '>100' beyond 100%).
Bootstrap: blocks of 60 frames, the arm's draws and the calibration seeds (2,000 replicates).
Per-frame stratification for J10g: damage of a role-0 TCX20 frame = mean LSD lo over windows k..k+3 (E-active only),
split by whether the drawn j10 changes |x| and whether the escape-LSB region reaches j10; C_100 gives the scale.
--summary combines q4_eval/q4_bcast/q4_tuning with main_eval/plan_eval into results/j10_broadcast.json (D4a, D4b, part b).
"""
import argparse
import json

from common import CACHE, RESULTS, TUNING, EVAL, jdump
import numpy as np
from run import BCAST, Q4_MULTI

QS = [0, 2, 5, 10, 25, 50, 100]
METRICS = ('lsd_lo', 'esr_db')
ARMS = list(Q4_MULTI)
BIG = 1e3


def fmtq(x):
    return '>100' if not np.isfinite(x) or x >= BIG / 2 else round(float(x), 2)


def eqq(v, curve):
    yy = np.maximum.accumulate(np.asarray(curve, float))
    out = np.interp(v, yy, QS)
    return np.where(np.asarray(v) <= yy[-1], out, np.inf)


def analyze_stream(sid, rows, rng, boot):
    rs = [r for r in rows if r['source'] == sid]
    Z = dict(np.load(CACHE / f'pf_q4_{sid}.npz'))
    if sid in BCAST:
        P = dict(np.load(CACHE / f'bcast_{sid}.npz'))
    else:
        P = dict(np.load(CACHE / f'plan_{sid}.npz'))
    fr = Z[f'{sid}|fr'].astype(np.float64)
    act = Z[f'{sid}|active']
    blk = np.arange(len(fr)) // 60
    nb = blk.max() + 1
    A = np.bincount(blk, weights=act.astype(float), minlength=nb)
    FR = np.bincount(blk, weights=fr, minlength=nb)
    C = rng.multinomial(nb, np.full(nb, 1 / nb), size=boot).astype(float)

    def rep(key):
        x = Z[f'{key}|lsd_lo'].astype(np.float64)
        o = dict(lsd_lo=(C @ np.bincount(blk, weights=np.where(act, x, 0.0), minlength=nb)) / (C @ A))
        fe = np.bincount(blk, weights=Z[f'{key}|fe'].astype(np.float64), minlength=nb)
        o['esr_db'] = 10 * np.log10(((C @ fe) + 1e-3) / ((C @ FR) + 1e-3))
        return o

    def mean_metric(cond):
        crs = [r for r in rs if r['strategy'] == cond]
        return {m: float(np.mean([r[m] for r in crs])) for m in METRICS}, sorted(r['draw'] for r in crs)

    curve = {m: [] for m in METRICS}
    calrep = {}
    for q in QS:
        cond = 'E' if q == 0 else f'C_{q}'
        mm, draws = mean_metric(cond)
        for m in METRICS:
            curve[m].append(mm[m])
        bl = [rep(f'{sid}|{cond}|{s}') for s in draws]
        pick = rng.integers(0, len(draws), (boot, len(draws)))
        calrep[q] = {m: np.stack([b[m] for b in bl], 1)[np.arange(boot)[:, None], pick].mean(1) for m in METRICS}
    res = dict(calibration={m: [round(v, 4) for v in curve[m]] for m in METRICS},
               calibration_monotone={m: bool(np.all(np.diff(curve[m]) > 0)) for m in METRICS}, arms={})
    eq_rep = {}
    for arm in ARMS:
        mm, draws = mean_metric(arm)
        bl = [rep(f'{sid}|{arm}|{d}') for d in draws]
        pick = rng.integers(0, len(draws), (boot, len(draws)))
        ent = dict(draws=len(draws), damage=mm, eq_t={}, eq_t_ci95={}, damage_ci95={})
        eq_rep[arm] = {}
        for m in METRICS:
            v = np.stack([b[m] for b in bl], 1)[np.arange(boot)[:, None], pick].mean(1)
            e = np.array([eqq(v[i], [calrep[q][m][i] for q in QS]) for i in range(boot)], float)
            eq_rep[arm][m] = e
            ent['eq_t'][m] = fmtq(eqq(mm[m], curve[m]))
            ee = np.where(np.isfinite(e), e, BIG)
            ent['eq_t_ci95'][m] = [fmtq(x) for x in np.percentile(ee, [2.5, 97.5])]
            ent['damage_ci95'][m] = [round(float(x), 4) for x in np.percentile(v, [2.5, 97.5])]
        ent['eq_t_per_draw_lsd_lo'] = [fmtq(eqq(r['lsd_lo'], curve['lsd_lo'])) for r in
                                       sorted([r for r in rs if r['strategy'] == arm], key=lambda r: r['draw'])]
        res['arms'][arm] = ent
    # per-frame stratification (J10g)
    n = int(P['n'])
    role = np.arange(n) % 4
    t0 = P['tcx'] & (role == 0)
    k = np.flatnonzero(t0)
    k = k[k + 4 <= len(act)]
    W = np.stack([k + i for i in range(4)], 1)
    actw = act[W]

    def fdmg(key):
        x = Z[f'{key}|lsd_lo'][W].astype(np.float64)
        s, c = np.where(actw, x, 0).sum(1), actw.sum(1)
        return np.where(c > 0, s / np.maximum(c, 1), np.nan)

    conc = fdmg(f'{sid}|C_100|0')
    strata = {}
    for d in range(Q4_MULTI['J10g']):
        dm = fdmg(f'{sid}|J10g|{d}')
        xc = P['xchg_j10gate'][d][k]
        for nm, msk in (('absx_changed', xc), ('absx_unchanged', ~xc), ('lsb_reaches_j10', P['lsb_reach'][k]),
                        ('lsb_not_reaching_j10', ~P['lsb_reach'][k]), ('all', np.ones(len(k), bool))):
            ok = msk & np.isfinite(dm) & np.isfinite(conc)
            strata.setdefault(nm, dict(frames=[], mean_damage_db=[], mean_conceal_damage_db=[]))
            strata[nm]['frames'].append(int(ok.sum()))
            strata[nm]['mean_damage_db'].append(float(dm[ok].mean()) if ok.any() else None)
            strata[nm]['mean_conceal_damage_db'].append(float(conc[ok].mean()) if ok.any() else None)
    for nm, s in strata.items():
        md = [v for v in s['mean_damage_db'] if v is not None]
        mc = [v for v in s['mean_conceal_damage_db'] if v is not None]
        s['mean_over_draws_damage_db'] = float(np.mean(md)) if md else None
        s['mean_over_draws_ratio_to_conceal'] = float(np.mean(md) / np.mean(mc)) if md and np.mean(mc) > 0 else None
        s['mean_frames'] = float(np.mean(s['frames']))
    res['per_frame_strata_J10g'] = strata
    res['role0_tcx20_frames'] = int(t0.sum())
    res['role0_tcx20_lsb_reaches_j10_share'] = float(P['lsb_reach'][t0].mean())
    res['j10gate_changes_absx_share'] = [float(P['xchg_j10gate'][d][t0].mean()) for d in range(Q4_MULTI['J10g'])]
    res['E_vs_E_bit_identical'] = [r['bit_identical_to_ref'] for r in rs if r['strategy'] == 'E']
    return res


def summary():
    q = {s: json.loads((RESULTS / f'q4_{s}.json').read_text()) for s in ('eval', 'bcast', 'tuning')}
    main = json.loads((RESULTS / 'main_eval.json').read_text())
    plan = json.loads((RESULTS / 'plan_eval.json').read_text())['sources']
    ev = [n for _, n in EVAL]
    out = dict(study='a3h2-tcx20-value Q4 summary', unit='EQ-T: equivalent erased share (%) of role-0 TCX20 frames',
               oracle='role 0 exact bytes are the reference (broadcast: text-side keys, CRC-supported); every other byte true in the gate classes')

    def val(x):
        return BIG if x == '>100' else x
    tab = {}
    for split, d in q.items():
        for sid, r in d['streams'].items():
            tab[sid] = dict(split=split, **{arm: dict(eq_t=r['arms'][arm]['eq_t'], ci=r['arms'][arm]['eq_t_ci95'],
                                                      damage=r['arms'][arm]['damage'])
                                            for arm in ARMS},
                            lsb_share=r['role0_tcx20_lsb_reaches_j10_share'],
                            absx_change_share=float(np.mean(r['j10gate_changes_absx_share'])),
                            strata={k: dict(damage_db=v['mean_over_draws_damage_db'],
                                            ratio_to_conceal=v['mean_over_draws_ratio_to_conceal'], frames=v['mean_frames'])
                                    for k, v in r['per_frame_strata_J10g'].items()})
    out['streams'] = tab
    dec = {}
    for m in METRICS:
        evals = [val(tab[s]['J10g']['eq_t'][m]) for s in ev]
        lo, hi = min(evals), max(evals)
        b = {c: (val(tab[c]['J10g']['eq_t'][m]), val(tab[c]['J10g']['ci'][m][1])) for c in BCAST}
        a = ('guess acceptable (not worse than concealing those frames)' if all(pt < 100 and up < 100 for pt, up in b.values())
             else 'must exact' if all(pt >= 100 for pt, _ in b.values()) else 'undetermined')
        mag = ('larger on broadcast' if all(pt > hi for pt, _ in b.values()) else
               'smaller on broadcast' if all(pt < lo for pt, _ in b.values()) else
               'within syn-dev range' if all(lo <= pt <= hi for pt, _ in b.values()) else 'mixed')
        dec[m] = dict(D4a=a, D4b=mag, syn_dev_eval_range=[lo, hi], syn_dev_eval_median=float(np.median(evals)),
                      broadcast={c: dict(eq_t=pt, ci_upper=up) for c, (pt, up) in b.items()})
        j9 = {c: tab[c]['J9g']['eq_t'][m] for c in BCAST}
        dec[m]['J9g_broadcast'] = j9
        dec[m]['J9g_syn_dev_eval_median'] = float(np.median([val(tab[s]['J9g']['eq_t'][m]) for s in ev]))
    out['decisions'] = dec
    like = [s for s in ev if plan[s]['lsb_reaches_j10_share_all_roles'] >= 0.25]
    ranked = sorted(ev, key=lambda s: -plan[s]['lsb_reaches_j10_share_all_roles'])
    rows = {}
    for s in ranked:
        cs = main['per_source'][s]['cost_share']
        dif = main['per_source'][s]['differences']
        rows[s] = dict(lsb_reaches_j10_share_all_roles=plan[s]['lsb_reaches_j10_share_all_roles'],
                       j10gate_changes_absx_share=float(np.mean(plan[s]['j10gate_changes_absx_share_roles012'])),
                       broadcast_like=s in like,
                       q4_eq_t_J10g=tab[s]['J10g']['eq_t'], q4_eq_t_J10g_ci=tab[s]['J10g']['ci'],
                       main_cost_share={f: cs[f]['lsd_lo'] for f in ('tcx_j10gate', 'tcx_role_k5_j10gate', 'r1_tcx_role_k5_j10gate',
                                                                       'tcx_j9j10gate', 'tcx_role_k5_j9j10gate')},
                       main_cost_points={f: dif[f'cost_{f}']['lsd_lo'] for f in ('tcx_j10gate', 'tcx_role_k5_j10gate',
                                                                                 'clean_tcx_j10gate')})
    out['part_b'] = dict(rule='broadcast-like if >= 25% of TCX20 frames (all roles) have an escape-LSB region reaching j10',
                         broadcast_like_sources=like, closest_if_none=ranked[:2] if not like else None,
                         broadcast_role0_lsb_share={c: tab[c]['lsb_share'] for c in BCAST}, sources=rows)
    jdump(out, RESULTS / 'j10_broadcast.json')
    print(json.dumps(dec, indent=1))
    print(json.dumps(out['part_b'], indent=1)[:3000])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['tuning', 'eval', 'bcast'])
    ap.add_argument('--boot', type=int, default=2000)
    ap.add_argument('--summary', action='store_true')
    a = ap.parse_args()
    if a.summary:
        return summary()
    sids = BCAST if a.split == 'bcast' else [n for _, n in (TUNING if a.split == 'tuning' else EVAL)]
    rows = json.loads((RESULTS / f'rows_q4_{a.split}.json').read_text())['rows']
    rng = np.random.default_rng(20261202)
    out = dict(study='a3h2-tcx20-value Q4', split=a.split, boot=a.boot, streams={})
    for sid in sids:
        out['streams'][sid] = analyze_stream(sid, rows, rng, a.boot)
        r = out['streams'][sid]
        print(sid, {arm: r['arms'][arm]['eq_t']['lsd_lo'] for arm in ARMS}, 'lsb', round(r['role0_tcx20_lsb_reaches_j10_share'], 3),
              'absx', np.round(r['j10gate_changes_absx_share'], 3), flush=True)
    jdump(out, RESULTS / f'q4_{a.split}.json')


if __name__ == '__main__':
    main()
