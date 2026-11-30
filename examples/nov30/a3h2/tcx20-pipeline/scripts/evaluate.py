"""Apply the frozen rule (protocol.md section 7) to the evaluation records.

    python3 work/a3h2/tcx20-pipeline/scripts/evaluate.py
Reads results/calibration.json (K, z*) and results/eval_records.jsonl; writes results/eval_metrics.json.
"""
import json
import numpy as np
from evalib import load, outcome, decision, cp, RESULTS, bin_of, BINS


def wrong58(s, truth):
    """Accepted selection commits a wrong byte among j5..j8 (bytes constant across the selected set)."""
    v = s['v58']
    for i in range(4):
        vals = set(x[i] for x in v)
        if len(vals) == 1 and vals.pop() != truth[i]:
            return True
    return False


def j9_competitor(r, k, var):
    """Does another class of the same pool share the selected j5..j8 (i.e. j9 is contested by the gate survivors)?"""
    s = r['k'][k][var]
    cls = r['k'][k]['classes'].get(var, [])
    sel58 = set(tuple(x) for x in s['v58'])
    nsel = 0
    for c in cls:
        if set(tuple(x) for x in c['v58']) & sel58:
            nsel += 1
    return nsel > s['n_tied']


def metrics(recs, k, var, zstar):
    o, sels = [], []
    for r in recs:
        s = r['k'][k].get(var)
        o.append(outcome(s, zstar, r['truth']))
        sels.append(s)
    n = len(o)
    acc = sum(x['accept'] for x in o)
    fa58 = sum(1 for r, x, s in zip(recs, o, sels) if x['accept'] and wrong58(s, r['truth']))
    # exploratory output policy (post hoc): commit j9 only if no other class of the pool shares the selected j5..j8
    caut_fa = caut_j9 = 0
    for r, x, s in zip(recs, o, sels):
        if not x['accept']:
            continue
        contested = j9_competitor(r, k, var)
        if contested:
            caut_fa += wrong58(s, r['truth'])
        else:
            caut_j9 += 1
            caut_fa += not s['correct']
    out = dict(cases=n,
               accept=cp(acc, n),
               exact_j5_j8=cp(sum(x['exact58'] for x in o), n),
               correct_j5_j9_class=cp(sum(x['correct'] for x in o), n),
               exact_j5_j9_unique=cp(sum(x['unique59'] for x in o), n),
               false_accept=cp(sum(x['fa'] for x in o), n),
               false_accept_among_accepts=cp(sum(x['fa'] for x in o), acc),
               abstain=cp(n - acc, n),
               selection_correct_any_decision=cp(sum(bool(s and s.get('status') == 'ok' and s['correct']) for s in sels), n),
               empty_pool=sum(1 for s in sels if not s or s.get('status') == 'empty'),
               abstain_reasons=dict(
                   empty_beam_lost_truth=sum(1 for r, s in zip(recs, sels) if (not s or s.get('status') == 'empty')
                                             and not r['k'][k]['truth_in_beam']),
                   empty_truth_prefix_in_beam_truth_fails_gate=sum(
                       1 for r, s in zip(recs, sels) if (not s or s.get('status') == 'empty') and r['k'][k]['truth_in_beam']
                       and not r['truth_gate_pass']),
                   empty_other=sum(1 for r, s in zip(recs, sels) if (not s or s.get('status') == 'empty')
                                   and r['k'][k]['truth_in_beam'] and r['truth_gate_pass']),
                   same_role_disagrees=sum(1 for s in sels if s and s.get('status') == 'ok' and not s['agree']),
                   below_floor=sum(1 for s in sels if s and s.get('status') == 'ok' and s['agree'] and
                                   not (np.isfinite(s['z']) and s['z'] >= zstar))),
               false_accept_j5_j8=cp(fa58, n),
               false_accept_j9_only=cp(sum(x['fa'] for x in o) - fa58, n),
               exploratory_j9_cautious=dict(j9_committed=caut_j9, false_accept=cp(caut_fa, n),
                                            note='post hoc: j9 committed only when no other gate-surviving class '
                                                 'shares the selected j5..j8; otherwise j5..j8 only'))
    return out


