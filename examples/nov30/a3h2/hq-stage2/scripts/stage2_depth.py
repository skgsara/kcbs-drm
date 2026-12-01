"""Supplementary tuning measurement: how deep must the d224 re-rank reach?  For each tuning case of
stage2_tuning.jsonl, re-rank the top-M (M = 4096) of the 'defer' S200 ranking by max over j8 of S224 and
record the truth's rank after re-ranking for M in {256, 512, 1024, 2048, 4096} (a re-rank of the top-M only).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/stage2_depth.py   -> results/stage2_depth.jsonl
Uses results/stage2/case<id>.npz (s176, c7, s200) from stage2.py.
"""
import json
import time

import numpy as np

from common import Role1, EnumPool, term_probe, RESULTS, tie_key

B6, MMAX = 4096, 4096
MS = (256, 512, 1024, 2048, 4096)


def main():
    rows = [json.loads(l) for l in open(RESULTS/'stage2_tuning.jsonl')]
    done = set()
    p = RESULTS/'stage2_depth.jsonl'
    if p.exists():
        done = {json.loads(l)['id'] for l in open(p)}
    jl = open(p, 'a')
    with EnumPool(2) as pool, term_probe() as tp:
        for row in rows:
            cid = row['id']
            if cid in done:
                continue
            t0 = time.time()
            z = np.load(RESULTS/'stage2'/('case%d.npz' % cid))
            r = Role1(cid, tp)
            truth = r.case.truth
            seed = 7919*cid
            xy = np.arange(65536)
            p56 = np.stack([xy >> 8, xy & 255], 1).astype(np.uint8)
            o176 = np.lexsort((tie_key(np.concatenate([np.repeat(truth[None, :5], 65536, 0), p56], 1), seed),
                               -z['s176'].astype(np.float64)))
            tset = set((o176[:B6]).tolist())
            c7, s200 = z['c7'], z['s200']
            di = np.flatnonzero(np.isin(c7[:, 0].astype(np.int64)*256 + c7[:, 1], list(tset)))
            tk = tie_key(np.concatenate([np.repeat(truth[None, :5], len(di), 0), c7[di]], 1), seed)
            od = di[np.lexsort((tk, -s200[di].astype(np.float64)))]
            top = c7[od[:MMAX]]
            hit = np.flatnonzero((top == truth[5:8][None]).all(1))
            rank_before = int(hit[0]) + 1 if len(hit) else None
            out = dict(id=cid, source=row['source'], n_lr=row['n_lr'], defer_rank=row['defer']['truth_rank'],
                       rank_before_in_top4096=rank_before, check_defer_rank_matches=(rank_before == row['defer']['truth_rank'] or
                                                                                     (rank_before is None and (row['defer']['truth_rank'] or 10**9) > MMAX)))
            if rank_before is not None:
                t8 = np.concatenate([np.repeat(top, 256, 0), np.tile(np.arange(256), len(top))[:, None]], 1).astype(np.uint8)
                res = pool.map(r.frame_jobs([5, 6, 7, 8], t8, 224))
                mx = np.stack([x[0] for x in res]).mean(0).reshape(len(top), 256).max(1)
                tkt = tie_key(np.concatenate([np.repeat(truth[None, :5], len(top), 0), top], 1), seed)
                ranks = {}
                for M in MS:
                    if rank_before > M:
                        ranks[str(M)] = None
                        continue
                    o = np.lexsort((tkt[:M], -mx[:M].astype(np.float64)))
                    ranks[str(M)] = int(np.flatnonzero(o == rank_before - 1)[0]) + 1
                out['d224_rank_by_M'] = ranks
                out['truth_S224max'] = float(mx[rank_before - 1])
                out['best_S224max'] = float(mx.max())
            else:
                out['d224_rank_by_M'] = {str(M): None for M in MS}
            out['seconds'] = round(time.time() - t0, 1)
            jl.write(json.dumps(out) + '\n')
            jl.flush()
            print(out, flush=True)


if __name__ == '__main__':
    main()
