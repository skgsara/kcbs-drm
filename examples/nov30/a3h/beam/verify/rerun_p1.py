"""Real (not sub-simulated) Stage-2 runs with P1 = 1, B2 = 256 on condition-A roles whose Stage-1 rank is 1.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h/beam/verify/rerun_p1.py 308,234,230,313   # -> verify/rerun_p1.jsonl

Imports the study's pipeline unchanged (read-only), redirects its outputs into verify/rerun_cases/, uses the
same seed, B1 = 256, K = 0 (no Stage 4), 2 probe processes. Purpose: test whether the README's P1 = 1
sub-simulation rows (role 3: 3/1/0/0; role 2) are exact, since simulate_beam can only see children the main
P1 = 32 run scored. Condition A = ORACLE reference (true role r-1), as in the study.
"""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY))
import numpy as np  # noqa: E402
import pipeline as P  # noqa: E402

OUT = HERE/'rerun_cases'
(OUT/'cases').mkdir(parents=True, exist_ok=True)
P.RESULTS = OUT                      # pipeline writes its npz stores under RESULTS/'cases'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids')
    a0 = ap.parse_args()
    Z = np.load(STUDY/'results/cases.npz')
    rows = json.loads((STUDY/'results/cases.json').read_text())['rows']
    a = argparse.Namespace(cond='A', null=False, B1=256, P1=1, B2=256, K=0, truth_prefix=False, stage1_only=False, tag='_p1')
    with P.term_pool(2) as pool, P.term_probe() as tp:
        for i in [int(x) for x in a0.ids.split(',')]:
            res = P.run_case(Z, rows[i], a, pool, tp)
            keep = dict(id=i, role=rows[i]['role'], args=vars(a), stage1_rank=res['stage1']['truth_final_rank'],
                        stage2_steps=res['stage2']['steps'], stage2_truth_final_rank=res['stage2']['truth_final_rank'],
                        seconds=res['seconds'])
            with open(HERE/'rerun_p1.jsonl', 'a') as f:
                f.write(json.dumps(keep, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)) + '\n')
            print(i, keep['stage1_rank'], [(s['step'], s.get('truth_rank'), s.get('survives')) for s in keep['stage2_steps']],
                  keep['stage2_truth_final_rank'], '%.0fs' % keep['seconds'], flush=True)


if __name__ == '__main__':
    main()
