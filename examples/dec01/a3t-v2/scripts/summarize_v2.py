"""Frozen summary of A3.1-T v2 records (protocol section 4).  Every reported v2 figure comes from this script.

    python3 examples/dec01/a3t-v2/scripts/summarize_v2.py RECORDS.jsonl [RECORDS2.jsonl ...] --out SUMMARY.json

It reports, over the records given (all from one set):
  * denominators: all role-1 cases; cases with at least one role-1 TCX20 frame; base pool; eligible (n_gate >= 4);
    ineligible by reason (n_tcx < 4, n_sc < 2, n_self < 1, n_gate < 4; a case can have several base-pool reasons);
  * among eligible roles: accept, commit (all four j5..j8 committed), partial accept, exact j5..j8, wrong j5..j8
    (any committed j5..j8 byte wrong, partial accepts included), abstain by reason, widened roles and their
    outcomes, truth in the final beam, truth fails the gate;
  * j9: commits, committed bits, wrong bits, roles with any wrong committed bit; all split by truth_gate_pass;
  * rates with 95% Clopper-Pearson intervals (evalib.cp), and for zero counts the one-sided 95% upper bound;
    wrong j5..j8 per eligible role, per accept and per commit; exact j5..j8 per eligible role and per role-1 case
    with a TCX20 frame;
  * a clustering sensitivity bound for wrong j5..j8 per accept and for roles with a wrong j9 bit per j9 commit:
    the one-sided 95% Clopper-Pearson upper bound at effective counts k/DEFF and n/DEFF, with
    DEFF = 1 + (mbar - 1) * RHO, mbar = mean decisions per source among sources with any, RHO = 0.1 (a fixed choice);
  * everything by n_gate bin (4-7, 8-10, 11-13, 14-15) and by source.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from scipy.stats import beta  # noqa: E402
from evalib import cp, bin_of  # noqa: E402

RHO = 0.1
BASE = dict(n_tcx=4, n_sc=2, n_self=1)


def deff_upper(k, n, per_source):
    """One-sided 95% CP upper bound at effective counts k/DEFF, n/DEFF."""
    srcs = [m for m in per_source.values() if m > 0]
    if n == 0 or not srcs:
        return None
    mbar = sum(srcs)/len(srcs)
    d = 1 + (mbar - 1)*RHO
    ke, ne = k/d, n/d
    if ke >= ne:
        return dict(deff=round(d, 3), upper95_one_sided=1.0)
    return dict(deff=round(d, 3), n_eff=round(ne, 1), k_eff=round(ke, 2),
                upper95_one_sided=round(float(beta.ppf(0.95, ke + 1, ne - ke)), 4))


def block(recs):
    E = [r for r in recs if r['eligible']]
    o = [r['outcome'] for r in E]
    acc = [r for r in E if r['outcome']['accept']]
    com = [r for r in acc if r['outcome']['commit']]
    j9c = [r for r in acc if r['outcome']['j9_committed']]
    j9w = [r for r in j9c if r['outcome']['j9_wrong_bits'] > 0]
    w58 = [r for r in acc if r['outcome']['wrong58']]
    tcx_cases = [r for r in recs if r['n_tcx'] >= 1]
    per_src_acc, per_src_j9 = defaultdict(int), defaultdict(int)
    for r in acc:
        per_src_acc[r['src']] += 1
    for r in j9c:
        per_src_j9[r['src']] += 1

    def j9split(flag):
        sub = [r for r in j9c if r['truth_gate_pass'] == flag]
        return dict(j9_commits=len(sub), committed_bits=sum(r['outcome']['j9_committed_bits'] for r in sub),
                    wrong_bits=sum(r['outcome']['j9_wrong_bits'] for r in sub),
                    roles_with_wrong_bit=sum(1 for r in sub if r['outcome']['j9_wrong_bits'] > 0))
    return dict(
        cases=len(recs), cases_with_tcx20=len(tcx_cases), base_pool=sum(r['in_base'] for r in recs),
        eligible=len(E),
        ineligible_reasons=dict(n_tcx_lt4=sum(r['n_tcx'] < BASE['n_tcx'] for r in recs),
                                n_sc_lt2=sum(r['n_sc'] < BASE['n_sc'] for r in recs),
                                n_self_lt1=sum(r['n_self'] < BASE['n_self'] for r in recs),
                                n_gate_lt4=sum(1 for r in recs if r['in_base'] and not r['eligible'])),
        accept=len(acc), commit=len(com), partial=sum(x['partial'] for x in o),
        exact58=sum(x['exact58'] for x in o), wrong58=len(w58),
        abstain=dict(empty_pool=sum(1 for r in E if r['reason'] == 'empty_pool'),
                     same_role_disagrees=sum(1 for r in E if r['reason'] == 'same_role_disagrees')),
        widened=dict(roles=sum(r['widened'] for r in E), accept=sum(1 for r in acc if r['widened']),
                     exact58=sum(1 for r in E if r['widened'] and r['outcome']['exact58']),
                     wrong58=sum(1 for r in w58 if r['widened'])),
        truth_in_final_beam=sum(1 for r in E if list(r['truth'][:3]) in [list(b) for b in r['beams']]),
        truth_fails_gate=sum(1 for r in E if not r['truth_gate_pass']),
        j9=dict(commits=len(j9c), committed_bits=sum(r['outcome']['j9_committed_bits'] for r in j9c),
                wrong_bits=sum(r['outcome']['j9_wrong_bits'] for r in j9c), roles_with_wrong_bit=len(j9w),
                not_committed_reasons={k: sum(1 for r in acc if r.get('j9_reason') == k)
                                       for k in ('j5_j8_not_all_committed', 'contested', 'no_bit_constant')},
                truth_passes_gate=j9split(True), truth_fails_gate=j9split(False)),
        rates=dict(
            exact58_per_eligible=cp(sum(x['exact58'] for x in o), len(E)),
            exact58_per_case_with_tcx20=cp(sum(x['exact58'] for x in o), len(tcx_cases)),
            wrong58_per_eligible=cp(len(w58), len(E)),
            wrong58_per_accept=cp(len(w58), len(acc)),
            wrong58_per_commit=cp(sum(1 for r in com if r['outcome']['wrong58']), len(com)),
            j9_wrong_bit_rate=cp(sum(r['outcome']['j9_wrong_bits'] for r in j9c),
                                 sum(r['outcome']['j9_committed_bits'] for r in j9c)),
            j9_roles_with_wrong_bit_per_j9_commit=cp(len(j9w), len(j9c)),
            abstain_per_eligible=cp(len(E) - len(acc), len(E))),
        clustering_sensitivity=dict(rho=RHO,
                                    wrong58_per_accept=deff_upper(len(w58), len(acc), per_src_acc),
                                    j9_roles_with_wrong_bit_per_j9_commit=deff_upper(len(j9w), len(j9c), per_src_j9)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('records', nargs='+')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    recs = [json.loads(line) for p in a.records for line in open(p) if line.strip()]
    sets = sorted(set(bool(r.get('smoke')) for r in recs))
    out = dict(records=a.records, smoke=sets, overall=block(recs),
               by_n_gate={b: block([r for r in recs if r['eligible'] and bin_of(r['n_gate']) == b])
                          for b in ('4-7', '8-10', '11-13', '14-15')},
               by_source={s: block([r for r in recs if r['src'] == s]) for s in sorted(set(r['src'] for r in recs))})
    if Path(a.out).exists():
        sys.exit('%s exists; refusing to overwrite' % a.out)
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out['overall'], indent=1))


if __name__ == '__main__':
    main()
