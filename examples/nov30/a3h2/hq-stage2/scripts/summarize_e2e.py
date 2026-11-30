"""Summaries of the end-to-end runs, the floor calibration and Clopper-Pearson bounds.

    python3 work/a3h2/hq-stage2/scripts/summarize_e2e.py calibrate   -> results/floor.json (tuning only)
    python3 work/a3h2/hq-stage2/scripts/summarize_e2e.py summary     -> results/e2e_summary.json
'with_floor' outcomes are recomputed here from the no-floor decisions and results/floor.json (the tuning runs ran
before the floor existed; for evaluation runs this equals the outcome as run, which is checked).
Floor rule (protocol.md): floor = 95th percentile (numpy linear) of W, where W = the selected (highest-prev)
class's prev in every tuning pool that does NOT contain the truth prefix: truth-removed pools, pools whose
Stage 2 did not hand the truth on, and null-reference runs.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import beta

STUDY = Path(__file__).resolve().parent.parent
R = STUDY/'results'


def _floored(dec, outc, floor):
    """outcome with the calibrated floor applied to a no-floor decision (tuning runs ran before calibration)."""
    if floor is None or outc != 'exact' and outc != 'wrong_accept':
        return outc
    return 'abstain' if dec.get('selected_prev') is not None and dec['selected_prev'] < floor else outc


def load(name):
    p = R/name
    if not p.exists():
        return []
    fl = R/'floor.json'
    floor = json.loads(fl.read_text())['floor'] if fl.exists() else None
    rows, seen = [], set()
    for l in open(p):
        d = json.loads(l)
        if d['id'] not in seen:
            seen.add(d['id'])
            d['outcome_run'] = d['outcome']
            d['outcome'] = _floored(d['decision_nofloor'], d['outcome_nofloor'], floor)
            if d['removed']:
                d['removed']['outcome'] = _floored(d['removed']['decision_nofloor'], d['removed']['outcome_nofloor'], floor)
            rows.append(d)
    return rows


def cp_upper(k, n, a=0.05):
    if n == 0:
        return None
    return 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))


def prefix_absent_prevs(rows, null_rows):
    W = []
    for d in rows:
        if d['truth_prefix_handed_on']:
            if d['removed'] and d['removed']['decision_nofloor'].get('selected_prev') is not None:
                W.append(d['removed']['decision_nofloor']['selected_prev'])
        elif d['decision_nofloor'].get('selected_prev') is not None:
            W.append(d['decision_nofloor']['selected_prev'])
    for d in null_rows:
        if d['decision_nofloor'].get('selected_prev') is not None:
            W.append(d['decision_nofloor']['selected_prev'])
    return W


def tally(rows, key):
    c = dict(exact=0, wrong_accept=0, abstain=0)
    for d in rows:
        c[d[key]] += 1
    return c


def block(rows, null_rows, floor_key):
    """floor_key: 'outcome' (with floor) or 'outcome_nofloor'."""
    out = dict(n_roles=len(rows))
    out['main'] = tally(rows, floor_key)
    out['main']['truth_prefix_handed_on'] = sum(d['truth_prefix_handed_on'] for d in rows)
    rem = [d['removed'] for d in rows if d['removed']]
    absent_main = [d for d in rows if not d['truth_prefix_handed_on']]
    k_rem = sum(1 for x in rem if x[floor_key] == 'wrong_accept')
    k_abs = sum(1 for d in absent_main if d[floor_key] == 'wrong_accept')
    out['truth_prefix_removed'] = dict(n=len(rem), wrong_accept=k_rem, cp95_upper=cp_upper(k_rem, len(rem)))
    out['truth_prefix_absent_in_main'] = dict(n=len(absent_main), wrong_accept=k_abs)
    nn = tally(null_rows, floor_key) if null_rows else None
    out['null_wrong_reference'] = None if nn is None else dict(n=len(null_rows), **nn,
                                                              accept_cp95_upper=cp_upper(nn['exact'] + nn['wrong_accept'], len(null_rows)))
    k_wrong = out['main']['wrong_accept']
    n_acc = out['main']['exact'] + k_wrong
    out['main']['false_accepts_per_accept'] = None if n_acc == 0 else k_wrong / n_acc
    out['main']['wrong_accept_cp95_upper_per_role'] = cp_upper(k_wrong, len(rows))
    allk = k_wrong + k_rem + (nn['exact'] + nn['wrong_accept'] if nn else 0)
    alln = len(rows) + len(rem) + (len(null_rows) if nn else 0)
    out['all_decisions_without_truth_or_any'] = dict(note='main + removed + null decisions; exact accepts in null runs counted as accepts under a wrong reference',
                                                    n=alln, accepts_wrong_or_null=allk)
    return out


def main():
    mode = sys.argv[1]
    if mode == 'calibrate':
        rows, nulls = load('e2e_tuning.jsonl'), load('e2e_tuning_null.jsonl')
        W = prefix_absent_prevs(rows, nulls)
        T = [d['decision_nofloor'].get('truth_prev_rank') and d['decision_nofloor'].get('selected_prev')
             for d in rows if d['outcome_nofloor'] == 'exact']
        floor = float(np.quantile(W, 0.95)) if W else None
        res = dict(rule='floor = 95th percentile (numpy linear) of W', W=sorted(W), n_W=len(W), floor=floor,
                   truth_selected_prev_in_exact_accepts=sorted(T),
                   tuning_exact_killed_by_floor=sum(1 for t in T if floor is not None and t < floor),
                   tuning_ids=[d['id'] for d in rows], tuning_null_ids=[d['id'] for d in nulls])
        (R/'floor.json').write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1))
    else:
        out = {}
        for split in ('tuning', 'evaluation'):
            rows, nulls = load('e2e_%s.jsonl' % split), load('e2e_%s_null.jsonl' % split)
            if not rows:
                continue
            o = dict(ids=[d['id'] for d in rows], null_ids=[d['id'] for d in nulls],
                     with_floor=block(rows, nulls, 'outcome'), without_floor=block(rows, nulls, 'outcome_nofloor'))
            o['stage2_truth_rank'] = [d['stage2_truth_rank'] for d in rows]
            o['stage2_defer_truth_rank'] = [d['stage2_defer_truth_rank'] for d in rows]
            o['n_lr'] = [d['n_lr'] for d in rows]
            o['per_role'] = [dict(id=d['id'], source=d['source'], n_lr=d['n_lr'], s2rank=d['stage2_truth_rank'],
                                  handed_on=d['truth_prefix_handed_on'], outcome=d['outcome'], outcome_nofloor=d['outcome_nofloor'],
                                  reason=d['decision'].get('reason'), selected_prev=d['decision'].get('selected_prev'),
                                  selected_self=d['decision'].get('selected_self'),
                                  sel_prev_margin=d['decision'].get('selected_prev_margin'),
                                  sel_self_margin=d['decision'].get('selected_self_margin'),
                                  n_classes=d['decision'].get('n_classes'), truth_prev_rank=d['truth_prev_rank'],
                                  truth_self_rank=d['truth_self_rank'],
                                  removed=None if not d['removed'] else d['removed']['outcome'],
                                  removed_nofloor=None if not d['removed'] else d['removed']['outcome_nofloor'],
                                  seconds=d['seconds'], seconds_stage2=d['seconds_stage2'],
                                  stage4_seconds=[p['seconds'] for p in d['stage4_prefixes']],
                                  survivors=[p['n_survivors'] for p in d['stage4_prefixes']]) for d in rows]
            o['null_per_role'] = [dict(id=d['id'], ref_gid=d['ref_gid'], outcome=d['outcome'], outcome_nofloor=d['outcome_nofloor'],
                                       selected_prev=d['decision'].get('selected_prev'), reason=d['decision'].get('reason'))
                                  for d in nulls]
            o['compute_seconds'] = round(sum(d['seconds'] for d in rows + nulls), 1)
            if split == 'evaluation':
                o['floor_as_run_matches_offline'] = all(d['outcome_run'] == d['outcome'] for d in rows + nulls)
            out[split] = o
        fl = R/'floor.json'
        out['floor'] = json.loads(fl.read_text())['floor'] if fl.exists() else None
        (R/'e2e_summary.json').write_text(json.dumps(out, indent=1))
        print(json.dumps({k: (v if k == 'floor' else {kk: v[kk] for kk in ('with_floor', 'without_floor', 'stage2_truth_rank')}) for k, v in out.items()}, indent=1))


if __name__ == '__main__':
    main()
