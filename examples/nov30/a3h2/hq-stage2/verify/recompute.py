"""Verifier: recompute the study's key numbers from its receipts and per-case pools, independently of its
summary scripts, and measure how informative its controls are.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/recompute.py   -> verify/results/recompute.json

Reads only work/a3h2/hq-stage2/results/* (receipts, e2e/*.npz pools), work/a3h/beam/results/cases.{npz,json}
(labels, sources) and work/a3h/beam/results/e2e_B*.jsonl (old Stage-4 timings).  No decoding.
LABELS (true mask) only locate the truth and score outcomes.
"""
import json
import os
from pathlib import Path

import numpy as np
from scipy.stats import beta

assert os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'
HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
R = STUDY/'results'
OUT = HERE/'results'
Z = np.load(ROOT/'work/a3h/beam/results/cases.npz')
ROWS = json.loads((ROOT/'work/a3h/beam/results/cases.json').read_text())['rows']


def jl(name):
    return [json.loads(l) for l in open(R/name)]


def cp_upper(k, n, a=0.05):
    return 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))


def surv(ranks, Ns=(1, 2, 4, 8, 16, 32, 64, 128, 256)):
    return [sum(1 for x in ranks if x is not None and x <= n) for n in Ns]


def pool(z, drop_truth=False):
    M, Pv, Sv, K = [], [], [], []
    ist = z['is_truth_prefix']
    for i in range(len(ist)):
        if drop_truth and ist[i]:
            continue
        if 'p%d_masks' % i in z:
            M.append(z['p%d_masks' % i].astype(np.int64)); Pv.append(z['p%d_prev' % i]); Sv.append(z['p%d_self' % i])
            K.append(z['p%d_keys' % i])
    if not M:
        return None
    M, Pv, Sv, K = map(np.concatenate, (M, Pv, Sv, K))
    uk, first, inv = np.unique(K, return_index=True, return_inverse=True)
    dev = float(max(np.abs(Pv - Pv[first][inv]).max(), np.nan_to_num(np.abs(Sv - Sv[first][inv])).max()))
    return dict(M=M, inv=inv, prev=Pv[first].astype(np.float64), self=Sv[first].astype(np.float64), dev=dev)


def analyse(c, truth, jf, floor):
    """Independent decision + diagnostics on one pool."""
    if c is None:
        return dict(n_classes=0, outcome_all_nofloor='abstain', outcome_all_floor='abstain',
                    outcome_top100_nofloor='abstain', outcome_top100_floor='abstain')
    cmp = np.full(11, 255, np.int64)
    cmp[10] = (0xff << jf) & 0xff
    teq = ((c['M'] & cmp) == (truth & cmp)).all(1)
    tcls = int(c['inv'][np.flatnonzero(teq)[0]]) if teq.any() else None
    pv, sf = c['prev'], c['self']
    n = len(pv)
    sel = int(np.argmax(pv))
    tied = np.flatnonzero(pv == pv[sel])
    d = dict(n_classes=n, selected_prev=float(pv[sel]), top_prev_tied=int(len(tied)), member_dev=c['dev'],
             truth_in_pool=tcls is not None, selected_is_truth=tcls is not None and sel == tcls,
             truth_among_top_prev_ties=bool(tcls is not None and tcls in tied.tolist()),
             selected_self_rank_all=None if np.isnan(sf[sel]) else int((sf > sf[sel]).sum()) + 1,
             prev_margin_float=float(pv[sel] - np.max(np.delete(pv, sel))) if n > 1 else None)
    top100 = np.argsort(-pv, kind='stable')[:100]
    d['selected_self_rank_top100'] = None if np.isnan(sf[sel]) else int((sf[top100] > sf[sel]).sum()) + 1
    if tcls is not None:
        d['truth_prev_rank'] = int((pv > pv[tcls]).sum()) + 1
        d['truth_self_rank'] = None if np.isnan(sf[tcls]) else int((sf > sf[tcls]).sum()) + 1
        d['truth_prev'] = float(pv[tcls])
    for rule in ('all', 'top100'):
        comp = np.ones(n, bool) if rule == 'all' else np.isin(np.arange(n), top100)
        comp[sel] = False
        selfok = (not np.isnan(sf[sel])) and (not comp.any() or sf[sel] > np.nanmax(np.where(comp, sf, -np.inf)))
        oc = 'abstain' if not selfok else ('exact' if d['selected_is_truth'] else 'wrong_accept')
        d['outcome_%s_nofloor' % rule] = oc
        d['outcome_%s_floor' % rule] = 'abstain' if (oc != 'abstain' and pv[sel] < floor) else oc
    # chance level of the self check: P(accept) if self were exchangeable among the compared classes
    d['chance_accept_all'] = 1.0/n
    d['chance_accept_top100'] = 1.0/min(n, 100)
    d['could_pass_floor'] = bool(pv[sel] >= floor)
    return d


