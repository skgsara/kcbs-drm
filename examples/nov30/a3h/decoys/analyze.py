"""Aggregate results/syn_decoys.json (or the rows .jsonl while running) and results/real_decoys.json into
results/summary.json.

    python3 work/a3h/decoys/analyze.py
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE/'results'


def load_syn():
    p = RES/'syn_decoys.json'
    if p.exists():
        d = json.loads(p.read_text())
        return d['rows'], d['meta']
    rows = [json.loads(x) for x in (RES/'syn_decoys_rows.jsonl').read_text().splitlines() if x.strip()]
    return rows, None


def q(v):
    v = np.asarray([x for x in v if x is not None], float)
    if not len(v):
        return None
    return dict(n=int(len(v)), min=round(float(v.min()), 4), p10=round(float(np.percentile(v, 10)), 4),
                median=round(float(np.median(v)), 4), p90=round(float(np.percentile(v, 90)), 4),
                max=round(float(v.max()), 4))


def nl_bucket(n):
    return '5' if n <= 5 else '6' if n == 6 else '7' if n == 7 else '8' if n == 8 else '9-10' if n <= 10 else '11-15'


def enum_stats(ents):
    """ents: list of (row, enum) pairs."""
    n = len(ents)
    surv = [e for _, e in ents if e['n'] > 0]
    out = dict(enumerations=n, with_survivor=len(surv),
               survivors_wrong_total=int(sum(e['n'] for _, e in ents)),
               best_beats_truth_prev=sum(1 for e in surv if e['margin_prev'] <= 0),
               best_beats_truth_self=sum(1 for e in surv if e['margin_self'] is not None and e['margin_self'] <= 0),
               any_survivor_beats_truth_both=sum(1 for e in surv if e['n_beat_both'] > 0),
               survivors_beating_truth_both_total=int(sum(e['n_beat_both'] for e in surv)),
               margin_prev=q([e['margin_prev'] for e in surv]),
               margin_self=q([e['margin_self'] for e in surv]),
               survivors_per_enum=q([e['n'] for _, e in ents]))
    by = {}
    for r, e in ents:
        b = nl_bucket(r['n_lr'])
        d = by.setdefault(b, dict(enumerations=0, with_survivor=0, survivors=[], beat_prev=0, beat_self=0, beat_both=0,
                                  margin_prev=[], margin_self=[]))
        d['enumerations'] += 1
        d['survivors'].append(e['n'])
        if e['n'] > 0:
            d['with_survivor'] += 1
            d['beat_prev'] += int(e['margin_prev'] <= 0)
            d['beat_self'] += int(e['margin_self'] is not None and e['margin_self'] <= 0)
            d['beat_both'] += int(e['n_beat_both'] > 0)
            d['margin_prev'].append(e['margin_prev'])
            d['margin_self'].append(e['margin_self'])
    for b, d in by.items():
        d['survivors'] = q(d['survivors'])
        d['margin_prev'] = q(d['margin_prev'])
        d['margin_self'] = q(d['margin_self'])
    out['by_n_lr'] = dict(sorted(by.items(), key=lambda kv: ['5', '6', '7', '8', '9-10', '11-15'].index(kv[0])))
    return out


def syn_summary(rows):
    S = dict(cases=len(rows), cases_by_role={str(r): sum(1 for x in rows if x['role'] == r) for r in (2, 3)},
             cases_by_n_lr={b: sum(1 for x in rows if nl_bucket(x['n_lr']) == b) for b in ['5', '6', '7', '8', '9-10', '11-15']},
             cases_without_self_pairs=sum(1 for x in rows if x['n_self_pairs'] == 0))
    S['truth_passes_gate'] = '%d/%d' % (sum(1 for x in rows for e in x['enums'] if e['kind'] == 'truth' and e['truth_passes_gate']), len(rows))
    S['stage3_truth_rank'] = dict(top1=sum(1 for x in rows if x['stage3_truth_rank'] == 1), n=len(rows),
                                  median=float(np.median([x['stage3_truth_rank'] for x in rows])),
                                  agree_with_handoff_check_top1=sum(1 for x in rows if (x['stage3_truth_rank'] == 1) == (x['stage3_rank_in_handoff_check_run'] == 1)))
    for kind in ('truth', 'decoy', 'decoy_j7', 'near_j6', 'near_j7'):
        ents = [(x, e) for x in rows for e in x['enums'] if e['kind'] == kind]
        if ents:
            S['enum_' + kind] = enum_stats(ents)
    # decoy prefixes vs the truth prefix: survivor counts per case (does the gate see the prefix?)
    ratio = []
    for x in rows:
        t = [e for e in x['enums'] if e['kind'] == 'truth'][0]['n']
        d = [e['n'] for e in x['enums'] if e['kind'] == 'decoy']
        if t > 0:
            ratio.append(np.mean(d)/t)
    S['decoy_vs_truth_prefix_survivor_ratio'] = q(ratio)
    S['decoy_bytes_shared_with_truth_j4_j6'] = {str(k): sum(1 for x in rows for e in x['enums'] if e['kind'] == 'decoy'
                                                            and e['n_true_bytes_j4_j7'] - 1 == k) for k in range(3)}
    S['near_truth_rank_of_256'] = {('j%d' % jn): dict(top1=sum(1 for x in rows if x['near_j%d_truth_rank' % jn] == 1),
                                                     median=float(np.median([x['near_j%d_truth_rank' % jn] for x in rows])))
                                   for jn in (6, 7) if 'near_j%d_truth_rank' % jn in rows[0]}
    rules = {}
    for grp in ('main', 'j7', 'near', 'all'):
        rs = [x for x in rows if 'rule_' + grp in x]
        if not rs:
            continue
        oc = {}
        sel = {}
        for x in rs:
            o = x['rule_' + grp]['outcome']
            oc[o] = oc.get(o, 0) + 1
            s = x['rule_' + grp]['selected']
            sel[s] = sel.get(s, 0) + 1
        rules[grp] = dict(cases=len(rs), outcomes=oc, prev_argmax_is=sel,
                          joint_argmax_is={k: sum(1 for x in rs if x['rule_' + grp].get('joint_selected') == k) for k in ('truth', 'tp', 'wp')},
                          cases_with_wrong_prefix_beating_truth_on_both=sum(1 for x in rs if x['rule_' + grp].get('wrong_prefix_beating_truth_on_both', 0) > 0))
        # abstentions by cause
        ab = [x for x in rs if x['rule_' + grp]['outcome'] == 'abstain']
        rules[grp]['abstain_prev_selected'] = {k: sum(1 for x in ab if x['rule_' + grp]['selected'] == k) for k in ('truth', 'tp', 'wp')}
        rules[grp]['by_n_lr'] = {b: {o: sum(1 for x in rs if nl_bucket(x['n_lr']) == b and x['rule_' + grp]['outcome'] == o)
                                     for o in ('correct_accept', 'FALSE_ACCEPT', 'abstain', 'no_self_pairs')}
                                 for b in ['5', '6', '7', '8', '9-10', '11-15']}
    S['decision_rule'] = rules
    npz_path = RES/'syn_decoys_scores.npz'
    if npz_path.exists():
        npz = np.load(npz_path)
        S['truth_prefix_absent_rule'] = {
            'decoy': truth_absent_rule(rows, npz, ('decoy',)),
            'decoy+near+j7': truth_absent_rule(rows, npz, ('decoy', 'near_j6', 'near_j7', 'decoy_j7')),
            'near_only': truth_absent_rule(rows, npz, ('near_j6', 'near_j7'))}
    return S


def truth_absent_rule(rows, npz, kinds=('decoy',), key='c%d_', idkey='id'):
    """Decision rule when the truth's prefix is NOT in the beam: pool = survivors of the given decoy enumerations
    only.  Select argmax prev; 'accept' if the same candidate is argmax self.  Any acceptance is a false accept."""
    out = dict(cases=0, cases_with_pool=0, accepted=0, abstained=0, accepted_rows=[])
    for x in rows:
        pv, sv = [], []
        for e in x['enums']:
            if e['kind'] not in kinds:
                continue
            tag = (key % x[idkey]) + e['kind'] + ('' if e['k'] is None else str(e['k']))
            pv.append(npz[tag + '_prev'])
            sv.append(npz[tag + '_self'])
        out['cases'] += 1
        pv = np.concatenate(pv) if pv else np.zeros(0)
        sv = np.concatenate(sv) if sv else np.zeros(0)
        if not len(pv) or not np.isfinite(sv).all():
            continue
        out['cases_with_pool'] += 1
        sel = int(np.argmax(pv))
        if int(np.argmax(sv)) == sel:
            out['accepted'] += 1
            out['accepted_rows'].append(dict(id=x.get(idkey), n_lr=x.get('n_lr'), pool=int(len(pv)),
                                             prev=round(float(pv[sel]), 4), self=round(float(sv[sel]), 4),
                                             truth_prev=x.get('truth_prev'), truth_self=x.get('truth_self')))
        else:
            out['abstained'] += 1
    return out


NULLS = json.loads((HERE.parents[1]/'handoff-check'/'mdct'/'results'/'step3.json').read_text())


def real_summary(d):
    out = {}
    for r, res in d['roles'].items():
        e = {k: [x for x in res['enums'] if x['kind'] == k] for k in ('claim', 'decoy', 'decoy_j7', 'near_j6', 'near_j7')}
        o = dict(claim_prev=res['claim_prev'], claim_self=res['claim_self'], lr_frames=res['lr_frames'],
                 stage3_claim_rank=res['stage3']['claim_rank'], stage3_pool=res['stage3']['pool'],
                 claim_prefix_survivors=e['claim'][0]['n'], claim_passes_gate=e['claim'][0]['claim_passes_gate'],
                 claim_prefix_margins=(e['claim'][0].get('margin_prev'), e['claim'][0].get('margin_self')),
                 rule_main=res['rule_main'], rule_all=res['rule_all'])
        for k in ('decoy', 'decoy_j7', 'near_j6', 'near_j7'):
            if not e[k]:
                continue
            s = [x for x in e[k] if x['n'] > 0]
            o[k] = dict(enumerations=len(e[k]), with_survivor=len(s), survivors=[x['n'] for x in e[k]],
                        best_prev=max([x['best_prev'] for x in s], default=None),
                        best_self=max([x['best_self'] for x in s], default=None),
                        min_margin_prev=min([x['margin_prev'] for x in s], default=None),
                        min_margin_self=min([x['margin_self'] for x in s], default=None),
                        beat_prev=sum(1 for x in s if x['margin_prev'] <= 0),
                        beat_self=sum(1 for x in s if x['margin_self'] <= 0),
                        beat_both=sum(1 for x in s if x['n_beat_both'] > 0))
        # z against the random-key nulls of work/handoff-check/mdct/results/step3.json (claimed j0..j3, random j4..j10;
        # role 1: j0..j4 known, random j5..j10), same pairs as here
        nk = {'1': 'role1_a_r1_j4known', '2': 'role2_a', '3': 'role3_a'}[str(r)]
        nl = NULLS[nk]
        zp = lambda v: None if v is None else round((v - nl['prev']['a']['null_mean'])/nl['prev']['a']['null_sd'], 2)
        zs = lambda v: None if v is None else round((v - nl['self']['a']['null_mean'])/nl['self']['a']['null_sd'], 2)
        allw = [x for k in ('decoy', 'decoy_j7', 'near_j6', 'near_j7') for x in e[k] if x['n'] > 0]
        o['z'] = dict(null=nk, claim_prev=zp(res['claim_prev']), claim_self=zs(res['claim_self']),
                      best_wrong_prefix_prev=zp(max(x['best_prev'] for x in allw)),
                      best_wrong_prefix_self=zs(max(x['best_self'] for x in allw)),
                      null_max_prev=nl['prev']['a']['null_max'], null_max_self=nl['self']['a']['null_max'])
        out[r] = o
    return out


def main():
    rows, meta = load_syn()
    summary = dict(syn=syn_summary(rows), syn_meta=meta)
    if (RES/'real_decoys.json').exists():
        d = json.loads((RES/'real_decoys.json').read_text())
        summary['real'] = real_summary(d)
        npz = np.load(RES/'real_decoys_scores.npz')
        rows = [dict(r, id=int(k)) for k, r in d['roles'].items()]
        summary['real_claim_prefix_absent_rule_main'] = {
            'decoy': truth_absent_rule(rows, npz, ('decoy',), key='r%d_'),
            'decoy+near+j7': truth_absent_rule(rows, npz, ('decoy', 'near_j6', 'near_j7', 'decoy_j7'), key='r%d_')}
        summary['real_meta'] = d['meta']
    if (RES/'nullz.json').exists():
        summary['syn_nullz'] = json.loads((RES/'nullz.json').read_text())['summary']
    if (RES/'near_ext_syn.json').exists():
        ne = json.loads((RES/'near_ext_syn.json').read_text())
        ents = [(x, e) for x in ne['rows'] for e in x['enums']]
        summary['syn_near_ext'] = dict(cases=len(ne['rows']), n_enumerations=ne['n_enumerations'], enum=enum_stats(ents),
                                       rule_all_with_ext={o: sum(1 for x in ne['rows'] if x['rule_all_with_ext']['outcome'] == o)
                                                          for o in ('correct_accept', 'FALSE_ACCEPT', 'abstain')},
                                       prev_argmax_is={k: sum(1 for x in ne['rows'] if x['rule_all_with_ext']['selected'] == k) for k in ('truth', 'tp', 'wp')},
                                       cases_with_wrong_prefix_beating_truth_on_both=sum(1 for x in ne['rows'] if x['rule_all_with_ext']['wrong_prefix_beating_truth_on_both'] > 0),
                                       truth_prefix_absent={o: sum(1 for x in ne['rows'] if x['rule_truth_prefix_absent']['outcome'] == o)
                                                            for o in ('FALSE_ACCEPT', 'abstain', 'empty_pool')})
    if (RES/'near_ext_real.json').exists():
        nr = json.loads((RES/'near_ext_real.json').read_text())
        summary['real_near_ext'] = {r: dict(enums=[(e['kind'], e['k'], e['value'], e['survivors'], e.get('margin_prev'), e.get('margin_self'), e.get('n_beat_both'))
                                                   for e in v['enums']], rule_all_with_ext=v['rule_all_with_ext'],
                                            rule_claim_prefix_absent=v['rule_claim_prefix_absent'], best_wrong_prefix_overall=v['best_wrong_prefix_overall'])
                                    for r, v in nr['roles'].items()}
        for r, v in summary['real_near_ext'].items():
            nl = NULLS[{'1': 'role1_a_r1_j4known', '2': 'role2_a', '3': 'role3_a'}[str(r)]]
            b = v['best_wrong_prefix_overall']
            v['z_vs_mdct_step3_null'] = dict(
                best_prev=round((b['best_prev'] - nl['prev']['a']['null_mean'])/nl['prev']['a']['null_sd'], 2),
                best_self=round((b['best_self'] - nl['self']['a']['null_mean'])/nl['self']['a']['null_sd'], 2),
                absent_rule_selected_prev=round((v['rule_claim_prefix_absent']['selected_prev'] - nl['prev']['a']['null_mean'])/nl['prev']['a']['null_sd'], 2),
                absent_rule_selected_self=round((v['rule_claim_prefix_absent']['selected_self'] - nl['self']['a']['null_mean'])/nl['self']['a']['null_sd'], 2))
            ents = [e for e in v['enums']]
            v['min_margin_prev_ext'] = min([e[4] for e in ents if e[4] is not None], default=None)
            v['min_margin_self_ext'] = min([e[5] for e in ents if e[5] is not None], default=None)
            v['beat_prev_ext'] = sum(1 for e in ents if e[4] is not None and e[4] <= 0)
            v['beat_self_ext'] = sum(1 for e in ents if e[5] is not None and e[5] <= 0)
            v['with_survivor_ext'] = sum(1 for e in ents if e[3] > 0)
    (RES/'summary.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
