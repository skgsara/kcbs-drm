"""Aggregate the A3.H blind pure-HQ pipeline runs into results/summary.json.

    python3 work/a3h/beam/summarize.py
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
R = HERE/'results'


def load(name):
    p = R/name
    if not p.exists():
        return []
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    seen = {}
    for r in rows:                      # keep the last run of each case
        seen[r['id']] = r
    return list(seen.values())


def rate(k, n):
    return dict(k=int(k), n=int(n), frac=round(k/n, 3) if n else None)


def outcomes(rows, key='outcome'):
    rows = [r for r in rows if key in r]
    n = len(rows)
    c = Counter(r[key] for r in rows)
    acc = c['exact'] + c['wrong_accept']
    return dict(n_cases=n, counts=dict(c), exact_role_rate=rate(c['exact'], n), coverage=rate(acc, n),
                false_accept_rate=rate(c['wrong_accept'], acc) if acc else dict(k=0, n=0, frac=None))


def stage1_block(rows):
    rows = [r for r in rows if 'steps' in r.get('stage1', {})]
    if not rows:
        return None
    out = dict(n=len(rows))
    for B in ('B64', 'B128', 'B256'):
        sv = [r['stage1']['sim_survival_by_B'].get(B) for r in rows if B in r['stage1']['sim_survival_by_B']]
        if sv:
            out['survive_all_steps_' + B] = rate(sum(all(s) for s in sv), len(sv))
            out['survive_per_step_' + B] = [int(sum(s[t] for s in sv)) for t in range(4)]
    fr = [r['stage1']['truth_final_rank'] for r in rows]
    out['truth_final_rank'] = fr
    for P in (1, 4, 16, 32):
        out['truth_in_top%d' % P] = rate(sum(1 for x in fr if x is not None and x <= P), len(fr))
    out['lost_steps'] = Counter(next((s['step'] for s in r['stage1']['steps'] if not s['survives']), 'none')
                                for r in rows)
    out['seconds_median'] = float(np.median([r['stage1']['seconds'] for r in rows]))
    return out


def stage2_block(rows):
    rows = [r for r in rows if 'stage2' in r]
    if not rows:
        return None
    out = dict(n=len(rows))
    keys = sorted({k for r in rows for k in r['stage2']['sim']}, key=lambda k: (int(k.split('_')[0][1:]), int(k.split('_')[1][1:])))
    sim = {}
    for k in keys:
        sv = [r['stage2']['sim'][k] for r in rows if k in r['stage2']['sim']]
        nstep = len(sv[0]['survival'])
        sim[k] = dict(n=len(sv), survive_per_step=[int(sum(s['survival'][t] for s in sv)) for t in range(nstep)],
                      survive_all=int(sum(all(s['survival']) for s in sv)),
                      final_rank=[s['final_rank'] for s in sv])
        for K in (1, 2, 4, 8, 16, 32):
            sim[k]['truth_in_top%d' % K] = int(sum(1 for s in sv if s['final_rank'] is not None and s['final_rank'] <= K))
    out['sim'] = sim
    # per-step truth sibling ranks where the truth's parent was in the beam (main run)
    st = {}
    for r in rows:
        for s in r['stage2']['steps']:
            if s.get('truth_sibling_rank') is not None:
                st.setdefault(s['step'], []).append(s['truth_sibling_rank'])
    out['truth_sibling_rank_by_step'] = {k: dict(n=len(v), median=float(np.median(v)), top1=sum(x == 1 for x in v),
                                                 top16=sum(x <= 16 for x in v), values=v) for k, v in st.items()}
    out['seconds_median'] = float(np.median([r['stage2']['seconds'] for r in rows]))
    return out


def stage4_block(rows):
    rows = [r for r in rows if 'stage4' in r]
    if not rows:
        return None
    out = dict(n=len(rows))
    per = []
    for r in rows:
        for p in r['stage4']['prefixes'] + ([r['stage4']['truth_prefix_diag']] if 'truth_prefix_diag' in r['stage4'] else []):
            per.append(dict(id=r['id'], n_lr=p['n_lr'], n_enumerated=p['n_enumerated'], n_survivors=p['n_survivors'],
                            is_truth_prefix=p['is_truth_prefix'], diag=p.get('label_side_diagnostic', False),
                            seconds=p['seconds'], within=p.get('truth_within_own_prefix')))
    out['prefixes'] = per
    tw = [p['within'] for p in per if p['within'] and p['within'].get('truth_in_part')]
    out['truth_within_own_prefix'] = dict(n=len(tw), prev_rank1=sum(t['truth_prev_rank'] == 1 for t in tw),
                                          self_rank1=sum(t['truth_self_rank'] == 1 for t in tw),
                                          both_rank1=sum(t['truth_prev_rank'] == 1 and t['truth_self_rank'] == 1 for t in tw),
                                          rows=tw)
    wt = [r for r in rows if 'decision_with_truth_prefix' in r]
    out['with_truth_prefix_outcomes'] = outcomes(wt, 'outcome_with_truth_prefix')
    out['with_truth_prefix_rows'] = [dict(id=r['id'], n_lr=r['n_lr'], outcome=r['outcome_with_truth_prefix'],
                                          n_classes=r['decision_with_truth_prefix'].get('n_classes'),
                                          truth_prev_rank=r['decision_with_truth_prefix'].get('truth_prev_rank'),
                                          truth_self_rank=r['decision_with_truth_prefix'].get('truth_self_rank'),
                                          reason=r['decision_with_truth_prefix'].get('reason'))
                                     for r in wt]
    out['seconds_median'] = float(np.median([r['stage4']['seconds'] for r in rows]))
    return out


def tie_groups(rows, cond):
    """End of Stage 2: size of the top tie group and the truth's rank among DISTINCT scores (candidates
    whose exact determined bins score identically, mostly because the last byte's low bits are not yet
    consumed by any finished band).  Read from the per-step stores in results/cases/*.npz."""
    import sys
    sys.path.insert(0, str(HERE))
    from a3hlib import code_of
    out = []
    for r in rows:
        if 'stage2' not in r:
            continue
        f = R/'cases'/('%s_case%d%s.npz' % (cond, r['id'], '_null' if r.get('null') else ''))
        if not f.exists():
            continue
        z = np.load(f)
        last = max(int(k.split('_')[1][4:]) for k in z.files if k.startswith('s2_step'))
        code, sc = z['s2_step%d_code' % last], -z['s2_step%d_score' % last].astype(np.float64)
        pos = {int(c): k for k, c in enumerate(code)}
        fin = z['final2']
        s = np.array([sc[pos[int(c)]] for c in code_of(fin)])
        rk = r['stage2']['truth_final_rank']
        u = np.unique(-s)
        out.append(dict(id=r['id'], n_lr=r['n_lr'], top_tie_group=int((s == s[0]).sum()), truth_rank=rk,
                        truth_distinct_score_rank=int(np.searchsorted(u, -s[rk - 1])) + 1 if rk else None,
                        truth_tie_group=int((s == s[rk - 1]).sum()) if rk else None))
    return dict(rows=out, truth_in_top_tie_group=sum(1 for x in out if x['truth_distinct_score_rank'] == 1),
                truth_distinct_rank_le4=sum(1 for x in out if x['truth_distinct_score_rank'] and x['truth_distinct_score_rank'] <= 4),
                n=len(out))


def case_rows(rows):
    out = []
    for r in rows:
        d = r.get('decision', {})
        out.append(dict(id=r['id'], role=r['role'], source=r['source'], n_lr=r['n_lr'], n_scored=r['n_scored_truth'],
                        n_self_pairs=r['n_self_pairs_truth'], stage1_rank=r['stage1'].get('truth_final_rank'),
                        stage2_rank=r.get('stage2', {}).get('truth_final_rank'), lost=r.get('truth_lost_at'),
                        outcome=r.get('outcome'), n_classes=d.get('n_classes'), reason=d.get('reason'),
                        outcome_with_truth_prefix=r.get('outcome_with_truth_prefix'), seconds=r['seconds']))
    return out


def main():
    S = {}
    A3 = load('e2e_A.jsonl')
    A2 = load('e2e_A_s2.jsonl')
    B2 = load('e2e_B_s2.jsonl')
    B4 = load('e2e_B.jsonl') + load('e2e_B_k2.jsonl')
    A1only = load('e2e_A_s1.jsonl')
    An = load('e2e_A_null.jsonl')
    Bn = load('e2e_B_null.jsonl')
    S['condition_A_end_to_end'] = dict(oracle='reference role r-1 = true role r-1 (ORACLE)', cases=case_rows(A3),
                                       outcomes=outcomes(A3), lost=Counter(r.get('truth_lost_at') for r in A3),
                                       stage1=stage1_block(A3), stage2=stage2_block(A3), stage4=stage4_block(A3),
                                       seconds_total=round(sum(r['seconds'] for r in A3), 1))
    S['condition_A_role2_stage1_2'] = dict(cases=case_rows(A2), lost=Counter(r.get('truth_lost_at') for r in A2),
                                           stage1=stage1_block(A2), stage2=stage2_block(A2),
                                           seconds_total=round(sum(r['seconds'] for r in A2), 1))
    S['condition_A_stage1_all'] = stage1_block(A3 + A2 + A1only)
    Bs2 = list({r['id']: r for r in B2 + B4}.values())          # case 267 ran twice (Stage-2 identical)
    S['condition_B_stage2'] = dict(oracle='none beyond broadcast', cases=case_rows(Bs2), stage2=stage2_block(Bs2),
                                   seconds_total=round(sum(r['seconds'] for r in B2 + B4), 1))
    S['condition_B_stage2']['tie_groups'] = tie_groups(Bs2, 'B')
    S['condition_A_end_to_end']['stage2_tie_groups'] = tie_groups(A3, 'A')
    S['condition_B_end_to_end'] = dict(cases=case_rows(B4), outcomes=outcomes(B4), stage4=stage4_block(B4),
                                       lost=Counter(r.get('truth_lost_at') for r in B4))
    S['null_A'] = dict(cases=case_rows(An), outcomes=outcomes(An),
                       accepts=sum(1 for r in An if r.get('decision', {}).get('decision') == 'accept'),
                       accepted_truth=sum(1 for r in An if r.get('outcome') == 'exact'))
    S['null_B'] = dict(cases=case_rows(Bn), outcomes=outcomes(Bn),
                       accepts=sum(1 for r in Bn if r.get('decision', {}).get('decision') == 'accept'),
                       accepted_truth=sum(1 for r in Bn if r.get('outcome') == 'exact'))
    allrows = A3 + A2 + B2 + B4 + A1only + An + Bn
    S['compute_seconds_total'] = round(sum(r['seconds'] for r in allrows), 1)
    sweep = json.loads((R/'stage1_sweep.json').read_text()) if (R/'stage1_sweep.json').exists() else None
    tun = json.loads((R/'tune_stage2.json').read_text()) if (R/'tune_stage2.json').exists() else None
    S['compute_accounting_seconds'] = dict(
        pipeline_rows=S['compute_seconds_total'],
        stage2_tuning=tun['seconds'] if tun else None,
        stage1_sweep_single_process=sweep['seconds'] if sweep else None,
        pilots_in_results_pilot=257, case86_stopped_no_row=684, small_diagnostics_and_checks=70,
        note='pilots, case 86 and diagnostics are wall-clock estimates from the session log, not receipts')
    S['compute_accounting_seconds']['total'] = round(sum(v for v in S['compute_accounting_seconds'].values()
                                                         if isinstance(v, (int, float))), 1)
    if sweep:
        S['stage1_fill_validity_sweep'] = sweep['summary']
    dbc = R/'det_bins_check.json'
    if dbc.exists():
        S['det_bins_check'] = json.loads(dbc.read_text())
    tune = R/'tune_stage2.json'
    if tune.exists():
        S['stage2_tuning'] = json.loads(tune.read_text())['summary']
    (R/'summary.json').write_text(json.dumps(S, indent=1, default=str))
    print(json.dumps({k: (v.get('outcomes') if isinstance(v, dict) and 'outcomes' in v else None) for k, v in S.items()}, indent=1))


if __name__ == '__main__':
    main()
