"""Code check (not an evaluation): apply v2rule.decide()/score() offline to round 2's committed v1 records.

    python3 examples/dec01/a3t-v2/scripts/check_v1_records.py

Reads only git-tracked receipts of the spent round-2 evaluation (examples/nov30/a3h2/tcx20-pipeline/results/
eval_records.jsonl and widen_eval.json).  These 100 roles are development data for v2; nothing here is evidence
for v2's error rates.  It checks that the v2 decision code reproduces what round 2 already reported:
  * accept iff same-role agreement, on non-empty k = 5 pools (v1's z floor never acted, so v1 primary accepts
    must equal v2 accepts on the same pools);
  * the j9-cautious policy's commit count and zero wrong committed j9 bits (round 2: 64 commits, 0 wrong);
  * zero wrong committed j5..j8 bytes.
Writes results/check_v1_records.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
ROOT = HERE.parents[3]
V1 = ROOT/'examples/nov30/a3h2/tcx20-pipeline/results'


def main():
    from v2rule import decide, score, N_GATE_MIN   # imports pipelib, which needs the built probe module path
    from evalib import decision as v1_decision
    cal = json.loads((V1/'calibration.json').read_text())
    zstar = cal['chosen_primary']['zstar']
    recs = [json.loads(line) for line in open(V1/'eval_records.jsonl')]
    rows, mism = [], []
    for r in recs:
        k5 = r['k']['5']
        sel, cls = k5['main'], k5['classes']['main']
        d2 = decide(sel, cls)
        d1 = v1_decision(sel, zstar)
        ng = r['n_tcx'] - r['n_hm']
        sc = score(dict(decision=d2['decision'], **{k: v for k, v in d2.items() if k != 'decision'}), r['truth'])
        rows.append(dict(src=r['src'], g=r['g'], n_gate=ng, v1=d1, v2=d2['decision'], reason=d2['reason'],
                         j9_reason=d2.get('j9_reason'), **sc))
        if d1 != d2['decision']:
            mism.append(dict(src=r['src'], g=r['g'], n_gate=ng, v1=d1, v2=d2['decision'], z=sel.get('z')))
    elig = [x for x in rows if x['n_gate'] >= N_GATE_MIN]

    def summ(xs):
        return dict(roles=len(xs), accept=sum(x['accept'] for x in xs), exact58=sum(x['exact58'] for x in xs),
                    wrong58=sum(x['wrong58'] for x in xs), j9_committed=sum(x['j9_committed'] for x in xs),
                    j9_wrong_bits=sum(x['j9_wrong_bits'] for x in xs),
                    abstain_empty=sum(1 for x in xs if x['reason'] == 'empty_pool'),
                    abstain_disagree=sum(1 for x in xs if x['reason'] == 'same_role_disagrees'))
    widen = json.loads((V1/'widen_eval.json').read_text())
    wrows = [w for w in widen['rows'] if w['n_gate'] >= N_GATE_MIN]
    w_acc = [w for w in wrows if w['sel'].get('status') == 'ok' and w['sel']['agree']]
    out = dict(note='code check on spent development records; not evidence for v2',
               v1_vs_v2_decision_mismatches=mism,
               all_roles_k5=summ(rows), n_gate_ge4_k5=summ(elig),
               widen_k25_on_empty_n_gate_ge4=dict(cases=len(wrows), accept=len(w_acc),
                                                  correct=sum(bool(w['sel']['correct']) for w in w_acc)),
               expected_from_round2=dict(v1_primary_accepts_k5=72, j9_cautious_commits=64, j9_cautious_wrong=0,
                                         widen_recovered=6, widen_false=0))
    (HERE.parent/'results/check_v1_records.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items()}, indent=1))


if __name__ == '__main__':
    main()
