"""Adversarial verifier: independent recomputation of the A3.1-T key numbers from the study's per-case records.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/verify/scripts/recompute.py

Reads (read-only) ../results/{eval_records.jsonl, cal_records.jsonl, eval_metrics.json, calibration.json,
stress_lowgate.json, widen_eval.json, dev_broadcast.json}.  Does NOT import the study's evalib/evaluate code:
the decision rule and every count are re-implemented here.  Writes verify/results/recompute.json only.
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy.stats import beta

sys.dont_write_bytecode = True
V = Path(__file__).resolve().parents[1]
STUDY = V.parent
R = STUDY/'results'
OUT = V/'results'


def load(p):
    return [json.loads(l) for l in open(p)]


def cp(k, n):
    if n == 0:
        return dict(k=k, n=n)
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    d = dict(k=int(k), n=int(n), ci95=[round(lo, 4), round(hi, 4)])
    if k == 0:
        d['upper95_one_sided'] = round(float(beta.ppf(0.95, 1, n)), 4)
    return d


def acc(s, zstar):
    return bool(s and s.get('status') == 'ok' and s.get('agree') and s.get('z') is not None
                and np.isfinite(s['z']) and s['z'] >= zstar)


def committed_wrong58(s, t):
    for i in range(4):
        vals = set(v[i] for v in s['v58'])
        if len(vals) == 1 and vals.pop() != t[i]:
            return True
    return False


def j9_committed_wrong(s, t):
    # bits constant across the selected set's j9 values must equal the truth's
    j9 = s['j9']
    var = 0
    for v in j9:
        var |= v ^ j9[0]
    return ((j9[0] ^ t[4]) & ~var & 0xFF) != 0


def rule_metrics(recs, k, var, zstar):
    out = dict(n=len(recs), accept=0, exact58=0, correct_class=0, unique59=0, fa=0, fa58=0, fa_j9only=0,
               empty=0, abstain_beam_lost=0, abstain_truth_fails_gate=0, abstain_empty_other=0,
               abstain_disagree=0, abstain_floor=0, truth_in_beam=0)
    rows = []
    for r in recs:
        kk = r['k'][k]
        s = kk.get(var)
        t = r['truth']
        out['truth_in_beam'] += kk['truth_in_beam']
        if not s or s.get('status') != 'ok':
            out['empty'] += 1
            if not kk['truth_in_beam']:
                out['abstain_beam_lost'] += 1
            elif not r['truth_gate_pass']:
                out['abstain_truth_fails_gate'] += 1
            else:
                out['abstain_empty_other'] += 1
            continue
        if not s['agree']:
            out['abstain_disagree'] += 1
            continue
        if not acc(s, zstar):
            out['abstain_floor'] += 1
            continue
        out['accept'] += 1
        w58 = committed_wrong58(s, t)
        ex58 = len(s['v58']) == 1 and list(s['v58'][0]) == list(t[:4])
        out['exact58'] += ex58
        out['correct_class'] += bool(s['correct'])
        out['unique59'] += bool(s['correct'] and s['class_size'] == 1)
        if not s['correct']:
            out['fa'] += 1
            out['fa58' if w58 else 'fa_j9only'] += 1
        # consistency: 'correct' must equal "no committed bit wrong"
        rows.append(dict(src=r['src'], g=r['g'], z=s['z'], correct=bool(s['correct']), w58=w58,
                         j9_wrong_committed=j9_committed_wrong(s, t), n_classes=s['n_classes'],
                         margin=(s['X'] - s['X2']) if s['X2'] is not None else None))
    return out, rows


def main():
    E = load(R/'eval_records.jsonl')
    C = load(R/'cal_records.jsonl')
    M = json.loads((R/'eval_metrics.json').read_text())
    cal = json.loads((R/'calibration.json').read_text())
    res = {}

    # --- sources / overlap ---
    es, cs = sorted(set(r['src'] for r in E)), sorted(set(r['src'] for r in C))
    res['sources'] = dict(eval=es, cal=cs, overlap=sorted(set(es) & set(cs)),
                          eval_per_source={s: sum(r['src'] == s for r in E) for s in es},
                          duplicate_eval_cases=len(E) - len(set((r['src'], r['g']) for r in E)),
                          n_gate_lt2_in_eval=sum(r['n_tcx'] - r['n_hm'] < 2 for r in E))

    # --- primary rule k5 / k10, predeclared ---
    for k in ('5', '10'):
        m, rows = rule_metrics(E, k, 'main', 2.0)
        res['primary_k' + k] = m
        res['primary_k%s_cp' % k] = dict(accept=cp(m['accept'], 100), fa=cp(m['fa'], 100),
                                        fa_among_accepts=cp(m['fa'], m['accept']), fa58=cp(m['fa58'], 100),
                                        fa58_among_accepts=cp(m['fa58'], m['accept']))
        if k == '5':
            rows5 = rows
    pre = [r for r in E if r['n_tcx'] >= 4]
    res['predeclared_k5'] = rule_metrics(pre, '5', 'main', cal['chosen_predeclared']['zstar'])[0]

    # --- z distribution: could any floor separate FAs from correct accepts? ---
    zc = sorted(x['z'] for x in rows5 if x['correct'])
    zf = sorted(x['z'] for x in rows5 if not x['correct'])
    res['z_accepts'] = dict(correct_n=len(zc), correct_min=min(zc), correct_median=float(np.median(zc)),
                            correct_max=max(zc), fa=[round(z, 3) for z in zf],
                            correct_below_max_fa=sum(z <= max(zf) for z in zc),
                            correct_above_max_fa=sum(z > max(zf) for z in zc))

    # --- j9 in multi-class accepted pools: is the X choice better than chance? ---
    multi = [x for x in rows5 if x['n_classes'] > 1]
    res['accepted_multi_class_pools'] = dict(n=len(multi), correct=sum(x['correct'] for x in multi),
                                             wrong=sum(not x['correct'] for x in multi),
                                             margins=[(round(x['margin'], 5) if x['margin'] is not None else None, x['correct']) for x in multi],
                                             single_class_accepts=sum(x['n_classes'] == 1 for x in rows5),
                                             single_class_correct=sum(x['correct'] for x in rows5 if x['n_classes'] == 1))

    # --- gate-surviving wrong j8 under the true prefix (does j8 depend on X, not the gate?) ---
    wrong_j8_cases = []
    for r in E:
        t = r['truth']
        cls = r['k']['5']['classes']['main']
        w = [c for c in cls if any(list(v[:3]) == t[:3] and v[3] != t[3] for v in c['v58'])]
        if w:
            wrong_j8_cases.append(dict(src=r['src'], g=r['g'], n_wrong_j8_classes=len(w),
                                       best_wrong_j8_X=max(c['X'] for c in w),
                                       truth_class_X=max([c['X'] for c in cls if c['has_truth']], default=None)))
    res['wrong_j8_survivors_under_true_prefix_k5'] = dict(cases=len(wrong_j8_cases), rows=wrong_j8_cases)

    # --- all-pool survivor counts: wrong beam prefixes, neighbours, nullref ---
    for k in ('5', '10'):
        wp = [(r, sv) for r in E for b, sv in zip(r['k'][k]['beams'], r['k'][k]['survivors_per_prefix'])
              if tuple(b) != tuple(r['truth'][:3])]
        res['wrong_beam_prefixes_k' + k] = dict(enumerated=len(wp), with_survivors=sum(sv > 0 for _, sv in wp),
                                                distinct_prefix_beams_per_case=sorted(set(len(set(map(tuple, r['k'][k]['beams']))) for r in E)))
    nb = [n for r in E for n in r['k']['5'].get('neigh', [])]
    res['neighbours'] = dict(cases=sum('neigh' in r['k']['5'] for r in E), prefixes=len(nb),
                             survivors=sum(n['survivors'] for n in nb), truth_prefix_among=sum(n['is_truth_prefix'] for n in nb),
                             ext_accepts_changed=sum(acc(r['k']['5']['ext'], 2.0) != acc(r['k']['5']['main'], 2.0)
                                                     for r in E if 'ext' in r['k']['5']),
                             ext_noTP_cases=sum('ext_noTP' in r['k']['5'] for r in E),
                             ext_noTP_accepts=sum(acc(r['k']['5']['ext_noTP'], 2.0) for r in E if 'ext_noTP' in r['k']['5']),
                             ext_noTP_nonempty=sum(r['k']['5']['ext_noTP'].get('status') == 'ok' for r in E if 'ext_noTP' in r['k']['5']))
    nr = [r for r in E if 'nullref' in r]
    res['nullref'] = dict(cases=len(nr), accepts=sum(acc(r['nullref']['k5']['main'], 2.0) for r in nr),
                          nonempty=sum(r['nullref']['k5']['main'].get('status') == 'ok' for r in nr),
                          truth_in_beam=sum(r['nullref']['k5']['truth_in_beam'] for r in nr),
                          wrong_prefix_survivors=sum(sum(r['nullref']['k5']['survivors_per_prefix']) for r in nr),
                          ref_src_same_as_case=sum(r['nullref']['ref_src'] == r['src'] for r in nr),
                          ref_src_in_cal=sum(r['nullref']['ref_src'] in cs for r in nr))
    # --- noTP, noT ---
    for k in ('5', '10'):
        tp = [r for r in E if 'noTP' in r['k'][k]]
        nt = [r for r in E if 'noT' in r['k'][k]]
        res['noTP_k' + k] = dict(cases=len(tp), accepts=sum(acc(r['k'][k]['noTP'], 2.0) for r in tp),
                                 nonempty=sum(r['k'][k]['noTP'].get('status') == 'ok' for r in tp))
        res['noT_k' + k] = dict(cases=len(nt), accepts=sum(acc(r['k'][k]['noT'], 2.0) for r in nt),
                                accepts_wrong58=sum(acc(r['k'][k]['noT'], 2.0) and committed_wrong58(r['k'][k]['noT'], r['truth']) for r in nt),
                                accepts_predeclared=sum(acc(r['k'][k]['noT'], cal['chosen_predeclared']['zstar']) for r in nt),
                                nonempty=sum(r['k'][k]['noT'].get('status') == 'ok' for r in nt))
    res['positive_control'] = dict(pass_=sum(r['truth_gate_pass'] for r in E),
                                   fail_cases=[(r['src'], r['g'], r['truth_gate_fail_frames'], r['m10']) for r in E if not r['truth_gate_pass']])
    # --- false accept details ---
    fac = []
    for r in E:
        s = r['k']['5']['main']
        if acc(s, 2.0) and not s['correct']:
            tc = [c for c in r['k']['5']['classes']['main'] if c['has_truth']]
            fac.append(dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], n_gate=r['n_tcx'] - r['n_hm'], z=round(s['z'], 3),
                            X_deficit=round(s['X'] - tc[0]['X'], 6) if tc else None,
                            S_deficit=round(s['S'] - tc[0]['S'], 6) if tc else None,
                            same58=bool(tc) and tc[0]['v58'] == s['v58'],
                            truth_j9=r['truth'][4], sel_j9=s['j9'], truth_class_j9=tc[0]['j9'] if tc else None))
    res['false_accepts_k5'] = fac
    # --- by source / bins ---
    res['by_source_k5'] = {}
    for s_ in es:
        m, _ = rule_metrics([r for r in E if r['src'] == s_], '5', 'main', 2.0)
        res['by_source_k5'][s_] = dict(n=m['n'], accept=m['accept'], exact58=m['exact58'], unique59=m['unique59'], fa=m['fa'])
    res['by_ntcx_k5'] = {}
    for a, b in [(4, 7), (8, 10), (11, 13), (14, 15)]:
        m, _ = rule_metrics([r for r in E if a <= r['n_tcx'] <= b], '5', 'main', 2.0)
        res['by_ntcx_k5']['%d-%d' % (a, b)] = dict(n=m['n'], accept=m['accept'], exact58=m['exact58'], fa=m['fa'], tib=m['truth_in_beam'])
    res['mixed'] = sum(r['mixed'] for r in E)
    # --- ablation ---
    ok = [r['k']['5']['main'] for r in E if r['k']['5']['main'].get('status') == 'ok']
    res['ablation'] = dict(nonempty=len(ok), no_check_accept=len(ok), no_check_fa=sum(not s['correct'] for s in ok),
                           agree_only=sum(s['agree'] for s in ok), agree_only_fa=sum(s['agree'] and not s['correct'] for s in ok),
                           nonempty_z_min=min(s['z'] for s in ok))
    # --- j9-cautious (post hoc) ---
    caut_j9 = caut_fa = 0
    for r in E:
        s = r['k']['5']['main']
        if not acc(s, 2.0):
            continue
        sel = set(map(tuple, s['v58']))
        share = sum(1 for c in r['k']['5']['classes']['main'] if set(map(tuple, c['v58'])) & sel)
        if share > s['n_tied']:
            caut_fa += committed_wrong58(s, r['truth'])
        else:
            caut_j9 += 1
            caut_fa += not s['correct']
    res['j9_cautious'] = dict(j9_committed=caut_j9, fa=caut_fa)

    # --- calibration recompute (own implementation of protocol section 6/7) ---
    def nv(r, var):
        return r['n_tcx'] if var == 'n_tcx' else r['n_tcx'] - r['n_hm']
    calres = {}
    for var, Ks in (('n_tcx', range(4, 16)), ('n_gate', range(0, 16))):
        tab = []
        for K in Ks:
            CC = [r for r in C if nv(r, var) >= K]
            W = [r['k']['5'][v]['z'] for r in CC for v in ('main', 'noTP', 'ext', 'ext_noTP')
                 if r['k']['5'].get(v, {}).get('status') == 'ok' and r['k']['5'][v]['agree'] and not r['k']['5'][v]['correct']]
            zs = max(2.0, max(W) + 0.5) if W else 2.0
            CA = sum(acc(r['k']['5']['main'], zs) and r['k']['5']['main']['correct'] for r in CC)
            tab.append((K, len(CC), round(zs, 4), CA))
        best = max(tab, key=lambda t: (t[3], -t[0]))
        CC = [r for r in C if nv(r, var) >= best[0]]
        a_ = sum(acc(r['k']['5']['main'], best[2]) for r in CC)
        f_ = sum(acc(r['k']['5']['main'], best[2]) and not r['k']['5']['main']['correct'] for r in CC)
        calres[var] = dict(K=best[0], zstar=best[2], eligible=len(CC), accepted=a_, false=f_, table=tab)
    # in-sample FA under noT on calibration (excluded from calibration by protocol)
    calres['cal_main_wrong_selections_passing_a_ngate2'] = [
        (r['src'], r['g'], round(r['k']['5']['main']['z'], 2)) for r in C if nv(r, 'n_gate') >= 2
        and r['k']['5']['main'].get('status') == 'ok' and r['k']['5']['main']['agree'] and not r['k']['5']['main']['correct']]
    calres['cal_multi_class_accepted_pools'] = sum(
        1 for r in C if nv(r, 'n_gate') >= 2 and acc(r['k']['5']['main'], 2.0) and r['k']['5']['main']['n_classes'] > 1)
    calres['cal_noT_accepts_ngate2'] = sum(acc(r['k']['5'].get('noT'), 2.0) for r in C if nv(r, 'n_gate') >= 2)
    calres['cal_noT_cases_ngate2'] = sum('noT' in r['k']['5'] for r in C if nv(r, 'n_gate') >= 2)
    calres['cal_wrong_prefix_survivor_cases'] = [
        (r['src'], r['g'], r['n_tcx'], r['n_tcx'] - r['n_hm'], int(sum(sv for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix']) if tuple(b) != tuple(r['truth'][:3]))))
        for r in C if any(sv > 0 for b, sv in zip(r['k']['5']['beams'], r['k']['5']['survivors_per_prefix']) if tuple(b) != tuple(r['truth'][:3]))]
    calres['n_gate_hist_cal'] = np.bincount([nv(r, 'n_gate') for r in C], minlength=16).tolist()
    res['calibration'] = calres
    res['study_eval_metrics_match'] = dict(
        accept=M['primary']['k5']['main']['accept']['k'] == res['primary_k5']['accept'],
        exact58=M['primary']['k5']['main']['exact_j5_j8']['k'] == res['primary_k5']['exact58'],
        fa=M['primary']['k5']['main']['false_accept']['k'] == res['primary_k5']['fa'],
        k10_accept=M['primary']['k10']['main']['accept']['k'] == res['primary_k10']['accept'],
        predeclared_accept=M['predeclared']['k5']['main']['accept']['k'] == res['predeclared_k5']['accept'])

    # --- stress / widen / dev receipts (spot checks) ---
    st = json.loads((R/'stress_lowgate.json').read_text())
    res['stress_summary_keys'] = list(st.get('summary', {}).keys())
    res['stress_summary'] = st.get('summary')
    wd = json.loads((R/'widen_eval.json').read_text())
    res['widen'] = {k: v for k, v in wd.items() if not isinstance(v, list)}
    dv = json.loads((R/'dev_broadcast.json').read_text())
    res['dev'] = dict(total=dv['eligibility']['total'], capture_reads=dv['capture_reads'],
                      inputs=list(dv['inputs_sha256'].keys()), transfer_dev=dv['transfer_role0_j5']['dev_all'],
                      transfer_syn=dv['transfer_role0_j5']['syn_dev_role0'],
                      n_excluded=len(dv['excluded_wrong_key_groups']))
    hb = dv['eligibility']['total']['n_gate_hist_base']
    res['dev']['eligible_primary_n_gate_2_3'] = int(hb[2] + hb[3])
    res['dev']['eligible_primary_n_gate_4_5'] = int(hb[4] + hb[5])
    res['dev']['eligible_primary_total'] = int(sum(hb[2:]))
    res['dev']['per_capture_n_gate_2_3'] = {c: int(v['n_gate_hist_base'][2] + v['n_gate_hist_base'][3])
                                            for c, v in dv['eligibility']['per_capture'].items()}
    res['eval_n_gate_2_3'] = sum(2 <= r['n_tcx'] - r['n_hm'] <= 3 for r in E)
    # study's own stress records: truncated roles that DO meet the frozen eligibility (n_tcx >= 4) at m <= 3
    SR = load(R/'stress_lowgate_records.jsonl')
    import zlib
    n_rebuilt = 0
    for r in SR:
        if not r.get('skipped') and 'truth' not in r:
            seed = zlib.crc32(('%s/%d/stress%d' % (r['src'], r['g'], r['m'])).encode())
            r['truth'] = [int(v) for v in np.random.default_rng(seed).integers(0, 256, 11)[5:10]]
            n_rebuilt += 1
    res['study_stress_truth_rebuilt_from_seed'] = n_rebuilt
    res['study_stress_frozen_eligible_rows'] = [
        dict(m=r['m'], src=r['src'], g=r['g'], n_tcx=r['n_tcx'], n_hm=r['n_hm'], n_sc=r['n_sc'], n_self=r['n_self'],
             wrong_prefix_survivors=r['wrong_prefix_survivors'], truth_in_beam=r['truth_in_beam'],
             status=r['main'].get('status'), correct=r['main'].get('correct'), agree=r['main'].get('agree'),
             z=round(r['main']['z'], 3) if 'z' in r['main'] else None,
             wrong58=committed_wrong58(r['main'], r['truth']) if r['main'].get('status') == 'ok' else None)
        for r in SR if not r.get('skipped') and r['m'] <= 3 and r['n_tcx'] >= 4]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/'recompute.json').write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k not in ('stress_summary', 'widen', 'dev', 'calibration')}, indent=1, default=str)[:12000])
    print(json.dumps(res['calibration'], default=str)[:3000])


if __name__ == '__main__':
    main()
