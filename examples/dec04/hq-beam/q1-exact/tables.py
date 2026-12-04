#!/usr/bin/env python3
"""Markdown tables for NOTES.md from work/hq-beam/q1-exact/results.json (light; prints to stdout).

    python3 examples/dec04/hq-beam/q1-exact/tables.py [results.json]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else ROOT/'work/hq-beam/q1-exact/results.json'))


def pct(x, d=1):
    return '–' if x is None else f'{100*x:.{d}f}%'


def ci(r, d=1):
    lo, hi = r['ci95']
    return '–' if lo is None else f'[{100*lo:.{d}f}, {100*hi:.{d}f}]'


def kn(r):
    return f"{r['k']}/{r['n']}"


def err(x):
    return '–' if x is None else f'{x:.2f}'


def fmt_tau(t):
    return 'inf' if t is None or t == float('inf') else f'{t:g}'


sets = [s for s in ('syn', 'dev') if isinstance(R['sets'].get(s), dict)]
print('### Thresholds per test fold (calibrated on the other fold)\n')
print('| set | test fold | calibration fold | tau_F | G6 tau_D | G6 cal N1 false | G-both tau_D | G-both cal N1 / N2 false |')
print('|---|---|---|---|---|---|---|---|')
for s in sets:
    for f, v in R['sets'][s]['evaluation']['per_fold'].items():
        t = v['thresholds']
        print(f"| {s.upper()} | {f} | {v['calibration_fold']} | {t['tau_F']:.3f} | {fmt_tau(t['G6']['tau_D'])} | "
              f"{t['G6']['cal_n1']['k']}/{t['G6']['cal_n1']['n']} | {fmt_tau(t['Gboth']['tau_D'])} | "
              f"{t['Gboth']['cal_n1']['k']}/{t['Gboth']['cal_n1']['n']} / {t['Gboth']['cal_n2']['k']}/{t['Gboth']['cal_n2']['n']} |")
print()
for g in ('G6', 'Gboth'):
    print(f'### {g}, out of fold, pooled over both folds\n')
    print('| set | roles | committed (rate, 95% CI) | env-exact among committed (95% CI) | false commits among committed '
          '(95% upper) | key-exact | near-exact | mean band err of committed (dB) | N1 false / all roles (95% CI) | '
          'N2 false / all roles (95% CI) |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for s in sets:
        p = R['sets'][s]['evaluation']['pooled'][g]
        print(f"| {s.upper()} | {p['roles']} | {kn(p['commit'])} = {pct(p['commit']['rate'])} {ci(p['commit'])} | "
              f"{kn(p['env_exact'])} = {pct(p['env_exact']['rate'])} {ci(p['env_exact'])} | "
              f"{pct(p['false_commit']['rate'])} (≤ {pct(p['false_commit']['ci95'][1])}) | {kn(p['key_exact'])} | "
              f"{kn(p['near_exact'])} ((j0,j1) exact {kn(p['j01_exact'])}) | {err(p['err_db_mean'])} | "
              f"{kn(p['n1_false'])} = {pct(p['n1_false']['rate'])} {ci(p['n1_false'])} | "
              f"{kn(p['n2_false'])} = {pct(p['n2_false']['rate'])} {ci(p['n2_false'])} |")
    print()
    print(f'Per fold ({g}):\n')
    print('| set | test fold | tau_D | tau_F | committed | env-exact | N1 false | N2 false |')
    print('|---|---|---|---|---|---|---|---|')
    for s in sets:
        for f, v in R['sets'][s]['evaluation']['per_fold'].items():
            q = v[g]
            print(f"| {s.upper()} | {f} | {fmt_tau(q['tau_D'])} | {q['tau_F']:.3f} | {kn(q['commit'])} | {kn(q['env_exact'])} | "
                  f"{kn(q['n1_false'])} | {kn(q['n2_false'])} |")
    print()
    print(f'Null false commits as a share of null roles with n_a >= 1 ({g}, descriptive):\n')
    for s in sets:
        p = R['sets'][s]['evaluation']['pooled'][g]
        print(f"- {s.upper()}: N1 {kn(p['n1_false_among_anchored'])} = {pct(p['n1_false_among_anchored']['rate'])}; "
              f"N2 {kn(p['n2_false_among_anchored'])} = {pct(p['n2_false_among_anchored']['rate'])}"
              + (f"; N3 {kn(p['n3_false'])} = {pct(p['n3_false']['rate'])} {ci(p['n3_false'])}" if 'n3_false' in p else ''))
    print()
    print(f'Committed roles by searched frames ({g}): committed / roles, env-exact / committed\n')
    print('| set | ' + ' | '.join(['1', '2', '3-4', '5-9', '10-15']) + ' |')
    print('|---|---|---|---|---|---|')
    for s in sets:
        p = R['sets'][s]['evaluation']['pooled'][g]
        print(f'| {s.upper()} | ' + ' | '.join(f"{kn(p['commit_by_frames'][b])}, {kn(p['by_frames'][b])}"
                                             for b in ['1', '2', '3-4', '5-9', '10-15']) + ' |')
    print()
    for s in sets:
        p = R['sets'][s]['evaluation']['pooled'][g]
        print(f"- {s.upper()} groups with a commit: {p['groups']['with_commit']}; all commits envelope-exact in "
              f"{kn(p['groups']['all_commits_exact'])} = {pct(p['groups']['all_commits_exact']['rate'])}")
    print()

print('### No gate (main arm, all roles)\n')
print('| set | stratum | roles | top-1 env-exact | top-1 near-exact | top-1 (j0,j1) exact | env-exact in final 64 | truth key in final 64 | top-1 wrong: search / model error |')
print('|---|---|---|---|---|---|---|---|---|')
for s in sets:
    ng = R['sets'][s]['nogate_main']
    rows = [('all', ng['all'])] + [(f'frames {k}', v) for k, v in ng['by_frames'].items() if v] + \
        [(f'n_a {k}', v) for k, v in ng['by_na'].items() if v]
    for lab, v in rows:
        print(f"| {s.upper()} | {lab} | {v['roles']} | {kn(v['top1_env_exact'])} = {pct(v['top1_env_exact']['rate'])} | "
              f"{pct(v['top1_near_exact']['rate'])} | {pct(v['top1_j01_exact']['rate'])} | "
              f"{pct(v['env_exact_in_final']['rate'])} | {pct(v['truth_key_in_final']['rate'])} | "
              f"{v['top1_wrong_search_error']} / {v['top1_wrong_model_error']} |")
print()
print('Truth rank after each stage (main arm, all roles): rank 1 / within 64 / within 1024 / cut earlier\n')
for s in sets:
    a = R['sets'][s]['nogate_main']['all']
    print(f'- {s.upper()}: ' + '; '.join(
        f"stage {i}: {a[f'stage{i}_truth_rank']['rank1']} / {a[f'stage{i}_truth_rank']['le_64']} / "
        f"{a[f'stage{i}_truth_rank']['le_1024']} / {a[f'stage{i}_truth_rank']['cut_earlier']} "
        f"(median rank of scored {a[f'stage{i}_truth_rank']['median_of_scored']})" for i in (1, 2, 3)))
print()
print('### Margin curve (main arm, in sample, no calibration, no tau_F; descriptive)\n')
for s in sets:
    m = R['sets'][s]['margin_curve_main']
    print(f"- {s.upper()}: roles with a margin {m['roles_with_delta']}; " + '; '.join(
        f"top {M}: {v['exact']} exact ({pct(v['share'])}, Delta >= {v['delta_at_M']:.3f})" for M, v in m['top'].items())
        + f"; largest M with exact share >= 85%: {m['max_M_share_ge_085']}")
print()
print('### G264 on the final candidates\n')
for s in sets:
    for arm, g in R['sets'][s]['gate_power'].items():
        if arm == 'n3':
            print(f"- {s.upper()} n3: {g['finalists']} finalists, pass {pct(g['pass_share'], 2)}, roles with none passing {g['roles_no_pass']}")
            continue
        print(f"- {s.upper()} {arm}: {g['finalists']} finalists, pass {pct(g['pass_share'], 2)}; wrong-envelope finalists pass "
              f"{pct(g['wrong_pass_share'], 2)}; roles whose top-1 fails {g['roles_top1_fails']}; roles with none passing "
              f"{g['roles_no_pass']}; truth passes in {g['truth_pass']}/{g['roles']}; failure reasons {g['fail_reasons']}")
print()
print('### Per frame and other\n')
for s in sets:
    S = R['sets'][s]
    pf = S.get('per_frame')
    if pf:
        print(f"- {s.upper()}: {pf['frames']} frames; truth envelope final by bit 104 in {kn(pf['final_by_104'])} = "
              f"{pct(pf['final_by_104']['rate'])}; identifiable j0..j3 bits per frame mean {pf['ident_bits_mean']:.2f} of 32 "
              f"({pct(pf['ident_share_mean'])}); per role (union over frames) {S['role_ident_bits_mean']:.2f}")
    print(f"  groups with a searched role {S['groups_with_role']}; truth F (main) 5/50/95th percentiles "
          f"{', '.join(f'{x:.3f}' for x in S['truth_F']['q'])}; abstain reasons main {S['evaluation']['abstain_reasons_main']}, "
          f"N1 {S['evaluation']['abstain_reasons_n1']}, N2 {S['evaluation']['abstain_reasons_n2']}; beam CPU s {S['cpu_beam_s']}")
print()
print('### Rules\n')
for s in sets:
    S = R['sets'][s]
    print(f"- {s.upper()} 7.1 (G6): {S['rule71']['label']} {S['rule71']['conditions']}; sensitivity (no runner-up = +inf): "
          f"{S['rule71_sens_runnerup_inf']['label']}")
    print(f"- {s.upper()} 7.2 (G-both): all conditions {S['rule72']['all']}; failing {S['rule72']['failing']}; sensitivity "
          f"failing {S['rule72_sens_runnerup_inf']['failing']}")
    print(f"- {s.upper()} G6 N2 false-commit rate > 0.10: {S['g6_n2_false_gt_010']}")
if 'rule72_overall' in R:
    print(f"- 7.1 headline (SYN): {R['rule71_headline']}; DEV check: {R['rule71_dev_check']}; 7.2: {R['rule72_overall']}")
if 'sens_dev_thresholds_on_syn' in R:
    for g, p in R['sens_dev_thresholds_on_syn'].items():
        print(f"- Sensitivity, DEV-calibrated thresholds on SYN, {g}: committed {kn(p['commit'])}, env-exact {kn(p['env_exact'])} "
              f"= {pct(p['env_exact']['rate'])} {ci(p['env_exact'])}, N1 false {kn(p['n1_false'])}, N2 false {kn(p['n2_false'])}")
