"""Summaries and extrapolation from results/stage3.json, results/stage4_A.json (+ stage4_B.json).

    python3 work/handoff-check/synthetic/analyze.py

Extrapolation model (stated assumptions):
  * A wrong late-byte candidate passes the canonical TCQ termination test on each of the role's
    LR-MDCT frames independently with probability q_f (measured per frame from the exhaustive
    enumerations; independence checked by observed vs expected joint survivors).
  * The handoff's Stage-4 space per (p12..p21) prefix: (p24, p27) x the p30 bits inside the TCQ block.
    Role 1/2: 2^16 x 2^(b30) with b30 = number of p30 bits (frame bits 248..255) before the smallest TCQ
    block end of the role's frames (6 for end 254); bits after the block end are unconstrained
    (equivalence classes of the handoff, e.g. e0..e3).  Role 3: p30 clear -> 2^16.
  * Expected false full-role masks per searched prefix = N_space x prod_f q_f (LR frames of the role).
Writes results/summary.json.
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
R = HERE/'results'


def load(name):
    p = R/name
    return json.loads(p.read_text()) if p.exists() else None


def main():
    out = {}
    s3 = load('stage3.json')
    if s3:
        out['stage3'] = s3['summary']
    for mode in ('A', 'B', 'C'):
        s4 = load('stage4_%s.json' % mode)
        if not s4:
            continue
        rows = s4['rows']
        q_all = np.concatenate([r['per_frame_canon_rate_wrong'] for r in rows])
        obs = sum(r['survivors_canon_all_lr'] for r in rows)
        # expected under independence, all LR frames, per row: 65535 * prod q_f
        exp_lr = sum(65535*float(np.prod(r['per_frame_canon_rate_wrong'])) for r in rows)
        surv_curve_obs, surv_curve_exp = {}, {}
        for r in rows:
            for k, (o, e) in enumerate(zip(r['survival_stationary_f8_wrong'], r['expected_independent_stationary'])):
                surv_curve_obs[k + 1] = surv_curve_obs.get(k + 1, 0) + o
                surv_curve_exp[k + 1] = surv_curve_exp.get(k + 1, 0) + e
        summ = dict(cases=len(rows), roles={str(x): sum(r['role'] == x for r in rows) for x in (2, 3)},
                    truth_passes_all=sum(r['truth_flag_ok_all'] and r['truth_canon_all'] for r in rows),
                    truth_full_group_flag_free=sum(bool(r.get('truth_full_group_flag_free')) for r in rows),
                    flag_free_all_f8_median=float(np.median([r['flag_free_all_f8'] for r in rows])),
                    flag_free_all_f8_min=int(min(r['flag_free_all_f8'] for r in rows)),
                    random2000_full_group_flag_free_median=float(np.median([r['random2000_full_group_flag_free'] for r in rows])),
                    random2000_full_group_flag_free_min=int(min(r['random2000_full_group_flag_free'] for r in rows)),
                    per_frame_canon_rate_wrong=dict(mean=round(float(q_all.mean()), 4), median=round(float(np.median(q_all)), 4),
                                                    p10=round(float(np.percentile(q_all, 10)), 4),
                                                    p90=round(float(np.percentile(q_all, 90)), 4), n_frames=int(len(q_all))),
                    survivors_all_lr_observed_total=int(obs), survivors_all_lr_expected_indep_total=round(exp_lr, 2),
                    survival_stationary_observed_vs_expected={k: [surv_curve_obs[k], round(surv_curve_exp[k], 2)]
                                                              for k in sorted(surv_curve_obs)},
                    survivors_all_lr_per_case=[r['survivors_canon_all_lr'] for r in rows],
                    n_lr_per_case=[r['n_lr'] for r in rows],
                    pulse_identical_wrong_total=int(sum(r['pulse_identical_all_lr_wrong'] for r in rows)),
                    pulse_raw_identical_wrong_total=int(sum(r['pulse_raw_identical_all_lr_wrong'] for r in rows)),
                    survivors_full_group_flag_free_total=int(sum(r['survivors_all_lr_full_group_flag_free'] for r in rows)))
        # item 5: rank of truth by MDCT continuity among survivors
        rk = [(r['rank_truth_among_canon_all_lr'], r['pool_canon_all_lr']) for r in rows if 'rank_truth_among_canon_all_lr' in r]
        summ['mdct_rank_among_survivors'] = dict(cases_with_other_survivors=len(rk),
                                                 top1=sum(a == 1 for a, b in rk), ranks=rk)
        rk2 = [(r['rank_truth_among_canon_first2_stationary'], r['pool_canon_first2_stationary']) for r in rows
               if 'rank_truth_among_canon_first2_stationary' in r]
        summ['mdct_rank_among_first2_survivors'] = dict(cases=len(rk2), top1=sum(a == 1 for a, b in rk2),
                                                        top10=sum(a <= 10 for a, b in rk2),
                                                        median_rank=float(np.median([a for a, b in rk2])) if rk2 else None,
                                                        median_pool=float(np.median([b for a, b in rk2])) if rk2 else None)
        ra = [r['rank_truth_all_65536'] for r in rows]
        summ['mdct_rank_among_all_65536'] = dict(top1=sum(x == 1 for x in ra), median=float(np.median(ra)),
                                                 top32=sum(x <= 32 for x in ra))
        # extrapolation to the handoff's (p24, p27, p30) space, per searched prefix
        ext = []
        for r in rows:
            q = np.array(r['per_frame_canon_rate_wrong'])
            q = np.maximum(q, 1.0/65535)
            end_min = min(r['block_end'])
            b30 = int(np.clip(end_min - 248, 0, 8)) if r['role'] != 3 else 0
            n_space = 2**16 * 2**b30
            e = n_space*float(np.prod(q))
            ext.append(dict(id=r['id'], role=r['role'], n_lr=r['n_lr'], b30=b30, n_space=n_space,
                            expected_false_per_prefix=e,
                            expected_false_per_prefix_if_9frames_q019=n_space*0.19**9))
        summ['independence_model_per_case'] = ext   # valid only when frames are independent (mode A)
        e = np.array([x['expected_false_per_prefix'] for x in ext])
        summ['independence_model'] = dict(median_expected_false_per_prefix=float(np.median(e)),
                                     mean_expected_false_per_prefix=float(e.mean()),
                                     cases_expected_ge_1=int((e >= 1).sum()),
                                     for_top32_prefixes_median=float(32*np.median(e)))
        # observed (not independence-based) false-positive load
        dist = [r.get('survivors_distinct_canon_all_lr', r['survivors_canon_all_lr'] - r['pulse_identical_and_canon_all_lr_wrong'])
                for r in rows]
        cls = [r.get('survivor_classes_canon_all_lr', d) for r, d in zip(rows, dist)]
        summ['observed_false_by_n_lr'] = {}
        for r, d, c in zip(rows, dist, cls):
            summ['observed_false_by_n_lr'].setdefault(str(r['n_lr']), []).append(dict(id=r['id'], role=r['role'], distinct=d, classes=c))
        summ['truth_equivalence_class_sizes'] = [r['pulse_identical_and_canon_all_lr_wrong'] + 1 for r in rows]
        summ['survivors_removed_by_full_group'] = [dict(id=r['id'], **r['survivors_removed_by']) for r in rows
                                                   if r.get('survivors_removed_by') and any(r['survivors_removed_by'].values())]
        if mode in ('B', 'C'):
            # handoff role-1/2 space per prefix: (p24, p27, p30). Mode B enumerates (p27, p30) with p24 true;
            # assume a wrong p24 behaves like a wrong p27 (both corrupt the TCQ arithmetic state before the
            # termination region): expected false classes per prefix ~ 256 * classes_B + classes_B.
            summ['extrapolation_role2_observed'] = [dict(id=r['id'], n_lr=r['n_lr'], classes_B=c,
                                                         est_false_classes_per_prefix=257*c) for r, c in zip(rows, cls)]
        if mode == 'A':
            # role 3 (p30 clear): the handoff's space per prefix is exactly (p24, p27) = mode A
            summ['extrapolation_role3_observed'] = [dict(id=r['id'], n_lr=r['n_lr'], false_per_prefix=d)
                                                    for r, d in zip(rows, dist) if r['role'] == 3]
            # log-linear fit of log(false + 0.5) on number of LR frames (all mode-A cases, p30 true)
            x = np.array([r['n_lr'] for r in rows], float)
            y = np.log(np.array(dist, float) + 0.5)
            b, a0 = np.polyfit(x, y, 1)
            summ['loglinear_fit_modeA'] = dict(slope=round(float(b), 3), per_frame_factor=round(float(np.exp(b)), 3),
                                               predicted_false_at={str(k): round(float(np.exp(a0 + b*k) - 0.5), 2)
                                                                   for k in (5, 7, 9, 10, 12, 15)})
        out['stage4_' + mode] = summ
    if 'stage4_B' in out and 'stage4_C' in out:
        b = {x['id']: x for x in out['stage4_B']['extrapolation_role2_observed']}
        c = {x['id']: x for x in out['stage4_C']['extrapolation_role2_observed']}
        comb = []
        for i in b:
            if i in c:
                # per prefix: (wrong p24, any p27, any p30) ~ 256 * classes_C ; (true p24, wrong p27, any p30) = classes_B
                comb.append(dict(id=i, n_lr=b[i]['n_lr'], classes_B=b[i]['classes_B'], classes_C=c[i]['classes_B'],
                                 est_false_classes_per_prefix=256*c[i]['classes_B'] + b[i]['classes_B']))
        out['role2_three_byte_estimate'] = comb
    (R/'summary.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ('independence_model_per_case',)}
                      for k, v in out.items() if isinstance(v, dict)}, indent=1)[:12000])


if __name__ == '__main__':
    main()
