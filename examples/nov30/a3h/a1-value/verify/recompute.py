"""Adversarial verifier: independent recomputation of the A3.H value study's key numbers from its receipts.

    python3 work/a3h/a1-value/verify/recompute.py

Reads only the study's receipts (results/rows*.json, results/perframe*.npz, plan.json, plan.npz, results.json) and
A1's steady.py (for its own equivalent_erasure function).  Writes verify/recompute.json.

1. Point equivalent erasure per (source, condition) with A1's steady.equivalent_erasure applied to each draw row
   (A1 3-seed calibration), then the mean over draws; compared with the study's eq-of-mean.
2. Key differences, ratios and shares, including the fine-gain cost as a share of the whole-role (K5) gain.
3. An independent block bootstrap (1.2 s blocks only, fixed 3-seed calibration curve, draws resampled) of the key
   differences, written from scratch (not analyze.py's code), as a check on the study's intervals.
4. Plan-level structural checks from plan.npz: HQ set == clear mode F8..FB; fg XORs lie inside the free-bit mask and
   are nonzero iff the mask is nonzero; one value per (draw, group, role).
"""
import copy
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
spec = importlib.util.spec_from_file_location('a1_steady', ROOT / 'examples/nov30/byte-sensitivity/steady.py')
steady = importlib.util.module_from_spec(spec)
spec.loader.exec_module(steady)
MUSIC = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore']
PS = np.array(steady.ERASURE, float)


