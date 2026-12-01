"""Code check (not an evaluation): apply v2rule.decide()/score() offline to round 2's committed v1 records.

    python3 examples/dec01/a3t-v2/scripts/check_v1_records.py --out examples/dec01/a3t-v2/results/<name>.json

Reads only git-tracked receipts of round 2's spent syn-dev roles:
  examples/nov30/a3h2/tcx20-pipeline/results/eval_records.jsonl     the study's 100 evaluation roles
  examples/nov30/a3h2/tcx20-pipeline/verify/results/rerun_records.jsonl   the verifier's 76 fresh roles
  examples/nov30/a3h2/tcx20-pipeline/results/widen_eval.json         width-25 reruns of empty width-5 pools
All of these are development data for v2; nothing here is evidence for v2's error rates.  It checks that the v2
decision code reproduces what round 2 reported (accept iff same-role agreement, since v1's z floor never acted;
the j9-cautious commits; zero wrong j5..j8), and it applies v2 to the truth-class-removed (noT) pools, which show
how the j9 rule behaves when the truth's class is missing from the pool.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
ROOT = HERE.parents[3]
V1 = ROOT/'examples/nov30/a3h2/tcx20-pipeline'


def summ(xs):
    return dict(roles=len(xs), accept=sum(x['accept'] for x in xs), commit=sum(x['commit'] for x in xs),
                partial=sum(x['partial'] for x in xs), exact58=sum(x['exact58'] for x in xs),
                wrong58=sum(x['wrong58'] for x in xs), j9_committed=sum(x['j9_committed'] for x in xs),
                j9_committed_bits=sum(x['j9_committed_bits'] for x in xs),
                j9_wrong_bits=sum(x['j9_wrong_bits'] for x in xs),
                j9_roles_with_wrong_bit=sum(1 for x in xs if x['j9_wrong_bits'] > 0),
                abstain_empty=sum(1 for x in xs if x['reason'] == 'empty_pool'),
                abstain_disagree=sum(1 for x in xs if x['reason'] == 'same_role_disagrees'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    if Path(a.out).exists():
        sys.exit('%s exists; refusing to overwrite' % a.out)
    from v2rule import decide, score, N_GATE_MIN
    from evalib import decision as v1_decision
    zstar = json.loads((V1/'results/calibration.json').read_text())['chosen_primary']['zstar']
    sets = dict(study=[json.loads(x) for x in open(V1/'results/eval_records.jsonl')],
                verifier_rerun=[json.loads(x) for x in open(V1/'verify/results/rerun_records.jsonl')])
    out = dict(note='code check on spent development records; not evidence for v2', zstar_v1=zstar)
    for name, recs in sets.items():
        rows, mism, rows_noT = [], [], []
        for r in recs:
            k5 = r['k']['5']
            ng = r['n_tcx'] - r['n_hm']
            d2 = decide(k5['main'], k5['classes']['main'])
            d1 = v1_decision(k5['main'], zstar)
            rows.append(dict(n_gate=ng, reason=d2['reason'], **score(d2, r['truth'])))
            if d1 != d2['decision']:
                mism.append(dict(src=r['src'], g=r['g'], n_gate=ng, v1=d1, v2=d2['decision']))
            if 'noT' in k5 and ng >= N_GATE_MIN:
                dn = decide(k5['noT'], k5['classes']['noT'])
                rows_noT.append(dict(n_gate=ng, reason=dn['reason'], **score(dn, r['truth'])))
        out[name] = dict(v1_vs_v2_decision_mismatches_k5=mism, all_roles_k5=summ(rows),
                         n_gate_ge4_k5=summ([x for x in rows if x['n_gate'] >= N_GATE_MIN]),
                         n_gate_ge4_truth_class_removed_noT=summ(rows_noT),
                         truth_fails_gate_n_gate_ge4=sum(1 for r in recs if r['n_tcx'] - r['n_hm'] >= N_GATE_MIN
                                                         and not r['truth_gate_pass']))
    # widening receipts store the selection but not the class list: a selection is uncontested for certain only
    # when the pool holds no class outside it (n_classes == n_tied); otherwise contested status is unknown.
    widen = json.loads((V1/'results/widen_eval.json').read_text())
    wrows = []
    for w in widen['rows']:
        if w['n_gate'] < N_GATE_MIN:
            continue
        s = w['sel']
        fake_classes = [dict(v58=s['v58'])]*s['n_tied'] if s.get('status') == 'ok' else []
        d = decide(s, fake_classes)
        sc = score(d, w['truth'])
        sure = s.get('status') == 'ok' and s['n_classes'] == s['n_tied']
        wrows.append(dict(reason=d['reason'], j9_status_certain=sure or d['decision'] != 'accept', **sc))
    out['widen_k25_on_empty_n_gate_ge4'] = dict(summ(wrows), j9_status_uncertain=sum(
        1 for x in wrows if not x['j9_status_certain']))
    out['expected_from_round2'] = dict(study_v1_primary_accepts_k5=72, study_j9_cautious_commits=64,
                                       verifier_rerun_accepts=61, verifier_rerun_j9_cautious_commits=56,
                                       j9_cautious_wrong=0, widen_recovered=6, widen_false=0)
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
