"""Summarise the verifier's rerun (fresh 76 roles, new masks) and the eligible low-n_gate stress test with an
independent implementation of the frozen primary rule (no import of the study's evalib/evaluate).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/verify/scripts/summarize_rerun.py
Writes verify/results/rerun_summary.json and verify/results/stress_eligible_summary.json (if records exist).
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy.stats import beta

sys.dont_write_bytecode = True
V = Path(__file__).resolve().parents[1]
OUT = V/'results'
ZSTAR = 2.0          # calibration.json chosen_primary (n_gate >= 2)


def cp(k, n):
    if n == 0:
        return dict(k=k, n=n)
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    d = dict(k=int(k), n=int(n), ci95=[round(lo, 4), round(hi, 4)])
    if k == 0:
        d['upper95_one_sided'] = round(float(beta.ppf(0.95, 1, n)), 4)
    return d


def acc(s):
    return bool(s and s.get('status') == 'ok' and s.get('agree') and s.get('z') is not None
                and np.isfinite(s['z']) and s['z'] >= ZSTAR)


def wrong58(s, t):
    for i in range(4):
        vals = set(v[i] for v in s['v58'])
        if len(vals) == 1 and vals.pop() != t[i]:
            return True
    return False


def summarize(R):
    o = dict(n=len(R), eligible_ngate2=sum(r['n_tcx'] - r['n_hm'] >= 2 for r in R))
    R = [r for r in R if r['n_tcx'] - r['n_hm'] >= 2]
    A = [r for r in R if acc(r['k']['5']['main'])]
    o['accept'] = cp(len(A), len(R))
    o['exact58'] = cp(sum(len(r['k']['5']['main']['v58']) == 1 and list(r['k']['5']['main']['v58'][0]) == r['truth'][:4] for r in A), len(R))
    o['correct_class'] = cp(sum(r['k']['5']['main']['correct'] for r in A), len(R))
    o['unique59'] = cp(sum(r['k']['5']['main']['correct'] and r['k']['5']['main']['class_size'] == 1 for r in A), len(R))
    fa = [r for r in A if not r['k']['5']['main']['correct']]
    o['false_accept'] = cp(len(fa), len(R))
    o['false_accept_among_accepts'] = cp(len(fa), len(A))
    f58 = [r for r in fa if wrong58(r['k']['5']['main'], r['truth'])]
    o['false_accept_wrong_j5_j8'] = cp(len(f58), len(R))
    o['false_accept_wrong_j5_j8_among_accepts'] = cp(len(f58), len(A))
    o['false_accept_j9_only'] = len(fa) - len(f58)
    o['false_accept_rows'] = [dict(src=r['src'], g=r['g'], n_gate=r['n_tcx'] - r['n_hm'], z=round(r['k']['5']['main']['z'], 2),
                                   wrong58=wrong58(r['k']['5']['main'], r['truth']), n_classes=r['k']['5']['main']['n_classes'],
                                   margin=(round(r['k']['5']['main']['X'] - r['k']['5']['main']['X2'], 6)
                                           if r['k']['5']['main']['X2'] is not None else None)) for r in fa]
    em = [r for r in R if r['k']['5']['main'].get('status') != 'ok']
    o['abstain_reasons'] = dict(
        empty_beam_lost=sum(not r['k']['5']['truth_in_beam'] for r in em),
        empty_truth_fails_gate=sum(r['k']['5']['truth_in_beam'] and not r['truth_gate_pass'] for r in em),
        empty_other=sum(r['k']['5']['truth_in_beam'] and r['truth_gate_pass'] for r in em),
        disagree=sum(r['k']['5']['main'].get('status') == 'ok' and not r['k']['5']['main']['agree'] for r in R),
        below_floor=sum(r['k']['5']['main'].get('status') == 'ok' and r['k']['5']['main']['agree'] and not acc(r['k']['5']['main']) for r in R))
    o['truth_in_beam'] = cp(sum(r['k']['5']['truth_in_beam'] for r in R), len(R))
    o['positive_control_truth_passes_gate'] = cp(sum(r['truth_gate_pass'] for r in R), len(R))
    wp = [(r, sv) for r in R for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix']) if b != r['truth'][:3]]
    o['wrong_beam_prefixes'] = dict(enumerated=len(wp), with_survivors=sum(sv > 0 for _, sv in wp))
    o['wrong_prefix_survivor_cases'] = []
    for r in R:
        k5 = r['k']['5']
        ws = [[b, sv] for b, sv in zip(k5['beams'], k5['survivors_per_prefix']) if b != r['truth'][:3] and sv > 0]
        ns = [n for n in k5.get('neigh', []) if n['survivors'] > 0]
        if ws or ns:
            m = k5['main']
            row = dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], n_hm=r['n_hm'], n_gate=r['n_tcx'] - r['n_hm'],
                       truth_in_beam=k5['truth_in_beam'], wrong_beam_prefix_survivors=ws,
                       neighbour_survivors=[[n['prefix'], n['survivors'], n['is_truth_prefix']] for n in ns],
                       main=dict(status=m.get('status'), correct=m.get('correct'), agree=m.get('agree'),
                                 z=m.get('z'), passes_floor=bool(m.get('z') is not None and m['z'] >= ZSTAR),
                                 wrong58=wrong58(m, r['truth']) if m.get('status') == 'ok' else None,
                                 decision='accept' if acc(m) else 'abstain'),
                       wrong_j8_classes_under_true_prefix_in_ext=sum(
                           1 for c in k5['classes'].get('ext', []) if any(v[:3] == r['truth'][:3] and v[3] != r['truth'][3] for v in c['v58'])))
            for var in ('ext', 'ext_noTP', 'noTP'):
                if var in k5 and k5[var].get('status') == 'ok':
                    e = k5[var]
                    row[var] = dict(correct=e['correct'], agree=e['agree'], z=e['z'], wrong58=wrong58(e, r['truth']),
                                    decision='accept' if acc(e) else 'abstain')
            o['wrong_prefix_survivor_cases'].append(row)
    nb = [n for r in R for n in r['k']['5'].get('neigh', [])]
    o['neighbours'] = dict(prefixes=len(nb), with_survivors=sum(n['survivors'] > 0 for n in nb),
                           truth_prefix_among=sum(n['is_truth_prefix'] for n in nb),
                           ext_decision_changed=sum(acc(r['k']['5']['ext']) != acc(r['k']['5']['main']) for r in R if 'ext' in r['k']['5']))
    o['wrong_j8_survivors_under_true_prefix'] = sum(
        1 for r in R if any(any(v[:3] == r['truth'][:3] and v[3] != r['truth'][3] for v in c['v58'])
                            for c in r['k']['5']['classes']['main']))
    tp = [r for r in R if 'noTP' in r['k']['5']]
    o['noTP'] = dict(cases=len(tp), accepts=cp(sum(acc(r['k']['5']['noTP']) for r in tp), len(tp)),
                     nonempty=sum(r['k']['5']['noTP'].get('status') == 'ok' for r in tp))
    nt = [r for r in R if 'noT' in r['k']['5']]
    o['noT_stress'] = dict(cases=len(nt), wrong_accepts=cp(sum(acc(r['k']['5']['noT']) for r in nt), len(nt)),
                           wrong58_accepts=sum(acc(r['k']['5']['noT']) and wrong58(r['k']['5']['noT'], r['truth']) for r in nt),
                           nonempty=sum(r['k']['5']['noT'].get('status') == 'ok' for r in nt))
    # post-hoc j9-cautious rule (study's exploratory policy), fresh test
    cj9 = cfa = 0
    for r in A:
        s = r['k']['5']['main']
        sel = set(map(tuple, s['v58']))
        share = sum(1 for c in r['k']['5']['classes']['main'] if set(map(tuple, c['v58'])) & sel)
        if share > s['n_tied']:
            cfa += wrong58(s, r['truth'])
        else:
            cj9 += 1
            cfa += not s['correct']
    o['j9_cautious_posthoc'] = dict(j9_committed=cj9, false_accept=cp(cfa, len(R)))
    multi = [r for r in A if r['k']['5']['main']['n_classes'] > 1]
    o['accepted_multi_class_pools'] = dict(n=len(multi), truth_class_selected=sum(r['k']['5']['main']['correct'] for r in multi))
    o['by_n_gate'] = {}
    for lo, hi in [(2, 3), (4, 5), (6, 7), (8, 10), (11, 15)]:
        sub = [r for r in R if lo <= r['n_tcx'] - r['n_hm'] <= hi]
        a_ = [r for r in sub if acc(r['k']['5']['main'])]
        o['by_n_gate']['%d-%d' % (lo, hi)] = dict(n=len(sub), accept=len(a_), fa=sum(not r['k']['5']['main']['correct'] for r in a_),
                                                  fa58=sum(wrong58(r['k']['5']['main'], r['truth']) for r in a_))
    o['by_source'] = {}
    for s_ in sorted(set(r['src'] for r in R)):
        sub = [r for r in R if r['src'] == s_]
        a_ = [r for r in sub if acc(r['k']['5']['main'])]
        o['by_source'][s_] = dict(n=len(sub), accept=len(a_), fa=sum(not r['k']['5']['main']['correct'] for r in a_))
    return o


def stress(R):
    out = {}
    for m in sorted(set(r['m'] for r in R)):
        S = [r for r in R if r['m'] == m and not r['skipped']]
        A = [r for r in S if acc(r['main'])]
        out['m=%d' % m] = dict(
            cases=len(S), skipped=sum(1 for r in R if r['m'] == m and r['skipped']),
            all_meet_frozen_eligibility=all(r['n_tcx'] >= 4 and r['n_sc'] >= 2 and r['n_self'] >= 1 and r['n_gate'] >= 2 for r in S),
            truth_in_beam=cp(sum(r['truth_in_beam'] for r in S), len(S)),
            roles_with_wrong_prefix_survivors=cp(sum(r['wrong_prefix_survivors'] > 0 for r in S), len(S)),
            accept=cp(len(A), len(S)),
            false_accept=cp(sum(not r['main']['correct'] for r in A), len(S)),
            false_accept_wrong_j5_j8=cp(sum(wrong58(r['main'], r['truth']) for r in A), len(S)),
            wrong_selection_passing_floor_stopped_by_S=[dict(src=r['src'], g=r['g'], z=round(r['main']['z'], 2))
                                                        for r in S if r['main'].get('status') == 'ok' and not r['main']['correct']
                                                        and r['main']['z'] >= ZSTAR and not r['main']['agree']],
            wrong_selections=[dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], n_hm=r['n_hm'], z=round(r['main']['z'], 2),
                                   agree=r['main']['agree'], wrong58=wrong58(r['main'], r['truth']),
                                   wrong_prefix_survivors=r['wrong_prefix_survivors'])
                              for r in S if r['main'].get('status') == 'ok' and not r['main']['correct']])
    return out


def main():
    p = OUT/'rerun_records.jsonl'
    if p.exists():
        R = [json.loads(l) for l in open(p)]
        run = json.loads((OUT/'rerun_run.json').read_text())
        res = dict(note='verifier rerun: 76 evaluation-source base-pool roles NOT in the study sample, new masks (salt 9), '
                        'frozen primary rule k=5, z*=2.0; independent rule implementation',
                   run=dict(done=run['done'], complement=run['complement'], seconds=run['seconds'],
                            sampling_check=run['sampling_check'], probe_sha256=run['probe_sha256']),
                   fresh=summarize(R))
        # pooled with the study's 100 (wrong j5..j8 commits only; same rule)
        E = [json.loads(l) for l in open(V.parent/'results/eval_records.jsonl')]
        se = summarize(E)
        k = se['false_accept_wrong_j5_j8']['k'] + res['fresh']['false_accept_wrong_j5_j8']['k']
        n = se['false_accept_wrong_j5_j8']['n'] + res['fresh']['false_accept_wrong_j5_j8']['n']
        na = se['accept']['k'] + res['fresh']['accept']['k']
        kf = se['false_accept']['k'] + res['fresh']['false_accept']['k']
        res['pooled_with_study_eval'] = dict(wrong_j5_j8_per_role=cp(k, n), wrong_j5_j8_per_accept=cp(k, na),
                                             any_wrong_per_accept=cp(kf, na),
                                             study_recomputed=dict(accept=se['accept']['k'], fa=se['false_accept']['k'],
                                                                   fa58=se['false_accept_wrong_j5_j8']['k']))
        (OUT/'rerun_summary.json').write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1)[:9000])
    p = OUT/'stress_eligible_records.jsonl'
    if p.exists():
        R = [json.loads(l) for l in open(p)]
        res = dict(note='verifier stress: eval-source roles truncated to exactly m gate frames with n_tcx >= 4 kept '
                        '(meets the frozen eligibility n_tcx>=4, n_gate>=2); frozen primary rule k=5, z*=2.0; new masks',
                   pool_size=next((r['pool_size'] for r in R if not r['skipped']), None), summary=stress(R))
        S = [r for r in R if not r['skipped']]
        A = [r for r in S if acc(r['main'])]
        w58 = [r for r in A if wrong58(r['main'], r['truth'])]
        res['pooled_m2_m3'] = dict(
            runs=len(S), distinct_roles=len(set((r['src'], r['g']) for r in S)),
            accept=cp(len(A), len(S)), wrong_j5_j8_accepts=cp(len(w58), len(S)),
            wrong_j5_j8_among_accepts=cp(len(w58), len(A)),
            any_false_accept=cp(sum(not r['main']['correct'] for r in A), len(S)),
            distinct_roles_with_wrong_j5_j8_accept=sorted(set('%s/%d' % (r['src'], r['g']) for r in w58)),
            wrong_j5_j8_accept_rows=[dict(src=r['src'], g=r['g'], m=r['m'], n_tcx=r['n_tcx'], n_hm=r['n_hm'],
                                          z=round(r['main']['z'], 2), agree=r['main']['agree'],
                                          wrong_prefix_survivors=r['wrong_prefix_survivors'],
                                          truth_in_beam=r['truth_in_beam']) for r in w58],
            note='m=2 and m=3 runs are truncations of the same 30 roles, so runs are not independent')
        # eval + fresh rerun, by n_gate band (natural roles)
        E = [json.loads(l) for l in open(V.parent/'results/eval_records.jsonl')]
        F = [json.loads(l) for l in open(OUT/'rerun_records.jsonl')] if (OUT/'rerun_records.jsonl').exists() else []
        band = {}
        for name, lo, hi in (('n_gate_2_3', 2, 3), ('n_gate_ge_4', 4, 15)):
            sub = [r for r in E + F if lo <= r['n_tcx'] - r['n_hm'] <= hi]
            a_ = [r for r in sub if acc(r['k']['5']['main'])]
            band[name] = dict(roles=len(sub), study_eval=sum(1 for r in E if lo <= r['n_tcx'] - r['n_hm'] <= hi),
                              accept=len(a_), wrong_j5_j8=cp(sum(wrong58(r['k']['5']['main'], r['truth']) for r in a_), len(sub)),
                              roles_with_wrong_prefix_survivors=sum(
                                  1 for r in sub if any(sv > 0 for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix'])
                                                        if b != r['truth'][:3])))
        res['natural_roles_eval_plus_rerun_by_n_gate'] = band
        (OUT/'stress_eligible_summary.json').write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
