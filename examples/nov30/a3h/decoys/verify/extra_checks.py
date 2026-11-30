"""Verifier extra checks (read-only on ../results): trivial pools in the decision-rule outcomes, the case set behind
the '0/25' truth-absent figure, the case-69 double-beat values, gate elimination at 11-15 LR frames, and the
TEST-capture read count implied by the code.  Writes verify/extra_checks.json."""
import json
from pathlib import Path
import numpy as np
V = Path(__file__).resolve().parent
R = V.parent/'results'
d = json.loads((R/'syn_decoys.json').read_text())
ne = json.loads((R/'near_ext_syn.json').read_text())
S0 = np.load(R/'syn_decoys_scores.npz')
out = {}
oc = {}
for x in d['rows']:
    r = x['rule_all']
    wp = sum(e['n'] for e in x['enums'] if e['kind'] != 'truth')
    key = r['outcome'] + ('|pool_is_truth_only' if r['pool'] == 1 else '')
    oc[key] = oc.get(key, 0) + 1
out['rule_all_outcomes_split_by_trivial_pool'] = oc
out['cases_with_any_wrong_candidate_and_self_pairs'] = sum(
    1 for x in d['rows'] if x['rule_all']['pool'] > 1 and x['rule_all']['outcome'] != 'no_self_pairs')
ext_ids = {x['id'] for x in ne['rows']}
out['truth_absent_cases_not_in_extension'] = [
    dict(id=x['id'], n_lr=x['n_lr'], truth_prefix_wrong_survivors=[e['n'] for e in x['enums'] if e['kind'] == 'truth'][0],
         wrong_prefix_survivors=sum(e['n'] for e in x['enums'] if e['kind'] != 'truth'))
    for x in d['rows'] if x['id'] not in ext_ids]
p, s = S0['c69_near_j70_prev'], S0['c69_near_j70_self']
b = int(np.argmax(p))
out['case69_near_j7'] = dict(double_beat_prev=float(p[b]), double_beat_self=float(s[b]),
                             best_self_in_enum=float(s.max()), prev_of_best_self=float(p[int(np.argmax(s))]),
                             truth_prev=0.8353, truth_self=0.693,
                             reported_self_in_summary=0.785)
dec = [(x, e) for x in d['rows'] for e in x['enums'] if e['kind'] == 'decoy' and x['n_lr'] >= 11]
out['stage3_decoys_11_15_lr'] = dict(enumerations=len(dec), eliminated_outright=sum(1 for _, e in dec if e['n'] == 0))
out['test_capture_reads_in_code'] = dict(
    real_decoys_py=['load.load_groups: parse dump + np.load keys', 'sha256(DUMP)', 'sha256(KEYS)'],
    near_ext_py_real=['load.load_groups: parse dump + np.load keys'],
    per_file_total=3, reported_per_file=2,
    note='test runs (~160 s) not enumerated; whether they called load.py is not recorded')
(V/'extra_checks.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