def main():
    out = {}
    # ------------------------------------------------------------- 1. Stage-2 survival (tuning)
    s2 = {d['id']: d for d in jl('stage2_tuning.jsonl')}
    d2 = {d['id']: d for d in jl('stage2_d2_tuning.jsonl')}
    ids = list(s2)
    ranks = dict(base=[s2[i]['base']['truth_rank'] for i in ids],
                 tie=[s2[i]['base']['truth_rank_tie_inclusive'] for i in ids],
                 defer=[s2[i]['defer']['truth_rank'] for i in ids],
                 self025=[s2[i]['self']['lam0.25']['truth_rank'] for i in ids],
                 self050=[s2[i]['self']['lam0.50']['truth_rank'] for i in ids],
                 self100=[s2[i]['self']['lam1.00']['truth_rank'] for i in ids],
                 d224=[s2[i]['d224_top256']['truth_rank'] for i in ids],
                 d2=[d2[i]['d2_truth_rank'] for i in ids])
    out['stage2_tuning'] = dict(ids=ids, sources=sorted({ROWS[i]['source'] for i in ids}), ranks=ranks,
                                survival_N_1_2_4_8_16_32_64_128_256={k: surv(v) for k, v in ranks.items()},
                                base_first_N_reaching_10=[n for n, s in zip((1, 2, 4, 8, 16, 32, 64, 128, 256), surv(ranks['base'])) if s >= 10][:1],
                                pre_tcq_branch_frames_j5=[s2[i]['pre_tcq_branch_frames_j5'] for i in ids],
                                d2_stage2_seconds=[d2[i]['seconds'] for i in ids])
    # ------------------------------------------------------------- 2. floor
    fl = json.loads((R/'floor.json').read_text())
    floor = fl['floor']
    out['floor'] = dict(recorded=floor, recomputed=float(np.quantile(fl['W'], 0.95)), n_W=len(fl['W']), W_max=max(fl['W']))
    # ------------------------------------------------------------- 3. e2e: independent decisions on the stored pools
    e2e = {}
    for split in ('tuning', 'evaluation'):
        rows = jl('e2e_%s.jsonl' % split)
        nulls = jl('e2e_%s_null.jsonl' % split)
        # W recomputed from tuning rows (prefix-absent selected prev)
        per, ctrl = [], []
        mism = []
        for d in rows:
            cid = d['id']
            truth = Z['mask'][ROWS[cid]['gid']][1].astype(np.int64)
            z = np.load(R/'e2e'/('%s_case%d.npz' % (split, cid)))
            a = analyse(pool(z), truth, d['j10_free_bits'], floor)
            a.update(id=cid, source=d['source'], n_lr=d['n_lr'], s2rank=d['stage2_truth_rank'],
                     handed_on=d['truth_prefix_handed_on'],
                     recorded_outcome_nofloor=d['outcome_nofloor'], recorded_outcome_asrun=d['outcome'])
            if a['outcome_all_nofloor'] != d['outcome_nofloor']:
                mism.append((cid, 'main', a['outcome_all_nofloor'], d['outcome_nofloor']))
            per.append(a)
            if d['truth_prefix_handed_on']:
                b = analyse(pool(z, True), truth, d['j10_free_bits'], floor)
                b.update(id=cid, kind='removed', source=d['source'])
                if b['outcome_all_nofloor'] != d['removed']['outcome_nofloor']:
                    mism.append((cid, 'removed', b['outcome_all_nofloor'], d['removed']['outcome_nofloor']))
                ctrl.append(b)
            else:
                b = dict(a); b.update(kind='absent')
                ctrl.append(b)
        for d in nulls:
            cid = d['id']
            truth = Z['mask'][ROWS[cid]['gid']][1].astype(np.int64)
            z = np.load(R/'e2e'/('%s_case%d_null.npz' % (split, cid)))
            b = analyse(pool(z), truth, d['j10_free_bits'], floor)
            b.update(id=cid, kind='null', ref_gid=d['ref_gid'], ref_source=str(Z['src'][d['ref_gid']]),
                     target_source=d['source'])
            if b['outcome_all_nofloor'] != d['outcome_nofloor']:
                mism.append((cid, 'null', b['outcome_all_nofloor'], d['outcome_nofloor']))
            ctrl.append(b)

        def tal(lst, key):
            t = dict(exact=0, wrong_accept=0, abstain=0)
            for x in lst:
                t[x[key]] += 1
            return t
        res = dict(n_roles=len(per), handed_on=sum(x['handed_on'] for x in per),
                   s2rank=[x['s2rank'] for x in per],
                   primary_floor=tal(per, 'outcome_all_floor'), primary_nofloor=tal(per, 'outcome_all_nofloor'),
                   top100_floor=tal(per, 'outcome_top100_floor'), top100_nofloor=tal(per, 'outcome_top100_nofloor'),
                   exact_nofloor_ids=[x['id'] for x in per if x['outcome_all_nofloor'] == 'exact'],
                   exact_floor_ids=[x['id'] for x in per if x['outcome_all_floor'] == 'exact'],
                   mismatches_vs_recorded=mism,
                   max_class_member_dev=max([x['member_dev'] for x in per if 'member_dev' in x] + [0.0]))
        ho = [x for x in per if x['handed_on']]
        res['truth_prev_first_when_handed_on'] = sum(1 for x in ho if x['truth_prev_rank'] == 1)
        res['truth_selected_when_handed_on'] = sum(1 for x in ho if x['selected_is_truth'])
        res['truth_prev_first_but_tied'] = [x['id'] for x in ho if x['truth_prev_rank'] == 1 and x['top_prev_tied'] > 1]
        res['truth_self_rank1_when_handed_on'] = sum(1 for x in ho if x['truth_self_rank'] == 1)
        res['handed_on_n'] = len(ho)
        res['pool_classes_range'] = [min(x['n_classes'] for x in per), max(x['n_classes'] for x in per)]
        res['exact_nofloor_prevs'] = sorted(x['selected_prev'] for x in per if x['outcome_all_nofloor'] == 'exact')
        res['by_source'] = {}
        for x in per:
            b = res['by_source'].setdefault(x['source'], dict(n=0, handed_on=0, exact_nofloor=0, exact_floor=0, n_lr=[], n_classes=[]))
            b['n'] += 1; b['handed_on'] += int(x['handed_on']); b['exact_nofloor'] += int(x['outcome_all_nofloor'] == 'exact')
            b['exact_floor'] += int(x['outcome_all_floor'] == 'exact'); b['n_lr'].append(x['n_lr']); b['n_classes'].append(x['n_classes'])
        # controls
        cs = {}
        for kind in ('removed', 'absent', 'null'):
            L = [x for x in ctrl if x['kind'] == kind]
            if not L:
                continue
            cs[kind] = dict(n=len(L), ids=[x['id'] for x in L],
                            n_classes=[x['n_classes'] for x in L],
                            selected_prev=[round(x['selected_prev'], 4) for x in L],
                            could_pass_floor=sum(x['could_pass_floor'] for x in L),
                            selected_self_rank_all=[x['selected_self_rank_all'] for x in L],
                            selected_self_rank_top100=[x['selected_self_rank_top100'] for x in L],
                            wrong_primary_floor=sum(x['outcome_all_floor'] == 'wrong_accept' for x in L),
                            wrong_primary_nofloor=sum(x['outcome_all_nofloor'] == 'wrong_accept' for x in L),
                            wrong_top100_nofloor=sum(x['outcome_top100_nofloor'] == 'wrong_accept' for x in L),
                            wrong_top100_floor=sum(x['outcome_top100_floor'] == 'wrong_accept' for x in L),
                            accepts_any_null=sum(x['outcome_all_nofloor'] != 'abstain' for x in L),
                            expected_chance_accepts_primary=round(sum(x['chance_accept_all'] for x in L), 4),
                            expected_chance_accepts_top100=round(sum(x['chance_accept_top100'] for x in L), 4),
                            expected_chance_accepts_primary_floor=round(sum(x['chance_accept_all'] for x in L if x['could_pass_floor']), 4),
                            n_pools_le_100_classes=sum(1 for x in L if x['n_classes'] <= 100))
        res['controls'] = cs
        allc = [x for x in ctrl]
        res['controls_all'] = dict(n=len(allc), could_pass_floor=sum(x['could_pass_floor'] for x in allc),
                                   expected_chance_accepts_primary=round(sum(x['chance_accept_all'] for x in allc), 4),
                                   expected_chance_accepts_primary_floor=round(sum(x['chance_accept_all'] for x in allc if x['could_pass_floor']), 4),
                                   expected_chance_accepts_top100=round(sum(x['chance_accept_top100'] for x in allc), 4))
        res['truth_pools_chance_accept_primary'] = round(sum(1.0/x['n_classes'] for x in ho), 4)
        res['cp95'] = dict(wrong_per_role=cp_upper(0, len(per)), removed=cp_upper(0, len(cs['removed']['ids'])),
                           null=cp_upper(0, len(cs['null']['ids'])) if 'null' in cs else None,
                           handed_on_lower=None)
        k, n = res['handed_on'], res['n_roles']
        res['handed_on_cp95_two_sided'] = [float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0,
                                           float(beta.ppf(0.975, k + 1, n - k)) if k < n else 1.0]
        res['per_role'] = per
        res['control_pools'] = ctrl
        e2e[split] = res
    out['e2e'] = e2e
    # ------------------------------------------------------------- 4. split / sources
    ev = e2e['evaluation']
    out['split'] = dict(tuning_sources=sorted({ROWS[i]['source'] for i in ids}),
                        evaluation_sources=sorted({x['source'] for x in ev['per_role']}),
                        overlap=sorted({ROWS[i]['source'] for i in ids} & {x['source'] for x in ev['per_role']}),
                        evaluation_role1_cases_per_source={s: sum(1 for r in ROWS if r['role'] == 1 and r['source'] == s)
                                                           for s in sorted({r['source'] for r in ROWS if r['source'].startswith('eval/')})},
                        null_ref_sources={str(x['id']): x['ref_source'] for x in ev['control_pools'] if x['kind'] == 'null'},
                        note='eval/wangjaesan-02-seashore is track 02 of the same archive.org album '
                             '(wangjaesangyongumaktan-che1chip) as the five prior/wjs-* tuning tracks (01, 04, 07, 10, 13); '
                             'see work/phase1/streams/receipt.json input urls')
    # ------------------------------------------------------------- 5. probe receipts
    se = json.loads((R/'stage4_equiv.json').read_text())
    be = json.loads((R/'bench_enum.json').read_text())
    va = json.loads((R/'validate_enum.json').read_text())
    old = {}
    for f in ('e2e_B.jsonl', 'e2e_B_k2.jsonl'):
        for l in open(ROOT/'work/a3h/beam/results'/f):
            d = json.loads(l)
            for p in d['stage4']['prefixes']:
                old[p['prefix']] = p['seconds']
            if 'truth_prefix_diag' in d['stage4'] and isinstance(d['stage4']['truth_prefix_diag'], dict):
                tp = d['stage4']['truth_prefix_diag']
                if 'prefix' in tp:
                    old[tp['prefix']] = d['stage4'].get('truth_prefix_seconds')
    out['probe'] = dict(stage4_rows=[dict(prefix=x['prefix'], new=x['seconds_enum'], old_2proc=x['old_seconds_2proc'],
                                          old_in_beam_receipt=old.get(x['prefix']),
                                          wall_ratio=round(x['old_seconds_2proc']/x['seconds_enum'], 1),
                                          process_seconds_ratio=round(2*x['old_seconds_2proc']/x['seconds_enum'], 1),
                                          identical=x['identical_sets']) for x in se['rows']],
                        bench_us=be['enum_us_per_tuple'], bench_full_us=be['full_decode_us_per_frame'],
                        bench_ratio=round(be['full_decode_us_per_frame']/be['enum_us_per_tuple'], 1),
                        validate=dict(gate=(va['gate_n'], va['gate_mismatch']), pulses=(va['pulses_n'], va['pulses_mismatch']),
                                      score=(va['score_n'], va['score_maxabs']), pre=(va['pre_n'], va['pre_mismatch']),
                                      exhaustive=[(e['n'], e['mismatches']) for e in va['exhaustive']]),
                        note='validate_enum.json covers score mode with js=[5,6] (H=176) and [5,6,7] (H=200) only; '
                             'the 4-byte score mode js=[5,6,7,8] at H=224 that d2 uses for its final ranking is not in it')
    (OUT/'recompute.json').write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    # short print
    for split in ('tuning', 'evaluation'):
        e = e2e[split]
        print(split, {k: e[k] for k in ('handed_on', 'primary_floor', 'primary_nofloor', 'top100_floor', 'top100_nofloor',
                                        'exact_nofloor_ids', 'mismatches_vs_recorded', 'truth_prev_first_when_handed_on',
                                        'truth_selected_when_handed_on', 'truth_prev_first_but_tied',
                                        'truth_self_rank1_when_handed_on', 'pool_classes_range', 'max_class_member_dev',
                                        'truth_pools_chance_accept_primary', 'handed_on_cp95_two_sided')})
        for k, v in e['controls'].items():
            print('  ', k, v)
        print('  all controls', e['controls_all'])
        print('  by_source', e['by_source'])
    print(json.dumps(out['stage2_tuning']['survival_N_1_2_4_8_16_32_64_128_256']), out['stage2_tuning']['base_first_N_reaching_10'])
    print(out['floor'])
    print(json.dumps(out['probe'], indent=0))
    print(out['split'])


if __name__ == '__main__':
    main()
