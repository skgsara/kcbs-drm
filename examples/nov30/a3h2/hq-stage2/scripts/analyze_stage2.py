"""Survival curves of the Stage-2 candidates: truth survival to Stage-4 entry vs prefixes handed on.

    python3 work/a3h2/hq-stage2/scripts/analyze_stage2.py --split tuning   -> results/stage2_<split>_summary.json
Cost of handing on N prefixes = N Stage-4 enumerations (2^22 each for role 1).  For 'tie' the cost is the
tie-inclusive count (all candidates scoring >= the truth's score, or the cut's score).
"""
import argparse
import json
from pathlib import Path

import numpy as np

STUDY = Path(__file__).resolve().parent.parent
NS = (1, 2, 4, 8, 16, 32, 64, 128, 256)


def surv(ranks, n):
    return sum(1 for r in ranks if r is not None and r <= n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', default='tuning')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(STUDY/'results'/('stage2_%s%s.jsonl' % (a.split, a.tag)))]
    seen, uniq = set(), []
    for r in rows:
        if r['id'] not in seen:
            seen.add(r['id'])
            uniq.append(r)
    rows = uniq
    cands = {
        'base (control: byte-wise beam, width 256, hash tie-break)': [r['base']['truth_rank'] for r in rows],
        'tie (baseline ranking, whole tie groups handed on; cost = tie-inclusive count)': [r['base']['truth_rank_tie_inclusive'] for r in rows],
        'defer (S176 exhaustive -> top 4096 -> S200 over 1,048,576 children)': [r['defer']['truth_rank'] for r in rows],
        'defer, tie-inclusive': [r['defer']['truth_rank_tie_inclusive'] for r in rows],
    }
    for lam in ('0.25', '0.50', '1.00'):
        cands['self lam=%s (defer top-2048 re-ranked by S200 + lam*SELF200)' % lam] = [r['self']['lam' + lam]['truth_rank'] for r in rows]
    cands['d224 (defer top-256 re-ranked by max_j8 S224)'] = [r['d224_top256']['truth_rank'] for r in rows]
    cands['d224, tie-inclusive'] = [r['d224_top256']['truth_rank_tie_inclusive'] for r in rows]
    d2p = STUDY/'results'/('stage2_d2_%s.jsonl' % a.split)
    if d2p.exists():
        d2 = {json.loads(l)['id']: json.loads(l) for l in open(d2p)}
        if all(r['id'] in d2 for r in rows):
            cands['d2 (fully deferred: (j5,j6) by max_j7 S200, top P=16; then (j5,j6,j7) by max_j8 S224)'] = [d2[r['id']]['d2_truth_rank'] for r in rows]
            cands['d2, tie-inclusive'] = [d2[r['id']]['d2_truth_rank_tie_inclusive'] for r in rows]
            for P in ('1', '2', '4', '8'):
                cands['d2 restricted to the top P=%s (j5,j6)' % P] = [d2[r['id']]['d2_rank_by_P'][P] for r in rows]
            cands['(j5,j6) only: rank by S176 (cost x256 to reach Stage 4)'] = [d2[r['id']]['rank56_S176'] for r in rows]
            cands['(j5,j6) only: rank by max_j7 S200 (cost x256)'] = [d2[r['id']]['rank56_maxS200'] for r in rows]
    out = dict(split=a.split, n_roles=len(rows), ids=[r['id'] for r in rows], N=list(NS),
               survival={k: [surv(v, n) for n in NS] for k, v in cands.items()},
               truth_ranks={k: v for k, v in cands.items()},
               per_role=[dict(id=r['id'], source=r['source'], n_lr=r['n_lr'], n_scored=r['n_scored'],
                              defer_j56_rank_S176=r['defer_j56_truth_rank_S176'], base_j6_rank=r['base_j6_truth_rank'],
                              truth_S200=r['truth_S200'], best_S200=r['best_S200'],
                              pre_tcq_branch_frames_j5=r['pre_tcq_branch_frames_j5'], seconds=r['seconds']) for r in rows],
               lost_before_j7={'base: truth not among the 256 (j5,j6) kept': sum(1 for r in rows if (r['base_j6_truth_rank'] or 10**9) > 256),
                               'defer: truth (j5,j6) not in the top 4096 by S176': sum(1 for r in rows if (r['defer_j56_truth_rank_S176'] or 10**9) > 4096)},
               seconds_total=round(sum(r['seconds'] for r in rows), 1))
    (STUDY/'results'/('stage2_%s%s_summary.json' % (a.split, a.tag))).write_text(json.dumps(out, indent=1))
    print('n =', len(rows))
    for k, v in out['survival'].items():
        print('%-90s' % k[:90], v)
    print(out['lost_before_j7'])


if __name__ == '__main__':
    main()
