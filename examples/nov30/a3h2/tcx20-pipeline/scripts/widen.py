"""Exploratory, post hoc (NOT part of the frozen rule): widen the beam when the k = 5 pool is empty.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/scripts/widen.py --split eval [--k 25]

An empty pool (every final prefix killed by the strict gate) is a blind signal that the beam lost the truth.
For every case of the split's records whose k = 5 main pool is empty and that is eligible under the frozen primary
rule, the same case (same simulated mask, same seed) is rerun with beam width --k; the frozen selection and accept
rule (z* from calibration.json, primary) is applied to the wider pool.  This rule was conceived after the
calibration run and was not frozen before the evaluation run, so its evaluation figures are exploratory.
Writes results/widen_<split>.json.
"""
import argparse, json, time, zlib
import numpy as np
from pipelib import TcxPool, SPLIT, RESULTS, CaseRun, build_cases, select, jdump
from evalib import load, decision, outcome, cp


def case_seed(c, salt=0):
    return zlib.crc32(('%s/%d/%d' % (c['src'], c['g'], salt)).encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', required=True, choices=['cal', 'eval'])
    ap.add_argument('--k', type=int, default=25)
    a = ap.parse_args()
    cal = json.loads((RESULTS/'calibration.json').read_text())
    pr = cal['chosen_primary']
    R = load(RESULTS/('%s_records.jsonl' % a.split))
    todo = [r for r in R if (r['n_tcx'] - r['n_hm']) >= pr['K'] and r['k']['5']['main'].get('status') == 'empty']
    t0 = time.time()
    rows = []
    with TcxPool(2) as tp:
        cases, _ = build_cases(tp, sorted(set(r['src'] for r in todo)))
        idx = {(c['src'], c['g']): c for c in cases}
        for r in todo:
            c = idx[(r['src'], r['g'])]
            cr = CaseRun(tp, c, case_seed(c, 0))
            assert list(cr.truth) == r['truth']
            mu0, sd0, _ = cr.null(400)
            beams, _ = cr.beam(a.k)
            cands = cr.pool(beams)
            s = select(cr.classes(cands), mu0, sd0)
            tpre = cr.truth[:3]
            row = dict(src=r['src'], g=r['g'], truth=r['truth'], n_tcx=r['n_tcx'], n_gate=r['n_tcx'] - r['n_hm'],
                       truth_in_beam=tpre in beams, truth_beam_rank=(beams.index(tpre) + 1) if tpre in beams else None,
                       nonempty_prefixes=sum(len(cr.enumerate(p)) > 0 for p in beams), sel=s,
                       decision=decision(s, pr['zstar']), seconds=round(time.time() - t0, 1))
            rows.append(row)
            print(row['src'], row['g'], row['truth_in_beam'], s.get('status'), s.get('correct'), s.get('agree'),
                  row['decision'], row['seconds'], flush=True)
    o = [outcome(x['sel'], pr['zstar'], x['truth']) for x in rows]
    out = dict(split=a.split, k=a.k, rule='exploratory post hoc; frozen selection/accept rule applied to the wider pool',
               cases=len(rows), truth_in_wide_beam=cp(sum(x['truth_in_beam'] for x in rows), len(rows)),
               accept=cp(sum(x['accept'] for x in o), len(rows)), correct=cp(sum(x['correct'] for x in o), len(rows)),
               exact_j5_j8=cp(sum(x['exact58'] for x in o), len(rows)),
               false_accept=cp(sum(x['fa'] for x in o), len(rows)),
               still_empty=sum(1 for x in rows if x['sel'].get('status') == 'empty'), rows=rows,
               seconds=round(time.time() - t0, 1))
    jdump(out, RESULTS/('widen_%s.json' % a.split))
    print(json.dumps({k: v for k, v in out.items() if k != 'rows'}, indent=1))


if __name__ == '__main__':
    main()
