"""E1 verdict and summary (protocol.md section 5, this folder).  Frozen with E1.

    python3 examples/dec01/a3t-v2-e1/scripts/e1_summarize.py --name dev \
        --out examples/dec01/a3t-v2-e1/results/dev_summary.json
    python3 examples/dec01/a3t-v2-e1/scripts/e1_summarize.py --name syn-codecheck --code-check --out ...

Reads results/<name>_records.jsonl, results/<name>_groups.jsonl and results/<name>_run.json.  Without --code-check
it refuses to write a verdict unless the run is the registered DEV arm, every start was frozen under the same
manifests, records are unique, and every planned instance and group of the latest start has a record (INCOMPLETE).
The verdict itself is the pure function verdict(C) of the counts C, unit-tested in test_e1_summarize.py.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
sys.path.insert(0, str(ROOT/'examples/dec01/a3t-v2/scripts'))
sys.dont_write_bytecode = True
from scipy.stats import beta  # noqa: E402
from evalib import cp  # noqa: E402

PRIMARY = 'nov25-0448+0457-3205-hik'
SECOND = 'nov25-1246-6140-merged'
V2_MANIFEST_SHA256 = '591ef08661a0b452b034082fd43de16711d553741cb3b918321bb929ebe486ab'
N_MIN, N7_MIN, AUDIT_MAX, ERROR_MAX, RB_MAX, RHO = 300, 100, 0.02, 0.01, 0.04, 0.1

CONSEQUENCES = {
    'PASS': 'broadcast j5..j8 commits may follow v2 (or v2.1); j9 per the j9 rule; E2 runs the widening outcome',
    'INCONCLUSIVE_UNDERPOWERED': 'no broadcast commits; E2 runs v2.1; E3 supplies more broadcast instances',
    'INCONCLUSIVE_KEY_AUDIT': 'no broadcast commits; keys audited; E1 re-registered; E2 runs v2.1',
    'INCONCLUSIVE_ERRORS': 'no broadcast commits; errors fixed under a new registration; E2 runs v2.1',
    'FAIL_ABOVE_M4': 'broadcast commits exploratory; a v3 cut-off above the largest leaking m, tested on E3; E2 runs '
                     'the widening outcome',
    'FAIL_M4_PASS_M7': 'broadcast commits exploratory; v3 takes eligibility from the leak curve, tested on E3; E2 runs '
                       'the widening outcome',
    'FAIL_M4_M7_UNDERPOWERED': 'broadcast commits exploratory pending E3; E2 runs the widening outcome',
    'KILL_BROADCAST_TRANSFER': 'broadcast TCX20 commits exploratory until a second, independent evidence type exists; '
                               'E2 still runs the widening outcome',
}


def ub95(k, n):
    """One-sided 95% Clopper-Pearson upper bound from integers (k < n)."""
    if n == 0:
        return 1.0
    return 1.0 if k >= n else float(beta.ppf(0.95, k + 1, n - k))


def deff_ub(k, n, sizes):
    sizes = [s for s in sizes if s > 0]
    if n == 0 or not sizes:
        return None
    mbar = sum(sizes)/len(sizes)
    d = 1 + (mbar - 1)*RHO
    ke, ne = k/d, n/d
    return dict(clusters=len(sizes), deff=round(d, 2), n_eff=round(ne, 1),
                upper95_one_sided=1.0 if ke >= ne else round(float(beta.ppf(0.95, ke + 1, ne - ke)), 4))


def verdict(C):
    """C: dict with N4..N7, S4..S7 (primary, included instances), W4, audit_k, audit_n, err_k, err_n, rb_k, rb_n.
    Returns the decision dict; every branch sets verdict, widening_kept, j9_on_broadcast and their reasons."""
    out = dict(widening_kept=False, widening_reason='', j9_on_broadcast=False, j9_reason='')
    if C['audit_n'] and C['audit_k']/C['audit_n'] > AUDIT_MAX:
        v = 'INCONCLUSIVE_KEY_AUDIT'
    elif C['err_n'] and C['err_k']/C['err_n'] > ERROR_MAX:
        v = 'INCONCLUSIVE_ERRORS'
    elif C['S4'] == 0:
        if any(C['S%d' % m] > 0 for m in (5, 6, 7)):
            v = 'FAIL_ABOVE_M4'
        else:
            v = 'PASS' if C['N4'] >= N_MIN else 'INCONCLUSIVE_UNDERPOWERED'
    elif C['S7'] >= 1:
        v = 'KILL_BROADCAST_TRANSFER'
    else:
        v = 'FAIL_M4_PASS_M7' if C['N7'] >= N7_MIN else 'FAIL_M4_M7_UNDERPOWERED'
    out['verdict'] = v
    if v.startswith('INCONCLUSIVE_KEY') or v.startswith('INCONCLUSIVE_ERR'):
        out['widening_reason'] = 'undetermined (%s): E2 runs v2.1' % v
    elif C['N4'] < N_MIN:
        out['widening_reason'] = 'N4 < %d: undetermined, E2 runs v2.1' % N_MIN
    elif C['W4'] > 0:
        out['widening_reason'] = '%d m = 4 instances with a surviving wrong width-25 prefix: E2 runs v2.1' % C['W4']
    else:
        out['widening_kept'] = True
        out['widening_reason'] = 'no surviving wrong width-25 prefix in %d m = 4 instances: E2 runs v2' % C['N4']
    rb = ub95(C['rb_k'], C['rb_n'])
    out['role_truth_b_fail_upper95'] = round(rb, 4)
    if v != 'PASS':
        out['j9_reason'] = 'verdict is not PASS'
    elif rb > RB_MAX:
        out['j9_reason'] = 'whole-role truth-(b) failure upper bound %.4f > %.2f' % (rb, RB_MAX)
    else:
        out['j9_on_broadcast'] = True
        out['j9_reason'] = 'PASS and whole-role truth-(b) failure upper bound %.4f <= %.2f' % (rb, RB_MAX)
    out['consequence'] = CONSEQUENCES[v]
    return out


def leak(r):
    return r['arms']['adapter_k5']['wrong_with_survivors'] + r['arms']['oracle_k5']['wrong_with_survivors'] > 0


def arm_summary(inst, sizes_by):
    ok = [r for r in inst if 'error' not in r]
    S = sum(leak(r) for r in ok)
    out = dict(instances=len(inst), errors=len(inst) - len(ok), included=len(ok),
               S_union=cp(S, len(ok)),
               S_adapter_k5=cp(sum(r['arms']['adapter_k5']['wrong_with_survivors'] > 0 for r in ok), len(ok)),
               S_oracle_k5=cp(sum(r['arms']['oracle_k5']['wrong_with_survivors'] > 0 for r in ok), len(ok)),
               S_distinct=sum(1 for r in ok if r['arms']['adapter_k5']['wrong_distinct'] +
                              r['arms']['oracle_k5']['wrong_distinct'] > 0),
               wrong_prefixes={k: dict(n=sum(r['arms'][k]['wrong'] for r in ok if k in r['arms']),
                                       with_survivors=sum(r['arms'][k]['wrong_with_survivors'] for r in ok
                                                          if k in r['arms']),
                                       sharing_j5=sum(r['arms'][k]['wrong_sharing_j5'] for r in ok if k in r['arms']),
                                       sharing_j5_j6=sum(r['arms'][k]['wrong_sharing_j5_j6'] for r in ok
                                                         if k in r['arms']))
                               for k in ('adapter_k5', 'oracle_k5', 'adapter_k25')},
               truth_in_beam={k: sum(1 for r in ok if k in r['arms'] and r['arms'][k]['truth_in_beam'])
                              for k in ('adapter_k5', 'oracle_k5', 'adapter_k25')},
               S_by_truth_in_adapter_k5={str(t): cp(sum(leak(r) for r in ok if r['arms']['adapter_k5']['truth_in_beam']
                                                        == t),
                                                    sum(1 for r in ok if r['arms']['adapter_k5']['truth_in_beam'] == t))
                                         for t in (True, False)},
               truth_a_block_fail=sum(not r['truth_a_pass'] for r in ok),
               truth_b_block_fail=cp(sum(not r['truth_b_pass'] for r in ok), len(ok)),
               splits={}, clustered_upper95={})
    for nm, f in [('n_gate_role_4_7', lambda r: r['n_gate_role'] <= 7), ('mixed', lambda r: r['mixed']),
                  ('ctx_hm_in_block', lambda r: r['n_hm_block'] > 0),
                  ('transition_in_block', lambda r: r['n_transition_block'] > 0),
                  ('ref_outside_block', lambda r: r['ref_outside_block'])]:
        for val in (True, False):
            sub = [r for r in ok if bool(f(r)) == val]
            out['splits']['%s=%s' % (nm, val)] = cp(sum(leak(r) for r in sub), len(sub))
    if 'adapter_k25' in (ok[0]['arms'] if ok else {}):
        out['W_k25'] = cp(sum(r['arms']['adapter_k25']['wrong_with_survivors'] > 0 for r in ok), len(ok))
        wid = [r for r in ok if r['v2']['widened']]
        out['operational_widened'] = dict(instances=len(wid), with_k25_wrong_survivor=sum(
            r['arms']['adapter_k25']['wrong_with_survivors'] > 0 for r in wid),
            wrong58=sum(r['v2']['outcome']['wrong58'] for r in wid),
            j9_wrong=sum(r['v2']['outcome']['j9_wrong_bits'] > 0 for r in wid))
    for unit, key in sizes_by.items():
        out['clustered_upper95'][unit] = deff_ub(S, len(ok), list(Counter(key(r) for r in ok).values()))
    v = [r['v2']['outcome'] for r in ok if not r['v2']['widened']]
    out['v2_adapter_descriptive_non_widened'] = dict(roles=len(v), accept=sum(o['accept'] for o in v),
                                                     exact58=sum(o['exact58'] for o in v),
                                                     wrong58=sum(o['wrong58'] for o in v),
                                                     j9_commits=sum(o['j9_committed'] for o in v),
                                                     j9_wrong_roles=sum(o['j9_wrong_bits'] > 0 for o in v))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--code-check', action='store_true')
    a = ap.parse_args()
    if Path(a.out).exists():
        sys.exit('%s exists; refusing to overwrite' % a.out)
    R = STUDY/'results'
    recs = [json.loads(x) for x in open(R/('%s_records.jsonl' % a.name)) if x.strip()]
    grps = [json.loads(x) for x in open(R/('%s_groups.jsonl' % a.name)) if x.strip()]
    run = json.loads((R/('%s_run.json' % a.name)).read_text())
    last = run['starts'][-1]
    problems = []
    keys = [(r['src'], int(r['g']), r['m']) for r in recs]
    if len(set(keys)) != len(keys):
        problems.append('duplicate instance records')
    if len(set((g['src'], g['g']) for g in grps)) != len(grps):
        problems.append('duplicate group records')
    notes = []
    for k, gl in last['instances'].items():
        src, m = k.rsplit('/m', 1)
        have = set(g for s, g, mm in keys if s == src and mm == int(m))
        if have != set(gl):
            msg = '%s: %d of %d instances recorded' % (k, len(have & set(gl)), len(gl))
            (notes if src == SECOND else problems).append(msg)   # the second capture is descriptive only
    for src, gl in last['groups'].items():
        if set(g['g'] for g in grps if g['src'] == src) != set(gl):
            (notes if src == SECOND else problems).append('%s: group records incomplete' % src)
    if not a.code_check:
        if run.get('arm') != 'dev':
            problems.append('not the DEV arm')
        man = set()
        for s in run['starts']:
            p1, p2 = s.get('preflight_e1', {}), s.get('preflight_v2', {})
            if not p1.get('frozen') or p1.get('mismatches') or p1.get('missing') or p1.get('uncommitted'):
                problems.append('a start was not frozen cleanly')
            if p2.get('manifest_sha256') != V2_MANIFEST_SHA256 or p2.get('mismatches'):
                problems.append('a start did not run under v2 591ef086')
            man.add(p1.get('manifest_sha256'))
        if len(man) != 1:
            problems.append('starts ran under different E1 manifests')
    keyfail = set((g['src'], g['g']) for g in grps if g['key_fail'])
    gi = {(g['src'], g['g']): g for g in grps}

    def inst(src, m, excluded=False):
        return [r for r in recs if r['src'] == src and r['m'] == m and (((r['src'], r['g']) in keyfail) == excluded)]
    sizes_by = {'source': lambda r: r['src'], 'dump': lambda r: gi[(r['src'], r['g'])]['dump'],
                'minute': lambda r: r['g']//50}
    by = {'%s/m%d' % (s, m): arm_summary(inst(s, m), sizes_by)
          for s, m in sorted(set((r['src'], r['m']) for r in recs))}
    excluded = {'%s/m%d' % (s, m): arm_summary(inst(s, m, True), sizes_by)
                for s, m in sorted(set((r['src'], r['m']) for r in recs)) if inst(s, m, True)}
    out = dict(name=a.name, code_check=a.code_check, problems=problems, notes=notes,
               thresholds=dict(N_MIN=N_MIN, N7_MIN=N7_MIN, AUDIT_MAX=AUDIT_MAX, ERROR_MAX=ERROR_MAX, RB_MAX=RB_MAX,
                               RHO=RHO),
               by_capture_and_m=by, key_audit_excluded=excluded)
    pg = [g for g in grps if g['src'] == PRIMARY]
    rg = [g for g in pg if (g['src'], g['g']) not in keyfail and g['n_gate_role'] >= 4]
    out['groups'] = {src: dict(groups=sum(g['src'] == src for g in grps),
                               key_fail=sum(1 for g in grps if g['src'] == src and g['key_fail']),
                               role_truth_b_fail_n_gate_ge4=cp(
                                   sum(1 for g in grps if g['src'] == src and not g['key_fail'] and
                                       g['n_gate_role'] >= 4 and g['role_b_fail_frames'] > 0),
                                   sum(1 for g in grps if g['src'] == src and not g['key_fail'] and
                                       g['n_gate_role'] >= 4)),
                               role_truth_b_failed_frames=sum(g['role_b_fail_frames'] for g in grps if g['src'] == src),
                               role_tcx20_frames=sum(g['n_tcx_role'] for g in grps if g['src'] == src))
                     for src in sorted(set(g['src'] for g in grps))}
    if problems and not a.code_check:
        out['decision'] = dict(verdict='INCOMPLETE', reason=problems)
    elif PRIMARY not in set(r['src'] for r in recs):
        out['decision'] = dict(verdict='NOT_APPLICABLE', reason='no primary-capture records (code check)')
    else:
        C = dict(audit_k=sum(1 for g in pg if g['key_fail']), audit_n=len(pg),
                 err_k=sum(1 for m in (4, 5, 6, 7) for r in inst(PRIMARY, m) if 'error' in r),
                 err_n=sum(len(inst(PRIMARY, m)) for m in (4, 5, 6, 7)),
                 rb_k=sum(1 for g in rg if g['role_b_fail_frames'] > 0), rb_n=len(rg))
        for m in (4, 5, 6, 7):
            ok = [r for r in inst(PRIMARY, m) if 'error' not in r]
            C['N%d' % m], C['S%d' % m] = len(ok), sum(leak(r) for r in ok)
        ok4 = [r for r in inst(PRIMARY, 4) if 'error' not in r]
        C['W4'] = sum(r['arms']['adapter_k25']['wrong_with_survivors'] > 0 for r in ok4)
        d = verdict(C)
        d['counts'] = C
        s4b = by.get('%s/m4' % SECOND)
        d['second_capture_m4_leaks'] = s4b['S_union'] if s4b else None
        d['pass_qualified_by_second_capture'] = bool(d['verdict'] == 'PASS' and s4b and s4b['S_union']['k'] > 0)
        d['clustered_upper95_m4'] = by['%s/m4' % PRIMARY]['clustered_upper95']
        out['decision'] = d
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out['decision'], indent=1))


if __name__ == '__main__':
    main()
