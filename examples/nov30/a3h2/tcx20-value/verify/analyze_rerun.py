"""Verifier: analyse the new-seed rerun against the study's receipts.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-value/verify/analyze_rerun.py

Writes verify/results/rerun_analysis.json.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np

V = Path(__file__).resolve().parent
S = V.parent
R = S / 'results'
VR = V / 'results'
EV = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore',
      'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage', 'wjs-13-cuckoos']
BC = ['nov25-0448+0457-3205-hik', 'nov25-1246-6140-merged']
M = ('lsd_lo', 'esr_db')


def eqmap(v, levels, vals):
    o = np.argsort(levels)
    ps, y = np.asarray(levels, float)[o], np.maximum.accumulate(np.asarray(vals, float)[o])
    return float(np.interp(v, y, ps)) if v <= y[-1] else float('inf')


def mean_of(rows, src, strat, m):
    v = [r[m] for r in rows if r['source'] == src and r['strategy'] == strat]
    return float(np.mean(v)) if v else None


def main():
    out = {}
    sr = json.loads((R / 'rows_main_eval.json').read_text())['rows']
    vr = json.loads((VR / 'rerun_main.json').read_text())['rows']
    # 1. reproduction of deterministic conditions
    rep = {}
    for c in ('conceal', 'tcx_exact_conceal', 'tcx_role_k5', 'r1_tcx_exact_conceal'):
        d = [max(abs(mean_of(sr, s, c, m) - mean_of(vr, s, c, m)) for m in M + ('lsd_hi', 'segsnr')) for s in EV]
        rep[c] = dict(max_abs_diff=max(d))
    rep['k5_and_tcx_selection_equal_study'] = all(r.get('k5_equals_study', True) for r in vr)
    out['reproduction_main'] = rep
    # calibrations
    A1P = [0, 2, 5, 10, 25, 50, 75]
    NP = [2, 5, 10, 15, 20, 25, 35, 50, 60, 65, 70, 75]
    cal = {}
    for s in EV:
        cal[s] = {}
        for m in M:
            a1 = [mean_of(sr, s, f'erasure_{p}', m) for p in A1P]
            new = [0.0 if m == 'lsd_lo' else mean_of(sr, s, 'erasure_0', m)] + [mean_of(vr, s, f'erasure_{p}', m) for p in NP]
            pooled_levels = sorted(set(A1P) | set(NP))
            pooled = []
            for p in pooled_levels:
                vals = [r[m] for r in sr + vr if r['source'] == s and r['strategy'] == f'erasure_{p}']
                pooled.append(float(np.mean(vals)))
            cal[s][m] = dict(A1=(A1P, a1), new=([0] + NP, new), pooled=(pooled_levels, pooled))
    out['calibration_monotone_new'] = {s: {m: bool(np.all(np.diff(cal[s][m]['new'][1]) > 0)) for m in M} for s in EV}
    out['calibration_lsd_lo'] = {s: {k: [round(x, 3) for x in v[1]] for k, v in cal[s]['lsd_lo'].items()} for s in EV}

    def eq(rows, s, c, m, which):
        v = mean_of(rows, s, c, m)
        if v is None:
            return None
        lv, vals = cal[s][m][which]
        return eqmap(v, lv, vals)
    res = {}
    for which in ('A1', 'new', 'pooled'):
        E = {s: {} for s in EV}
        for s in EV:
            for c in ('conceal', 'tcx_exact_conceal', 'tcx_j10gate', 'tcx_role_k5', 'tcx_role_k5_j10gate',
                      'r1_tcx_exact_conceal', 'r1_tcx_j10gate', 'r1_tcx_role_k5', 'tcx_role_k5_j10rand', 'tcx_j10rand'):
                E[s][f'study:{c}'] = {m: eq(sr, s, c, m, which) for m in M}
            for c in ('tcx_j10rand', 'tcx_j10gate', 'tcx_role_k5_j10rand', 'r1_tcx_j10rand'):
                E[s][f'new:{c}'] = {m: eq(vr, s, c, m, which) for m in M}
        L = lambda k: [E[s][k]['lsd_lo'] for s in EV]
        gain = [a - b for a, b in zip(L('study:conceal'), L('study:tcx_exact_conceal'))]

        def share(f, x):
            return [(E[s][f]['lsd_lo'] - E[s][x]['lsd_lo']) / (E[s]['study:conceal']['lsd_lo'] - E[s][x]['lsd_lo']) for s in EV]

        def cost(f, x):
            return [E[s][f]['lsd_lo'] - E[s][x]['lsd_lo'] for s in EV]
        iv, i27 = EV.index('librosa-vibeace'), EV.index('nov27-programme')
        r = dict(conceal_median=float(np.median(L('study:conceal'))),
                 gain_tcx_exact_conceal=dict(median=float(np.median(gain)), nov27=gain[i27],
                                             range_8=[min(g for i, g in enumerate(gain) if i != i27), max(g for i, g in enumerate(gain) if i != i27)]),
                 tcx_exact_conceal_median=float(np.median(L('study:tcx_exact_conceal'))))
        for f, x in (('study:tcx_j10gate', 'study:tcx_exact_conceal'), ('new:tcx_j10gate', 'study:tcx_exact_conceal'),
                     ('new:tcx_j10rand', 'study:tcx_exact_conceal'), ('study:tcx_role_k5_j10gate', 'study:tcx_role_k5'),
                     ('new:tcx_role_k5_j10rand', 'study:tcx_role_k5'), ('study:r1_tcx_j10gate', 'study:r1_tcx_exact_conceal'),
                     ('new:r1_tcx_j10rand', 'study:r1_tcx_exact_conceal')):
            sh, co = share(f, x), cost(f, x)
            r[f'{f}-{x}'] = dict(median_share=float(np.median(sh)), share_range=[float(min(sh)), float(max(sh))],
                                 vibeace_share=sh[iv], median_points=float(np.median(co)), vibeace_points=co[iv],
                                 vibeace_share_rank=int(np.argsort(np.argsort(-np.array(sh)))[iv]) + 1)
        r['D3_new_tcx_j10gate_below25'] = dict(lsd=[s for s in EV if E[s]['new:tcx_j10gate']['lsd_lo'] < 25],
                                               esr=[s for s in EV if E[s]['new:tcx_j10gate']['esr_db'] < 25])
        r['D3_new_tcx_role_k5_j10rand_below25_lsd'] = [s for s in EV if E[s]['new:tcx_role_k5_j10rand']['lsd_lo'] < 25]
        res[which] = r
        res[which]['per_source_eq_lsd'] = {s: {k: (None if v['lsd_lo'] is None else round(v['lsd_lo'], 2)) for k, v in E[s].items()} for s in EV}
    out['main_under_calibrations'] = res
    # mechanism split
    mr = json.loads((VR / 'rerun_mech.json').read_text())['rows']
    mech = {}
    for s in ('librosa-vibeace', 'wjs-13-cuckoos'):
        o = {}
        for which in ('A1', 'pooled'):
            ex = eq(sr, s, 'tcx_exact_conceal', 'lsd_lo', which)
            full = eq(sr, s, 'tcx_j10gate', 'lsd_lo', which)
            na = eqmap(mean_of(mr, s, 'tcx_j10gate_noabsx', 'lsd_lo'), *cal[s]['lsd_lo'][which])
            ao = eqmap(mean_of(mr, s, 'tcx_j10gate_absxonly', 'lsd_lo'), *cal[s]['lsd_lo'][which])
            fr_full = [r['j10_modified_tcx'] for r in sr if r['source'] == s and r['strategy'] == 'tcx_j10gate']
            fr_na = [r['j10_modified'] for r in mr if r['source'] == s and r['strategy'] == 'tcx_j10gate_noabsx']
            fr_ao = [r['j10_modified'] for r in mr if r['source'] == s and r['strategy'] == 'tcx_j10gate_absxonly']
            o[which] = dict(cost_full=full - ex, cost_noabsx=na - ex, cost_absxonly=ao - ex,
                            wrong_frames_full=float(np.mean(fr_full)), wrong_frames_noabsx=float(np.mean(fr_na)),
                            wrong_frames_absxonly=float(np.mean(fr_ao)),
                            cost_per_1000_wrong_frames=dict(noabsx=1000 * (na - ex) / np.mean(fr_na),
                                                            absxonly=1000 * (ao - ex) / max(np.mean(fr_ao), 1),
                                                            full=1000 * (full - ex) / np.mean(fr_full)),
                            share_of_wrong_frames_absx=float(np.mean(fr_ao) / np.mean(fr_full)),
                            gain=eq(sr, s, 'conceal', 'lsd_lo', which) - ex)
            o[which]['noabsx_cost_share_of_gain'] = o[which]['cost_noabsx'] / o[which]['gain']
            o[which]['full_cost_share_of_gain'] = o[which]['cost_full'] / o[which]['gain']
        mech[s] = o
    out['mechanism_split'] = mech
    # Q4 syn: denser EQ-T curve
    QS = [0, 2, 5, 10, 25, 50, 100]
    sq = json.loads((R / 'rows_q4_eval.json').read_text())['rows']
    vq = json.loads((VR / 'rerun_q4syn.json').read_text())['rows']
    q4 = {}
    for s in EV:
        o = {}
        for m in M:
            base = [0.0 if m == 'lsd_lo' else mean_of(sq, s, 'E', m)] + [mean_of(sq, s, f'C_{q}', m) for q in QS[1:]]
            lv = QS + [15, 20]
            aug = base + [mean_of(vq, s, f'qsyn_C_{q}', m) for q in (15, 20)]
            j = mean_of(sq, s, 'J10g', m)
            o[m] = dict(study_curve=eqmap(j, QS, base), augmented=eqmap(j, lv, aug),
                        C15=mean_of(vq, s, 'qsyn_C_15', m), C20=mean_of(vq, s, 'qsyn_C_20', m),
                        interp_C15_from_study=float(np.interp(15, [10, 25], [base[3], base[4]])),
                        interp_C20_from_study=float(np.interp(20, [10, 25], [base[3], base[4]])))
        q4[s] = o
    # Q4 broadcast
    sb = json.loads((R / 'rows_q4_bcast.json').read_text())['rows']
    vb = json.loads((VR / 'rerun_q4bc.json').read_text())['rows']
    for s, extra in ((BC[0], (10, 15, 20, 25)), (BC[1], (2, 5, 7, 10))):
        o = {}
        repro = {}
        for a, b in (('J10g_study', 'J10g'), ('C_25_study', 'C_25'), ('C_5_study', 'C_5')):
            v1 = [r for r in vb if r['source'] == s and r['strategy'] == a]
            v2 = [r for r in sb if r['source'] == s and r['strategy'] == b and r['draw'] == 0]
            if v1 and v2:
                repro[a] = max(abs(v1[0][m] - v2[0][m]) for m in M)
        o['reproduction_max_abs_diff'] = repro
        for m in M:
            base = [0.0 if m == 'lsd_lo' else mean_of(sb, s, 'E', m)] + [mean_of(sb, s, f'C_{q}', m) for q in QS[1:]]
            lv = list(QS)
            vals = list(base)
            for q in extra:     # pool the new seeds into the curve
                newv = [r[m] for r in vb if r['source'] == s and r['strategy'] == f'C_{q}']
                oldv = [r[m] for r in sb if r['source'] == s and r['strategy'] == f'C_{q}']
                if q in lv:
                    vals[lv.index(q)] = float(np.mean(oldv + newv))
                else:
                    lv.append(q)
                    vals.append(float(np.mean(newv)))
            jg = mean_of(sb, s, 'J10g', m)
            jr = mean_of(vb, s, 'J10r', m)
            o[m] = dict(J10g_study_curve=eqmap(jg, QS, base), J10g_augmented=eqmap(jg, lv, vals),
                        J10r_newseed_study_curve=eqmap(jr, QS, base), J10r_newseed_augmented=eqmap(jr, lv, vals),
                        J10r_newseed_per_draw=[eqmap(r[m], QS, base) for r in vb if r['source'] == s and r['strategy'] == 'J10r'],
                        new_C={q: [r[m] for r in vb if r['source'] == s and r['strategy'] == f'C_{q}'] for q in extra},
                        study_C={q: [r[m] for r in sb if r['source'] == s and r['strategy'] == f'C_{q}'] for q in QS[1:]})
        q4[s] = o
    ev_aug = [q4[s]['lsd_lo']['augmented'] for s in EV]
    out['q4'] = q4
    out['q4_D4b_augmented_lsd'] = dict(syn_dev_range=[min(ev_aug), max(ev_aug)], syn_dev_median=float(np.median(ev_aug)),
                                       bcast={s: q4[s]['lsd_lo']['J10g_augmented'] for s in BC})
    (VR / 'rerun_analysis.json').write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({k: v for k, v in out.items() if k not in ('main_under_calibrations', 'q4', 'calibration_lsd_lo')}, indent=1, default=float))
    for w in ('A1', 'new', 'pooled'):
        print(w, json.dumps({k: v for k, v in res[w].items() if k != 'per_source_eq_lsd'}, indent=1, default=float))
    print(json.dumps(q4, indent=1, default=float)[:8000])


if __name__ == '__main__':
    main()
