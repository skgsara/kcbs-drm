"""Verifier: protocol-freeze check (hashes vs results/protocol_freeze.json, file mtimes, evaluation start time).
    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/freeze_check.py -> verify/results/freeze_check.json"""
import datetime as dt
import hashlib
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
S = HERE.parent


def h(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def mt(p):
    return dt.datetime.utcfromtimestamp(Path(p).stat().st_mtime).strftime('%H:%M:%S')


fz = json.loads((S/'results/protocol_freeze.json').read_text())
out = dict(scripts={k: dict(frozen=v, now=h(S/'scripts'/k), match=v == h(S/'scripts'/k), mtime=mt(S/'scripts'/k))
                    for k, v in fz['scripts_sha256'].items()},
           binary_match=fz['binary_sha256'] == h(S/'hq_enum_probe'),
           protocol_matches_addendum_hash=fz['addendum_A_protocol_sha256'] == h(S/'protocol.md'),
           frozen_utc=fz['frozen_utc'], addendum_utc=fz['addendum_A_utc'])
ev = [json.loads(l) for l in open(S/'results/e2e_evaluation.jsonl')]
end = dt.datetime.utcfromtimestamp((S/'results/e2e_evaluation.jsonl').stat().st_mtime)
dur = sum(d['seconds'] for d in ev)
out['evaluation'] = dict(jsonl_mtime=end.strftime('%H:%M:%S'), sum_seconds=round(dur, 1),
                         implied_start=(end - dt.timedelta(seconds=dur)).strftime('%H:%M:%S'),
                         first_case_seconds=ev[0]['seconds'],
                         earliest_first_result=(end - dt.timedelta(seconds=dur - ev[0]['seconds'])).strftime('%H:%M:%S'))
out['mtimes'] = {p: mt(S/p) for p in ('results/floor.json', 'protocol.md', 'results/protocol_freeze.json', 'scripts/run_eval_e2e.sh',
                                      'results/rule_variants_tuning.json', 'scripts/summarize_e2e.py', 'scripts/rule_variants.py')}
(HERE/'results/freeze_check.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
