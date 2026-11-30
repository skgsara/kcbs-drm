"""Adversarial re-check of the A3.H beam study from its stored receipts (no decoding, no probe).

    python3 work/a3h/beam/verify/recheck.py      # -> verify/recheck.json

Reads only files inside work/a3h/beam/results (jsonl rows, per-case npz stores, cases.npz labels).
Truth (cases.npz mask) is used here only to score, exactly as in the study.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
B = HERE.parent
R = B/'results'
sys.path.insert(0, str(B))


def rows(name):
    p = R/name
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


# tie_key / code_of copied from a3hlib (to avoid importing the probe stack)
_FNV = np.uint64(0x100000001b3)


def tie_key(prefix, seed):
    prefix = np.asarray(prefix, np.uint64)
    k = np.full(len(prefix), np.uint64(0xcbf29ce484222325) ^ np.uint64(seed), np.uint64)
    with np.errstate(over='ignore'):
        for i in range(prefix.shape[1]):
            k = (k ^ prefix[:, i]) * _FNV
            k ^= k >> np.uint64(29)
    return k


def code_of(prefix):
    prefix = np.asarray(prefix, np.uint64)
    c = np.zeros(len(prefix), np.uint64)
    for i in range(prefix.shape[1]):
        c = (c << np.uint64(8)) | prefix[:, i]
    return c


def decode_codes(code, n):
    out = np.zeros((len(code), n), np.int64)
    c = code.copy()
    for i in range(n - 1, -1, -1):
        out[:, i] = (c & np.uint64(255)).astype(np.int64)
        c = c >> np.uint64(8)
    return out


Z = np.load(R/'cases.npz')
cases = json.loads((R/'cases.json').read_text())['rows']
out = {}

# ---------------------------------------------------------------- 1. condition-B Stage-2 ranks from the npz stores
# Condition B: sec = 0 for every candidate, tie = tie_key(cand, 7919*id). Recompute the beam from stored scores.
condB = {}
for r in rows('e2e_B_s2.jsonl') + rows('e2e_B.jsonl'):
    cid = r['id']
    if cid in condB:
        continue
    row = cases[cid]
    truth = Z['mask'][row['gid']][row['role']].astype(np.int64)
    z = np.load(R/'cases'/('B_case%d.npz' % cid))
    seed = 7919*cid
    parents = None
    ranks = []
    keptsets = []
    for t in range(3):
        code = z['s2_step%d_code' % t]
        sc = z['s2_step%d_score' % t].astype(np.float64)      # stored = -score (lower better)
        n = 6 + t
        cand = decode_codes(code, n)
        tie = tie_key(cand, seed)
        o = np.lexsort((tie, np.zeros(len(sc)), sc))
        tcode = code_of(truth[None, :n])[0]
        pos = np.flatnonzero(code[o] == tcode)
        ranks.append(int(pos[0]) + 1 if len(pos) else None)
        keptsets.append(code[o[:256]])
    # tie group of the final step
    code = z['s2_step2_code']; sc = z['s2_step2_score'].astype(np.float64)
    best = sc.min()
    top_tie = int((sc == best).sum())
    tcode = code_of(truth[None, :8])[0]
    ti = np.flatnonzero(code == tcode)
    truth_in_top_tie = bool(len(ti) and sc[ti[0]] == best)
    # exactness of nested sub-simulation at B'=64: is the sub-beam's j6 kept set inside the main run's j6 kept set?
    code0, s0 = z['s2_step0_code'], z['s2_step0_score'].astype(np.float64)
    cand0 = decode_codes(code0, 6)
    o0 = np.lexsort((tie_key(cand0, seed), np.zeros(len(s0)), s0))
    k0 = code0[o0[:64]]
    code1, s1 = z['s2_step1_code'], z['s2_step1_score'].astype(np.float64)
    idx = np.flatnonzero(np.isin(code1 >> np.uint64(8), k0))
    cand1 = decode_codes(code1[idx], 7)
    o1 = idx[np.lexsort((tie_key(cand1, seed), np.zeros(len(idx)), s1[idx]))]
    k1_small = code1[o1[:64]]
    k1_big = keptsets[1]
    missing = int((~np.isin(k1_small, k1_big)).sum())
    condB[cid] = dict(n_lr=r['n_lr'], ranks_by_step_recomputed=ranks, jsonl_ranks=[s.get('truth_rank') for s in r['stage2']['steps']],
                      final_rank_jsonl=r['stage2']['truth_final_rank'], top_tie_group=top_tie, truth_in_top_tie=truth_in_top_tie,
                      B64_subbeam_j6_members_not_in_main_j6_beam=missing)
out['condition_B_stage2_recomputed'] = condB
fr = [v['ranks_by_step_recomputed'][2] if v['ranks_by_step_recomputed'][2] and v['ranks_by_step_recomputed'][2] <= 256 else None
      for v in condB.values()]
out['condition_B_summary'] = dict(
    final_ranks=sorted([x for x in fr if x is not None]), lost=sum(1 for x in fr if x is None),
    top2=sum(1 for x in fr if x is not None and x <= 2), top4=sum(1 for x in fr if x is not None and x <= 4),
    truth_in_top_tie=sum(v['truth_in_top_tie'] for v in condB.values()),
    tie_group_sizes_where_truth_ties_first=sorted(v['top_tie_group'] for v in condB.values() if v['truth_in_top_tie']),
    roles_where_B64_subsim_is_not_exact=sum(1 for v in condB.values() if v['B64_subbeam_j6_members_not_in_main_j6_beam'] > 0),
    n=len(condB))

# ---------------------------------------------------------------- 2. condition-A Stage-2: loss step + sub-sim exactness
condA = {}
for f in ('e2e_A.jsonl', 'e2e_A_s2.jsonl'):
    for r in rows(f):
        cid = r['id']
        row = cases[cid]
        truth = Z['mask'][row['gid']][row['role']].astype(np.int64)
        s1r = r['stage1']['truth_final_rank']
        z = np.load(R/'cases'/('A_case%d.npz' % cid))
        entered = s1r is not None and s1r <= 32
        lost_step = None
        stored_children = []
        for t in range(4):
            code = z['s2_step%d_code' % t]
            tc = code_of(truth[None, :5 + t])[0]
            stored_children.append(bool((code == tc).any()))
            st = r['stage2']['steps'][t]
            if entered and lost_step is None and not st.get('survives', False):
                lost_step = st['step']
        # P1=1 sub-sim claims survival at j4 (if truth is Stage-1 rank 1); was the truth's j5 child ever scored?
        p1 = r['stage2']['sim'].get('P1_B256', {}).get('survival')
        artefact = None
        if p1 is not None:
            for t in range(3):
                if p1[t] and not p1[t + 1] and not stored_children[t + 1]:
                    artefact = 'P1_B256 sim keeps truth at %s but its children at step %d were never scored by the main run' % (
                        r['stage2']['steps'][t]['step'], t + 1)
                    break
        condA[cid] = dict(role=r['role'], stage1_rank=s1r, entered_stage2=entered, lost_at=lost_step,
                          truth_code_scored_per_step=stored_children, P1_B256_sim=p1, P1_sim_artefact=artefact)
out['condition_A_stage2'] = condA
ent = [v for v in condA.values() if v['entered_stage2']]
from collections import Counter
out['condition_A_stage2_summary'] = dict(entered=len(ent), lost=sum(1 for v in ent if v['lost_at']),
                                         lost_by_role_step=Counter('role%d_%s' % (v['role'], v['lost_at']) for v in ent),
                                         P1_sim_artefacts=sum(1 for v in condA.values() if v['P1_sim_artefact']))

# ---------------------------------------------------------------- 3. Stage-4 decisions recomputed from s4 npz
def decide(parts, truth, role, j10_free):
    M = np.concatenate([p[0] for p in parts]).astype(np.int64)
    prev = np.concatenate([p[1] for p in parts]).astype(np.float64)
    slf = np.concatenate([p[2] for p in parts]).astype(np.float64)
    keys = np.concatenate([p[3] for p in parts])
    uk, first = np.unique(keys, return_index=True)
    cp, cs = prev[first], slf[first]
    cmp = np.ones(11, np.int64)*255
    if role != 3:
        cmp[10] = (0xff << j10_free) & 0xff
    teq = ((M & cmp) == (truth & cmp)).all(1)
    tkey = keys[np.flatnonzero(teq)[0]] if teq.any() else None
    sel = int(np.argmax(cp))
    others = np.arange(len(uk)) != sel
    if np.isnan(cs[sel]):
        dec = 'abstain_noself'
    elif others.any() and not (cs[sel] > np.nanmax(np.where(others, cs, -np.inf))):
        dec = 'abstain'
    else:
        dec = 'accept'
    # self rank of the prev-selected class; rank correlation of prev and self over classes
    srank = None if np.isnan(cs[sel]) else int((cs > cs[sel]).sum()) + 1
    ok = ~np.isnan(cs)
    rho = None
    if ok.sum() > 2:
        a = np.argsort(np.argsort(cp[ok])); b = np.argsort(np.argsort(cs[ok]))
        rho = float(np.corrcoef(a, b)[0, 1])
    return dict(n_classes=int(len(uk)), decision=dec, selected_is_truth=bool(tkey is not None and uk[sel] == tkey),
                truth_in_pool=bool(tkey is not None), selected_self_rank=srank, spearman_prev_self=rho)


s4 = {}
specs = [('e2e_A.jsonl', 'A_case%d_s4.npz', 4, False), ('e2e_B.jsonl', 'B_case%d_s4.npz', 1, False),
         ('e2e_B_k2.jsonl', 'B_case%d_k2_s4.npz', 2, False), ('e2e_A_null.jsonl', 'A_case%d_null_s4.npz', 4, True),
         ('e2e_B_null.jsonl', 'B_case%d_null_s4.npz', 1, True)]
for f, pat, K, null in specs:
    for r in rows(f):
        cid = r['id']
        row = cases[cid]
        truth = Z['mask'][row['gid']][row['role']].astype(np.int64)
        j10_free = r['stage4']['j10_fine_gain_bits_unresolved']
        z = np.load(R/'cases'/(pat % cid))
        parts = {}
        for k in z.files:
            i = int(k.split('_')[0][1:])
            parts.setdefault(i, {})[k.split('_')[1]] = z[k]
        blind = [(parts[i]['masks'], parts[i]['prev'], parts[i]['self'], parts[i]['keys']) for i in sorted(parts) if i < K]
        diag = [(parts[i]['masks'], parts[i]['prev'], parts[i]['self'], parts[i]['keys']) for i in sorted(parts)]
        tag = '%s%s_%d' % (f.split('.')[0], '', cid)
        res = dict(n_lr=r['n_lr'], wrong_survivors_per_prefix=[p['n_survivors'] for p in r['stage4']['prefixes']])
        res['blind'] = decide(blind, truth, row['role'], j10_free) if blind else dict(decision='abstain_nosurvivor', n_classes=0)
        res['jsonl_blind'] = r['decision']['decision'] + ('' if r['decision']['decision'] == 'accept' else ':' + r['decision']['reason'])
        if len(diag) > len(blind):
            res['with_truth_prefix'] = decide(diag, truth, row['role'], j10_free)
            res['jsonl_with_truth_prefix'] = r.get('outcome_with_truth_prefix')
        s4[tag] = res
out['stage4_recomputed'] = s4

# decision census
cen = dict(total=0, vacuous_no_survivor=0, vacuous_no_self_pair=0, truth_absent_nonvacuous=0, truth_present_nonvacuous=0,
           accepts=0, wrong_accepts=0)
for tag, v in s4.items():
    for k in ('blind', 'with_truth_prefix'):
        if k not in v:
            continue
        if k == 'with_truth_prefix' and v['blind'].get('truth_in_pool'):
            continue
        d = v[k]
        cen['total'] += 1
        if d['decision'] == 'abstain_nosurvivor':
            cen['vacuous_no_survivor'] += 1
            continue
        if d['decision'] == 'abstain_noself':
            cen['vacuous_no_self_pair'] += 1
            continue
        if d['truth_in_pool']:
            cen['truth_present_nonvacuous'] += 1
        else:
            cen['truth_absent_nonvacuous'] += 1
        if d['decision'] == 'accept':
            cen['accepts'] += 1
            cen['wrong_accepts'] += int(not d['selected_is_truth'])
out['decision_census'] = cen

# baseline for the accept rule: if prev and self were unrelated, P(top-prev class is also top-self) = 1/n
absent = [(t, v['blind']) for t, v in s4.items() if v['blind'].get('decision') in ('accept', 'abstain') and not v['blind']['truth_in_pool']]
out['accept_rule_baseline_truth_absent'] = dict(
    pools=[dict(tag=t, n_classes=d['n_classes'], selected_self_rank=d['selected_self_rank'], spearman_prev_self=d['spearman_prev_self'])
           for t, d in absent],
    expected_wrong_accepts_if_prev_self_independent=round(sum(1/d['n_classes'] for _, d in absent), 3),
    n_pools=len(absent))
(HERE/'recheck.json').write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
print(json.dumps({k: out[k] for k in ('condition_B_summary', 'condition_A_stage2_summary', 'decision_census',
                                      'accept_rule_baseline_truth_absent')}, indent=1, default=str))
for t, v in s4.items():
    print(t, v['n_lr'], v['blind'], v['jsonl_blind'], v.get('with_truth_prefix'), v.get('jsonl_with_truth_prefix'))