def ablation(recs, k, zstar):
    """Secondary (not the frozen rule): each acceptance condition alone."""
    res = {}
    for name, f in [('agree_only', lambda s: s['agree']), ('floor_only', lambda s: s['z'] >= zstar),
                    ('no_check', lambda s: True)]:
        acc = fa = 0
        for r in recs:
            s = r['k'][k]['main']
            if s.get('status') != 'ok' or not np.isfinite(s['z']):
                continue
            if f(s):
                acc += 1
                fa += not s['correct']
        res[name] = dict(accept=cp(acc, len(recs)), false_accept=cp(fa, len(recs)), fa_among_accepts=cp(fa, acc))
    return res


def accepted_detail(recs, k, zstar):
    rows = []
    for r in recs:
        s = r['k'][k]['main']
        if decision(s, zstar) == 'accept':
            rows.append(dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], correct=s['correct'], z=round(s['z'], 2),
                             class_size=s['class_size'], n_tied=s['n_tied'], v58_unique=s['v58_unique'],
                             j9_unresolved_bits=s['j9_unresolved_bits'], X=round(s['X'], 4),
                             margin_X=round(s['X'] - s['X2'], 4) if s['X2'] is not None else None))
    return dict(n=len(rows),
                class_size_hist={str(v): sum(1 for x in rows if x['class_size'] == v) for v in sorted(set(x['class_size'] for x in rows))},
                j9_unresolved_bits_hist={str(v): sum(1 for x in rows if x['j9_unresolved_bits'] == v)
                                         for v in sorted(set(x['j9_unresolved_bits'] for x in rows))},
                v58_not_unique=sum(not x['v58_unique'] for x in rows),
                single_class_pool=sum(1 for x in rows if x['margin_X'] is None),
                rows=rows)


def nvar(r, var):
    return r['n_tcx'] if var == 'n_tcx' else r['n_tcx'] - r['n_hm']


def main():
    cal = json.loads((RESULTS/'calibration.json').read_text())
    R = load(RESULTS/'eval_records.jsonl')
    run = json.loads((RESULTS/'eval_run.json').read_text())
    res = {}
    for name in ('chosen_primary', 'chosen_predeclared'):
        ch = cal[name]
        res[name.replace('chosen_', '')] = evaluate(R, run, ch['var'], ch['K'], ch['zstar'])
    res['by_n_gate_primary_rule'] = {}
    zs = cal['chosen_primary']['zstar']
    for lo, hi in [(0, 1), (2, 3), (4, 5), (6, 7), (8, 10), (11, 15)]:
        sub = [r for r in R if lo <= nvar(r, 'n_gate') <= hi]
        if sub:
            m = metrics(sub, '5', 'main', zs)
            m['truth_in_final_beam'] = cp(sum(r['k']['5']['truth_in_beam'] for r in sub), len(sub))
            res['by_n_gate_primary_rule']['%d-%d' % (lo, hi)] = m
    res['n_gate_hist_sampled'] = [sum(1 for r in R if nvar(r, 'n_gate') == v) for v in range(16)]
    (RESULTS/'eval_metrics.json').write_text(json.dumps(res, indent=1))
    for name in ('primary', 'predeclared'):
        out = res[name]
        print('=====', name, out['frozen'])
        pr = {k: v for k, v in out.items() if k not in ('k5', 'k10', 'census', 'frozen')}
        print(json.dumps(pr, indent=1))
        for k in ('k5', 'k10'):
            if k in out:
                print(k, json.dumps({x: out[k][x] for x in ('main', 'truth_in_final_beam', 'noTP', 'noT_stress',
                                                             'beam_lost_truth')}, indent=1))
    print(json.dumps(res['by_n_gate_primary_rule'], indent=1))