def main():
    rows = json.loads((STUDY / 'results/rows.json').read_text())['rows']
    rows += json.loads((STUDY / 'results/rows_extra.json').read_text())['rows']
    Z = dict(np.load(STUDY / 'results/perframe.npz'))
    Z.update({k: v for k, v in np.load(STUDY / 'results/perframe_extra.npz').items() if not k.endswith(('|fr', '|active'))})
    res = json.loads((STUDY / 'results.json').read_text())
    plan = json.loads((STUDY / 'plan.json').read_text())
    out = dict(note='independent recomputation by the adversarial verifier', per_source={}, checks={})

    # ---------- 1. point eq erasure via A1's own function (per draw row), 3 A1 seeds
    eqrow = {}
    for s in MUSIC:
        rs = [copy.deepcopy(r) for r in rows if r['source'] == s and
              (not r['strategy'].startswith('erasure_') or r['draw'] in (0, 1, 2))]
        steady.equivalent_erasure(rs)
        for r in rs:
            eqrow.setdefault((s, r['strategy']), []).append(r['eq_erasure_lsd_lo'])
    conds = ['conceal', 'r1_donor', 'hq_exact', 'hq_fg_wrong', 'hq_j10_random', 'hq_fg_low3', 'hq_exact_conceal',
             'hq_exact_k5', 'hq_role_k5', 'hq_role_k5_fg', 'clean_bg_fg_wrong', 'clean_bg_j10_random', 'all_exact']
    maxdev = 0.0
    for s in MUSIC:
        e = {c: float(np.mean(eqrow[(s, c)])) for c in conds}
        study = {c: res['per_source'][s]['conditions'][c]['eq_a1_3seeds']['lsd_lo'] for c in conds}
        for c in conds:
            maxdev = max(maxdev, abs(e[c] - study[c]))
        d = dict(
            gain_vs_r1_donor=e['r1_donor'] - e['hq_exact'],
            gain_vs_conceal_donor_bg=e['conceal'] - e['hq_exact'],
            gain_conceal_matched=e['conceal'] - e['hq_exact_conceal'],
            r1_donor_minus_conceal=e['r1_donor'] - e['conceal'],
            cost_fg=e['hq_fg_wrong'] - e['hq_exact'],
            cost_j10=e['hq_j10_random'] - e['hq_exact'],
            cost_low3=e['hq_fg_low3'] - e['hq_exact'],
            gain_role_k5=e['r1_donor'] - e['hq_role_k5'],
            gain_exact_k5=e['r1_donor'] - e['hq_exact_k5'],
            cost_fg_role_k5=e['hq_role_k5_fg'] - e['hq_role_k5'],
            donor_minus_conceal_fill=e['hq_exact'] - e['hq_exact_conceal'],
        )
        share = plan['sources'][s]['hidden_hq_share']
        d['fg_cost_share_of_frame_gain_pct'] = 100 * d['cost_fg'] / d['gain_vs_r1_donor']
        d['fg_cost_share_of_role_k5_gain_pct'] = 100 * d['cost_fg_role_k5'] / d['gain_role_k5']
        d['gain_per_10pt_share'] = d['gain_vs_r1_donor'] / (100 * share) * 10
        out['per_source'][s] = dict(eq_mean_of_draw_eq=e, eq_study=study, diffs={k: round(v, 3) for k, v in d.items()},
                                    hq_share=share)
    out['checks']['eq_point_max_abs_dev_vs_study'] = round(maxdev, 4)

    # ---------- 3. independent block bootstrap (blocks only; fixed 3-seed curve; draws resampled)
    rng = np.random.default_rng(7)
    B = 2000
    pairs = {'gain_vs_r1_donor': ('r1_donor', 'hq_exact'), 'gain_vs_conceal_donor_bg': ('conceal', 'hq_exact'),
             'gain_conceal_matched': ('conceal', 'hq_exact_conceal'), 'cost_fg': ('hq_fg_wrong', 'hq_exact'),
             'cost_j10': ('hq_j10_random', 'hq_exact'), 'cost_fg_role_k5': ('hq_role_k5_fg', 'hq_role_k5'),
             'gain_role_k5': ('r1_donor', 'hq_role_k5'), 'donor_minus_conceal_fill': ('hq_exact', 'hq_exact_conceal')}
    boot = {}
    for s in MUSIC:
        act = Z[f'{s}|active']
        nb = len(act) // 60
        n = nb * 60
        act = act[:n]
        cal = np.array([np.mean([r['lsd_lo'] for r in rows if r['source'] == s and r['strategy'] == f'erasure_{int(p)}'
                                 and r['draw'] in (0, 1, 2)]) for p in PS])
        yy = np.maximum.accumulate(cal)

        def blocksum(key):
            x = Z[key][:n].astype(np.float64)
            return np.where(act, x, 0).reshape(nb, 60).sum(1)
        A = act.reshape(nb, 60).sum(1).astype(float)
        idxb = rng.integers(0, nb, (B, nb))
        cnt = np.zeros((B, nb))
        for i in range(B):
            np.add.at(cnt[i], idxb[i], 1)

        def eqb(cond):
            draws = sorted(r['draw'] for r in rows if r['source'] == s and r['strategy'] == cond)
            M = np.stack([blocksum(f'{s}|{cond}|{d}|lsd_lo') for d in draws], 1)     # (nb, D)
            pick = rng.integers(0, len(draws), (B, len(draws)))
            v = np.empty(B)
            for i in range(B):
                v[i] = (cnt[i] @ M[:, pick[i]]).mean() / (cnt[i] @ A)
            e = np.interp(v, yy, PS)
            e[v > yy[-1]] = np.nan
            return e
        cache = {}
        boot[s] = {}
        for k, (a_, b_) in pairs.items():
            for c in (a_, b_):
                if c not in cache:
                    cache[c] = eqb(c)
            dd = cache[a_] - cache[b_]
            fin = dd[np.isfinite(dd)]
            boot[s][k] = dict(ci=[round(float(np.percentile(fin, 2.5)), 2), round(float(np.percentile(fin, 97.5)), 2)],
                              finite=int(len(fin)), of=B)
        out['per_source'][s]['blocks_only_bootstrap'] = boot[s]
        out['per_source'][s]['study_ci'] = {k: res['per_source'][s]['differences'][nm]['lsd_lo']['ci'] for k, nm in (
            ('gain_vs_r1_donor', 'gain_hq_exact_vs_no_recovery'), ('gain_vs_conceal_donor_bg', 'gain_hq_exact_vs_conceal'),
            ('gain_conceal_matched', 'gain_hq_exact_conceal_vs_conceal'), ('cost_fg', 'cost_fine_gain_wrong'),
            ('cost_j10', 'cost_j10_random'), ('cost_fg_role_k5', 'cost_fine_gain_wrong_role_k5'),
            ('gain_role_k5', 'gain_hq_role_k5_vs_no_recovery'), ('donor_minus_conceal_fill', 'hq_exact_donor_minus_conceal_fill'))}

    # ---------- summaries
    def col(k):
        return [out['per_source'][s]['diffs'][k] for s in MUSIC]
    summ = {}
    for k in out['per_source'][MUSIC[0]]['diffs']:
        v = col(k)
        summ[k] = dict(per_source=dict(zip(MUSIC, v)), min=min(v), max=max(v), median=float(np.median(v)))
    for k in pairs:
        summ[k]['study_ci_lo_gt0'] = sum(1 for s in MUSIC if (out['per_source'][s]['study_ci'][k] or [0])[0] > 0)
        summ[k]['study_ci_hi_lt0'] = sum(1 for s in MUSIC if (out['per_source'][s]['study_ci'][k] or [0, 0])[1] < 0)
        summ[k]['verifier_ci_lo_gt0'] = sum(1 for s in MUSIC if boot[s][k]['ci'][0] > 0)
    out['summary'] = summ
    # pooled HQ share
    tot_h = sum(plan['sources'][s]['hidden_hq_lr_frames'] for s in MUSIC)
    tot_f = sum(plan['sources'][s]['hidden_role_frames'] for s in MUSIC)
    out['checks']['pooled_hq_share'] = [tot_h, tot_f, round(tot_h / tot_f, 4)]
    ver = {t: {k: sum(plan['sources'][s]['verification'][t][k] for s in MUSIC) for k in
               ('frames_modified', 'canonical_pass', 'pulses_identical', 'role_groups_modified', 'role_groups_all_frames_pass')}
           for t in ('fg', 'low3', 'j10')}
    out['checks']['verification_totals'] = ver
    out['checks']['hq_frames_in_eligible_roles'] = [sum(plan['sources'][s]['hq_frames_in_eligible_roles'] for s in MUSIC), tot_h]
    out['checks']['k5_track_a_groups'] = [sum(plan['sources'][s]['groups_all_three_hidden_roles_eligible_k5'] for s in MUSIC),
                                          sum(plan['sources'][s]['groups'] for s in MUSIC)]
    # clean-background ESR (whole stream) of the fine-gain and j10 errors
    esr = {}
    for c in ('clean_bg_fg_wrong', 'clean_bg_j10_random'):
        esr[c] = {s: round(float(np.mean([r['esr_db'] for r in rows if r['source'] == s and r['strategy'] == c])), 1)
                  for s in MUSIC}
    out['checks']['clean_bg_esr_db_mean_over_draws'] = esr

    # ---------- 4. plan-level structural checks
    P = np.load(STUDY / 'plan.npz')
    st = {}
    for s in MUSIC:
        n = int(P[f'{s}:n'])
        lr, mode = P[f'{s}:lr'].astype(bool), P[f'{s}:mode']
        fm, fg = P[f'{s}:fmask'], P[f'{s}:fg']
        nlr = P[f'{s}:nlr']
        inside = bool(np.all((fg & ~fm[None]) == 0))
        nz_iff = bool(np.all((fg != 0) == (fm[None] != 0)))
        # role-groups of roles 1-2 with LR frames but free mask 0 (fg = no change)
        rg12 = nlr[:, 1:3] > 0
        zero_free = int(((fm[:, 1:3] == 0) & rg12).sum())
        st[s] = dict(hq_eq_mode_F8_FB=bool(np.array_equal(lr[:n], (mode[:n] >= 0xF8) & (mode[:n] <= 0xFB))),
                     fg_inside_free_mask=inside, fg_nonzero_iff_mask_nonzero=nz_iff,
                     roles12_lr_role_groups=int(rg12.sum()), roles12_lr_role_groups_zero_free_bits=zero_free,
                     role3_fg_all_zero=bool(np.all(fg[:, :, 3] == 0)), role0_fg_all_zero=bool(np.all(fg[:, :, 0] == 0)))
    out['checks']['plan_structure'] = st
    (HERE / 'recompute.json').write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out['checks'], indent=1))
    for k in ('gain_vs_r1_donor', 'gain_vs_conceal_donor_bg', 'gain_conceal_matched', 'cost_fg', 'cost_j10',
              'cost_fg_role_k5', 'gain_role_k5', 'fg_cost_share_of_frame_gain_pct', 'fg_cost_share_of_role_k5_gain_pct',
              'gain_per_10pt_share', 'donor_minus_conceal_fill', 'r1_donor_minus_conceal'):
        print(k, json.dumps(summ[k]))
    for s in MUSIC:
        print(s, json.dumps(out['per_source'][s]['blocks_only_bootstrap']))
        print('  study', json.dumps(out['per_source'][s]['study_ci']))


if __name__ == '__main__':
    main()
