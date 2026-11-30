"""Sum the per-run seconds recorded in the receipts -> results/compute.json."""
import json
from pathlib import Path

R = Path(__file__).resolve().parent.parent/'results'


def jl(name, key='seconds'):
    p = R/name
    if not p.exists():
        return None
    return round(sum(json.loads(l)[key] for l in open(p)), 1)


out = dict(
    validate_enum=json.loads((R/'validate_enum.json').read_text())['seconds'],
    stage4_equiv=round(sum(r['seconds_enum'] for r in json.loads((R/'stage4_equiv.json').read_text())['rows']), 1),
    stage2_tuning=jl('stage2_tuning.jsonl'), stage2_d2_tuning=jl('stage2_d2_tuning.jsonl'),
    e2e_tuning=jl('e2e_tuning.jsonl'), e2e_tuning_null=jl('e2e_tuning_null.jsonl'),
    e2e_evaluation=jl('e2e_evaluation.jsonl'), e2e_evaluation_null=jl('e2e_evaluation_null.jsonl'),
    bench=(json.loads((R/'bench_enum.json').read_text())['enum_seconds'] + json.loads((R/'bench_enum.json').read_text())['full_decode_seconds'])
    if (R/'bench_enum.json').exists() else None,
    note='wall seconds of the recorded runs (2 probe workers where parallel); excludes builds (~1 s), smoke tests (~1 min) and the analysis scripts')
out['total_recorded_seconds'] = round(sum(v for k, v in out.items() if isinstance(v, (int, float))), 1)
(R/'compute.json').write_text(json.dumps(out, indent=1))
print(out)