def evaluate(R, run, var, K, zstar):
    E = [r for r in R if nvar(r, var) >= K]
    out = dict(frozen=dict(var=var, K=K, zstar=zstar, source='results/calibration.json (protocol.md section 7)'),
               sampled=len(R), eligible=len(E), sampled_below_K=len(R) - len(E),
               eligible_mixed_roles=sum(r['mixed'] for r in E),
               eligible_by_source={s: sum(r['src'] == s for r in E) for s in sorted(set(r['src'] for r in E))},
               census=run['census'])
    out['positive_control_truth_passes_gate'] = cp(sum(r['truth_gate_pass'] for r in E), len(E))
    out['truth_gate_fail_cases'] = [dict(src=r['src'], g=r['g'], fail_frames=r['truth_gate_fail_frames'], m10=r['m10'])
                                    for r in E if not r['truth_gate_pass']]
    for k in ('5', '10'):
        if not all(k in r['k'] for r in E):
            continue
        d = dict(main=metrics(E, k, 'main', zstar))
        d['truth_in_final_beam'] = cp(sum(r['k'][k]['truth_in_beam'] for r in E), len(E))
        wp = [(r, s_) for r in E for b, s_ in zip(r['k'][k]['beams'], r['k'][k]['survivors_per_prefix'])
              if tuple(b) != tuple(r['truth'][:3])]
        d['wrong_beam_prefixes'] = dict(enumerated=len(wp), with_survivors=sum(1 for _, s_ in wp if s_ > 0),
                                        survivors_total=int(sum(s_ for _, s_ in wp)),
                                        cases_with_any=len(set((r['src'], r['g']) for r, s_ in wp if s_ > 0)))
        d['truth_in_beam_after_step'] = {('j%d' % (5 + i)): cp(sum(r['k'][k]['truth_in_step'][i] for r in E), len(E))
                                         for i in range(3)}
        d['by_ntcx_bin'] = {}
        for a, b in BINS:
            sub = [r for r in E if a <= r['n_tcx'] <= b]
            if sub:
                m = metrics(sub, k, 'main', zstar)
                m['truth_in_final_beam'] = cp(sum(r['k'][k]['truth_in_beam'] for r in sub), len(sub))
                d['by_ntcx_bin']['%d-%d' % (a, b)] = m
        d['by_source'] = {s: metrics([r for r in E if r['src'] == s], k, 'main', zstar)
                          for s in sorted(set(r['src'] for r in E))}
        # beam lost the truth (natural decoy cases)
        lost = [r for r in E if not r['k'][k]['truth_in_beam']]
        d['beam_lost_truth'] = dict(cases=len(lost), metrics=metrics(lost, k, 'main', zstar) if lost else None)
        # (i) truth-prefix removed
        tp = [r for r in E if 'noTP' in r['k'][k]]
        d['noTP'] = dict(cases=len(tp), wrong_accepts=cp(sum(decision(r['k'][k]['noTP'], zstar) == 'accept' for r in tp), len(tp)),
                         empty_pool=sum(r['k'][k]['noTP'].get('status') == 'empty' for r in tp),
                         agree_given_nonempty=sum(bool(r['k'][k]['noTP'].get('agree')) for r in tp
                                                  if r['k'][k]['noTP'].get('status') == 'ok'))
        nt = [r for r in E if 'noT' in r['k'][k]]
        d['noT_stress'] = dict(cases=len(nt), wrong_accepts=cp(sum(decision(r['k'][k]['noT'], zstar) == 'accept' for r in nt), len(nt)),
                               empty_pool=sum(r['k'][k]['noT'].get('status') == 'empty' for r in nt),
                               accepts_with_wrong_j5_j8=sum(decision(r['k'][k]['noT'], zstar) == 'accept' and
                                                            wrong58(r['k'][k]['noT'], r['truth']) for r in nt))
        dis = [r for r in E if r['k'][k]['main'].get('status') == 'ok' and not r['k'][k]['main']['agree']]
        d['same_role_disagreements'] = dict(cases=len(dis), selection_correct=sum(r['k'][k]['main']['correct'] for r in dis),
                                            selection_j5_j8_right=sum(not wrong58(r['k'][k]['main'], r['truth']) for r in dis))
        fac = []
        for r in E:
            s_ = r['k'][k]['main']
            if decision(s_, zstar) == 'accept' and not s_['correct']:
                tc = [c for c in r['k'][k]['classes']['main'] if c['has_truth']]
                fac.append(dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], z=round(s_['z'], 2),
                                margin_X_to_runner_up=round(s_['X'] - s_['X2'], 5) if s_['X2'] is not None else None,
                                truth_in_pool=bool(tc), truth_rank_X=s_['truth_rank_X'], truth_rank_S=s_['truth_rank_S'],
                                X_deficit_of_truth=round(s_['X'] - tc[0]['X'], 5) if tc else None,
                                S_deficit_of_truth=round(s_['S'] - tc[0]['S'], 5) if tc else None,
                                j5_j8_wrong=wrong58(s_, r['truth']), class_size=s_['class_size']))
        d['false_accept_cases'] = fac \
            if 'accepted' in d else None
        d['ablation_main'] = ablation(E, k, zstar)
        d['accepted'] = accepted_detail(E, k, zstar)
        fac = []
        for r in E:
            s_ = r['k'][k]['main']
            if decision(s_, zstar) == 'accept' and not s_['correct']:
                tc = [c for c in r['k'][k]['classes']['main'] if c['has_truth']]
                fac.append(dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], z=round(s_['z'], 2),
                                margin_X_to_runner_up=round(s_['X'] - s_['X2'], 5) if s_['X2'] is not None else None,
                                truth_in_pool=bool(tc), truth_rank_X=s_['truth_rank_X'], truth_rank_S=s_['truth_rank_S'],
                                X_deficit_of_truth=round(s_['X'] - tc[0]['X'], 5) if tc else None,
                                S_deficit_of_truth=round(s_['S'] - tc[0]['S'], 5) if tc else None,
                                j5_j8_wrong=wrong58(s_, r['truth']), class_size=s_['class_size']))
        d['false_accept_cases'] = fac
        out['k%s' % k] = d
    # (ii) one-byte-off neighbours (k = 5)
    ex = [r for r in E if 'ext' in r['k']['5']]
    changes = dict(same=0, accept_to_abstain=0, abstain_to_accept=0, accept_to_other_accept=0)
    fa_ext = 0
    for r in ex:
        a0 = decision(r['k']['5']['main'], zstar)
        a1 = decision(r['k']['5']['ext'], zstar)
        if a0 == a1 == 'abstain':
            changes['same'] += 1
        elif a0 == 'accept' and a1 == 'abstain':
            changes['accept_to_abstain'] += 1
        elif a0 == 'abstain' and a1 == 'accept':
            changes['abstain_to_accept'] += 1
        else:
            same = r['k']['5']['main']['v58'] == r['k']['5']['ext']['v58'] and r['k']['5']['main']['j9'] == r['k']['5']['ext']['j9']
            changes['same' if same else 'accept_to_other_accept'] += 1
        fa_ext += a1 == 'accept' and not r['k']['5']['ext']['correct']
    neigh = [n for r in ex for n in r['k']['5']['neigh']]
    nb_beats = 0
    for r in ex:
        cls = r['k']['5']['classes']['ext']
        npre = set(tuple(n['prefix']) for n in r['k']['5']['neigh'])
        s = r['k']['5']['ext']
        nb_beats += any(tuple(p) in npre for p in s['sel_prefixes'])
    ent = [r for r in E if 'ext_noTP' in r['k']['5']]
    out['neighbours_k5'] = dict(
        cases=len(ex), neighbour_prefixes=len(neigh), with_survivors=sum(n['survivors'] > 0 for n in neigh),
        survivors_total=sum(n['survivors'] for n in neigh), truth_prefix_among_neighbours=sum(n['is_truth_prefix'] for n in neigh),
        selection_moved_to_a_neighbour=nb_beats, decision_changes=changes,
        false_accepts_ext=cp(fa_ext, len(ex)),
        ext_noTP=dict(cases=len(ent), wrong_accepts=cp(sum(decision(r['k']['5']['ext_noTP'], zstar) == 'accept' for r in ent), len(ent))))
    # (iii) null reference
    nr = [r for r in E if 'nullref' in r]
    nacc = sum(decision(r['nullref']['k5']['main'], zstar) == 'accept' for r in nr)
    out['nullref_k5'] = dict(cases=len(nr), accepts=cp(nacc, len(nr)),
                             empty_pool=sum(r['nullref']['k5']['main'].get('status') == 'empty' for r in nr),
                             agree_given_nonempty=sum(bool(r['nullref']['k5']['main'].get('agree')) for r in nr
                                                      if r['nullref']['k5']['main'].get('status') == 'ok'),
                             z_nonempty=sorted(round(r['nullref']['k5']['main']['z'], 2) for r in nr
                                               if r['nullref']['k5']['main'].get('status') == 'ok'),
                             truth_in_beam=sum(r['nullref']['k5']['truth_in_beam'] for r in nr),
                             accepted_correct=sum(decision(r['nullref']['k5']['main'], zstar) == 'accept' and
                                                  r['nullref']['k5']['main']['correct'] for r in nr))
    out['compute'] = dict(seconds_total=round(sum(r['seconds'] + r.get('nullref', {}).get('seconds', 0) for r in R), 1),
                          decodes_total=int(sum(r['decodes'] for r in R)))
    return out


if __name__ == '__main__':
    main()
