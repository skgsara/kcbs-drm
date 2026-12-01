"""E1 verdict and summary from adapter records (protocol.md section 5, this folder).  Frozen with E1.

    python3 examples/dec01/a3t-v2-e1/scripts/e1_summarize.py results/dev_records.jsonl --out results/dev_summary.json

Primary capture: nov25-0448+0457-3205-hik.  Instances failing truth arm (a) (all six true mask bytes) are excluded
from every arm at that m (key audit).  Verdicts, applied in this order:
  1. key audit: excluded / instances at m = 4 on the primary capture > 0.02          -> INCONCLUSIVE_KEY_AUDIT
  2. S4 = instances at m = 4 with a surviving wrong width-5 prefix, N = included instances at m = 4
       S4 = 0, N >= 300 -> PASS;   S4 = 0, N < 300 -> INCONCLUSIVE_UNDERPOWERED
       S4 >= 1: S7 / N7 likewise at m = 7:  S7 >= 1 -> KILL_BROADCAST_TRANSFER
                                            S7 = 0, N7 >= 100 -> FAIL_M4_PASS_M7
                                            S7 = 0, N7 < 100  -> FAIL_M4_M7_UNDERPOWERED
  3. widening: kept iff no included m = 4 instance has a surviving wrong width-25 prefix (else v2.1 drops it)
  4. j9 on broadcast: allowed iff verdict PASS, truth arm (b) failure rate at m = 4 <= 0.04, and the v2 decisions at
     m = 4 have 0 wrong committed j9 bits; otherwise broadcast commits stop at j5..j8.
Everything is also reported per capture and per m (the leak curve), with Clopper-Pearson intervals.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'examples/dec01/a3t-v2/scripts'))
sys.dont_write_bytecode = True
from evalib import cp  # noqa: E402

PRIMARY = 'nov25-0448+0457-3205-hik'
N_MIN, N7_MIN, AUDIT_MAX, RB_MAX = 300, 100, 0.02, 0.04


def arm(recs):
    inc = [r for r in recs if r['truth_a_pass']]
    v = [r['v2']['outcome'] for r in inc]
    j9 = [o for o in v if o['j9_committed']]
    return dict(
        instances=len(recs), excluded_key_audit=len(recs) - len(inc), included=len(inc),
        wrong_k5_survivor_instances=cp(sum(r['wrong_k5_with_survivors'] > 0 for r in inc), len(inc)),
        wrong_k25_survivor_instances=cp(sum(r['wrong_k25_with_survivors'] > 0 for r in inc), len(inc)),
        wrong_k5_prefixes=sum(r['wrong_k5_prefixes'] for r in inc),
        wrong_k5_prefixes_with_survivors=sum(r['wrong_k5_with_survivors'] for r in inc),
        wrong_k25_prefixes=sum(r['wrong_k25_prefixes'] for r in inc),
        wrong_k25_prefixes_with_survivors=sum(r['wrong_k25_with_survivors'] for r in inc),
        truth_not_in_k5=sum(not r['truth_in_k5'] for r in inc),
        truth_b_fails=cp(sum(not r['truth_b_pass'] for r in inc), len(inc)),
        v2_adapter=dict(accept=sum(o['accept'] for o in v), commit=sum(o['commit'] for o in v),
                        exact58=sum(o['exact58'] for o in v), wrong58=sum(o['wrong58'] for o in v),
                        j9_commits=len(j9), j9_committed_bits=sum(o['j9_committed_bits'] for o in j9),
                        j9_wrong_bits=sum(o['j9_wrong_bits'] for o in j9),
                        j9_roles_with_wrong_bit=sum(1 for o in j9 if o['j9_wrong_bits'] > 0),
                        j9_wrong_when_truth_b_fails=sum(1 for r in inc if not r['truth_b_pass'] and
                                                        r['v2']['outcome']['j9_wrong_bits'] > 0),
                        widened=sum(r['v2']['widened'] for r in inc)))


def verdict(by):
    p4, p7 = by.get((PRIMARY, 4)), by.get((PRIMARY, 7))
    out = {}
    if p4 is None or p4['instances'] == 0:
        return dict(verdict='INCONCLUSIVE_UNDERPOWERED', reason='no primary instances at m = 4')
    audit = p4['excluded_key_audit']/p4['instances']
    out['key_audit_rate_m4'] = round(audit, 4)
    if audit > AUDIT_MAX:
        out['verdict'] = 'INCONCLUSIVE_KEY_AUDIT'
        return out
    N, S4 = p4['included'], p4['wrong_k5_survivor_instances']['k']
    out.update(N=N, S4=S4)
    if S4 == 0:
        out['verdict'] = 'PASS' if N >= N_MIN else 'INCONCLUSIVE_UNDERPOWERED'
    else:
        N7 = p7['included'] if p7 else 0
        S7 = p7['wrong_k5_survivor_instances']['k'] if p7 else 0
        out.update(N7=N7, S7=S7)
        out['verdict'] = ('KILL_BROADCAST_TRANSFER' if S7 >= 1 else
                          'FAIL_M4_PASS_M7' if N7 >= N7_MIN else 'FAIL_M4_M7_UNDERPOWERED')
    out['widening_kept'] = p4['wrong_k25_survivor_instances']['k'] == 0
    rb = p4['truth_b_fails']['rate'] or 0.0
    out['truth_b_fail_rate_m4'] = rb
    out['j9_on_broadcast'] = bool(out['verdict'] == 'PASS' and rb <= RB_MAX and p4['v2_adapter']['j9_wrong_bits'] == 0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('records')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    if Path(a.out).exists():
        sys.exit('%s exists; refusing to overwrite' % a.out)
    recs = [json.loads(line) for line in open(a.records) if line.strip()]
    keys = sorted(set((r['src'], r['m']) for r in recs))
    by = {k: arm([r for r in recs if (r['src'], r['m']) == k]) for k in keys}
    out = dict(records=a.records, thresholds=dict(N_MIN=N_MIN, N7_MIN=N7_MIN, AUDIT_MAX=AUDIT_MAX, RB_MAX=RB_MAX),
               decision=verdict(by), by_capture_and_m={'%s/m%d' % k: v for k, v in by.items()})
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out['decision'], indent=1))


if __name__ == '__main__':
    main()
