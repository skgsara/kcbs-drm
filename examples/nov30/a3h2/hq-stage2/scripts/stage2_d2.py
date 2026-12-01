"""Tuning measurement of the fully deferred Stage 2 ('d2'): every byte is decided one byte late.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/stage2_d2.py [--P 16] [--split tuning] [--ids ...]

  1. S176 over all 65,536 (j5, j6); keep the top B6 = 4096 (hash tie-break)
  2. S200 over their 1,048,576 j7 children; rank the (j5, j6) by max over j7 of S200; keep the top P
  3. S224 over all P x 256 x 256 (j7, j8) children; rank the P x 256 prefixes (j5, j6, j7) by max over j8 of S224
Records the truth's rank at each step (and for P' < P, the rank within the P'-restricted list).
Uses results/stage2/case<id>.npz (s176, c7, s200) from stage2.py when present; otherwise recomputes.
-> results/stage2_d2_<split>.jsonl
"""
import argparse
import json
import time

import numpy as np

from common import Role1, EnumPool, term_probe, RESULTS, tie_key, role1_ids, split_of, ROWS

B6 = 4096
PS = (1, 2, 4, 8, 16, 32)


def d2_rank(r, pool, P, s176=None, c7=None, s200=None):
    truth = r.case.truth
    seed = 7919*r.id + (1 if r.null else 0)
    xy = np.arange(65536)
    p56 = np.stack([xy >> 8, xy & 255], 1).astype(np.uint8)
    if s176 is None:
        res = pool.map(r.frame_jobs([5, 6], p56, 176))
        s176 = np.stack([x[0] for x in res]).mean(0)
    o176 = np.lexsort((tie_key(np.concatenate([np.repeat(r.known[None], 65536, 0), p56], 1), seed), -s176.astype(np.float64)))
    top6 = p56[o176[:B6]]
    if c7 is None:
        c7 = np.concatenate([np.repeat(top6, 256, 0), np.tile(np.arange(256), B6)[:, None]], 1).astype(np.uint8)
        res = pool.map(r.frame_jobs([5, 6, 7], c7, 200))
        s200 = np.stack([x[0] for x in res]).mean(0)
    code56 = c7[:, 0].astype(np.int64)*256 + c7[:, 1]
    keep = np.isin(code56, top6[:, 0].astype(np.int64)*256 + top6[:, 1])
    c7k, s200k, ck = c7[keep], s200[keep], code56[keep]
    u, inv = np.unique(ck, return_inverse=True)
    mx = np.full(len(u), -np.inf)
    np.maximum.at(mx, inv, s200k)
    U = np.stack([u >> 8, u & 255], 1).astype(np.uint8)
    o56 = np.lexsort((tie_key(np.concatenate([np.repeat(r.known[None], len(U), 0), U], 1), seed), -mx))
    U = U[o56]
    t56 = np.flatnonzero((U == truth[5:7][None]).all(1))
    rank56 = int(t56[0]) + 1 if len(t56) else None
    topP = U[:P]
    c78 = np.concatenate([np.repeat(topP, 65536, 0), np.tile(p56, (P, 1))], 1).astype(np.uint8)   # (P*65536, 4)
    res = pool.map(r.frame_jobs([5, 6, 7, 8], c78, 224))
    s224 = np.stack([x[0] for x in res]).mean(0).reshape(P*256, 256)
    mx8 = s224.max(1)
    pref = c78[::256, :3]                                    # (P*256, 3) j5 j6 j7
    tk = tie_key(np.concatenate([np.repeat(r.known[None], len(pref), 0), pref], 1), seed)
    o = np.lexsort((tk, -mx8.astype(np.float64)))
    return dict(s176=s176, rank56_S176=int(np.flatnonzero(o176 == int(truth[5])*256 + int(truth[6]))[0]) + 1,
                rank56_maxS200=rank56, ranked=pref[o], score=mx8[o], tk=tk[o], pref_unsorted=pref, mx8=mx8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--P', type=int, default=16)
    ap.add_argument('--split', default='tuning')
    ap.add_argument('--ids', default='')
    a = ap.parse_args()
    if a.ids:
        ids = [int(x) for x in a.ids.split(',')]
    else:
        ids = [json.loads(l)['id'] for l in open(RESULTS/('stage2_%s.jsonl' % a.split))]
    p = RESULTS/('stage2_d2_%s.jsonl' % a.split)
    done = {json.loads(l)['id'] for l in open(p)} if p.exists() else set()
    jl = open(p, 'a')
    with EnumPool(2) as pool, term_probe() as tp:
        for cid in ids:
            if cid in done:
                continue
            assert split_of(ROWS[cid]) == a.split
            t0 = time.time()
            r = Role1(cid, tp)
            truth = r.case.truth
            f = RESULTS/'stage2'/('case%d.npz' % cid)
            z = np.load(f) if f.exists() else None
            kw = dict(s176=z['s176'], c7=z['c7'], s200=z['s200']) if z is not None and 'c7' in z else {}
            d = d2_rank(r, pool, a.P, **kw)
            hit = np.flatnonzero((d['ranked'] == truth[5:8][None]).all(1))
            rk = int(hit[0]) + 1 if len(hit) else None
            byP = {}
            for P in PS:
                if P > a.P:
                    continue
                sel = np.arange(P*256)            # first P (j5, j6) blocks of the unsorted list
                o = np.lexsort((d['tk'][:0], ))   # placeholder (not used)
                pu = d['pref_unsorted'][sel]
                m8 = d['mx8'][sel]
                tk = d['tk']
                # rank within the P-restricted list
                oo = np.lexsort((np.arange(len(sel)), -m8.astype(np.float64)))
                h = np.flatnonzero((pu[oo] == truth[5:8][None]).all(1))
                byP[str(P)] = int(h[0]) + 1 if len(h) else None
            sc = d['score']
            out = dict(id=cid, source=r.row['source'], n_lr=int(len(r.L)), n_scored=int(len(r.cyc)), P=a.P,
                       rank56_S176=d['rank56_S176'], rank56_maxS200=d['rank56_maxS200'], d2_truth_rank=rk,
                       d2_truth_rank_tie_inclusive=None if rk is None else int((sc >= sc[rk - 1]).sum()),
                       d2_rank_by_P=byP, top_score=float(sc[0]), truth_score=None if rk is None else float(sc[rk - 1]),
                       seconds=round(time.time() - t0, 1))
            jl.write(json.dumps(out) + '\n')
            jl.flush()
            print(out, flush=True)


if __name__ == '__main__':
    main()
