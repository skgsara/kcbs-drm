"""End-to-end condition-B pipeline (role 1) with a chosen Stage 2 and the enum-probe Stage 4.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/e2e.py --split tuning --ids ... --N 16 [--null] [--floor F]

Stage 2 = 'd224' (see stage2.py): S176 over all 65,536 (j5, j6); top B6 = 4096 by S176; S200 over their
1,048,576 j7 children; rank by S200; the top M re-ranked by max over j8 of S224 (hash tie-break).
Stage 4 on the top-N prefixes (stage4.py).  Decision:
select the class with the highest prev; accept only if the same class has the strictly highest self; and
(if --floor) only if its prev >= floor.  Also reported (no extra decode):
  removed : the same decision with every survivor of the TRUE prefix removed from the pool (any accept is wrong)
  null    : with --null, the reference role 0 comes from another group of another source (beam.pick_null_ref)
LABELS are used only to score outcomes.  -> results/e2e_<split><_null><tag>.jsonl
"""
import argparse
import json
import time

import numpy as np

from common import Role1, EnumPool, EnumProbe, term_probe, RESULTS, tie_key, split_of, ROWS
import stage4
from stage2_d2 import d2_rank

B6 = 4096


def stage2_defer(r, pool):
    truth5 = r.known
    seed = 7919*r.id + (1 if r.null else 0)
    xy = np.arange(65536)
    p56 = np.stack([xy >> 8, xy & 255], 1).astype(np.uint8)
    res = pool.map(r.frame_jobs([5, 6], p56, 176))
    s176 = np.stack([x[0] for x in res]).mean(0)
    o = np.lexsort((tie_key(np.concatenate([np.repeat(truth5[None], 65536, 0), p56], 1), seed), -s176.astype(np.float64)))
    top6 = p56[o[:B6]]
    c7 = np.concatenate([np.repeat(top6, 256, 0), np.tile(np.arange(256), B6)[:, None]], 1).astype(np.uint8)
    res = pool.map(r.frame_jobs([5, 6, 7], c7, 200))
    s200 = np.stack([x[0] for x in res]).mean(0)
    o7 = np.lexsort((tie_key(np.concatenate([np.repeat(truth5[None], len(c7), 0), c7], 1), seed), -s200.astype(np.float64)))
    return c7[o7], s200[o7]


def stage2_d224(r, pool, M):
    """'defer' ranking, then its top-M re-ranked by max over j8 of the H = 224 score (frozen Stage 2)."""
    ranked, s200 = stage2_defer(r, pool)
    top = ranked[:M]
    t8 = np.concatenate([np.repeat(top, 256, 0), np.tile(np.arange(256), M)[:, None]], 1).astype(np.uint8)
    res = pool.map(r.frame_jobs([5, 6, 7, 8], t8, 224))
    mx = np.stack([x[0] for x in res]).mean(0).reshape(M, 256).max(1)
    seed = 7919*r.id + (1 if r.null else 0)
    o = np.lexsort((tie_key(np.concatenate([np.repeat(r.known[None], M, 0), top], 1), seed), -mx.astype(np.float64)))
    hit = np.flatnonzero((ranked == r.case.truth[5:8][None]).all(1))
    return top[o], mx[o], (int(hit[0]) + 1 if len(hit) else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['tuning', 'evaluation'], required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--N', type=int, default=8)
    ap.add_argument('--M', type=int, default=256)
    ap.add_argument('--P', type=int, default=16)
    ap.add_argument('--stage2', choices=['d224', 'd2'], default='d2')
    ap.add_argument('--null', action='store_true')
    ap.add_argument('--floor', type=float, default=None)
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    ids = [int(x) for x in a.ids.split(',')]
    for i in ids:
        assert split_of(ROWS[i]) == a.split and ROWS[i]['role'] == 1
    (RESULTS/'e2e').mkdir(exist_ok=True, parents=True)
    jl = open(RESULTS/('e2e_%s%s%s.jsonl' % (a.split, '_null' if a.null else '', a.tag)), 'a')
    with EnumPool(2) as pool, term_probe() as tp0, term_probe() as tp1:
        probes = pool.probes
        for cid in ids:
            t0 = time.time()
            r = Role1(cid, tp0, null=a.null)
            truth = r.case.truth
            if a.stage2 == 'd2':
                f = RESULTS/'stage2'/('case%d.npz' % cid)
                z = np.load(f) if (f.exists() and not a.null) else None
                kw = dict(s176=z['s176'], c7=z['c7'], s200=z['s200']) if z is not None and 'c7' in z else {}
                d2 = d2_rank(r, pool, a.P, **kw)      # reuses this case's stored S176/S200 (same inputs) if present
                ranked, sc = d2['ranked'], d2['score']
                defer_rank = dict(rank56_S176=d2['rank56_S176'], rank56_maxS200=d2['rank56_maxS200'])
            else:
                ranked, sc, defer_rank = stage2_d224(r, pool, a.M)
            hit = np.flatnonzero((ranked == truth[5:8][None]).all(1))
            s2rank = int(hit[0]) + 1 if len(hit) else None
            tie_n = int((sc >= sc[min(a.N, len(sc)) - 1]).sum())
            t2 = time.time() - t0
            prefixes = [np.concatenate([r.known, ranked[k]]).astype(np.int64) for k in range(min(a.N, len(ranked)))]
            parts = stage4.run_prefixes(r, prefixes, probes, [tp0, tp1])
            jf = stage4.j10_free_bits(r, tp0)
            is_t = [bool((p[5:8] == truth[5:8]).all()) for p in prefixes]
            d = stage4.decide(parts, truth, jf, a.floor)
            d_nofloor = stage4.decide(parts, truth, jf, None)
            rem = [p for p, t in zip(parts, is_t) if not t]
            d_rem = stage4.decide(rem, truth, jf, a.floor) if any(is_t) else None
            d_rem_nofloor = stage4.decide(rem, truth, jf, None) if any(is_t) else None
            out = dict(id=cid, source=r.row['source'], split=a.split, null=a.null, ref_gid=int(r.case.ref_gid),
                       n_lr=int(len(r.L)), n_scored=int(len(r.cyc)), n_self_pairs=len(r.pairs), N=a.N, floor=a.floor,
                       stage2_truth_rank=s2rank, stage2_defer_truth_rank=defer_rank, stage2=a.stage2, M=a.M, P=a.P, n_tied_at_cut=tie_n,
                       truth_prefix_handed_on=bool(any(is_t)), j10_free_bits=jf,
                       stage4_prefixes=[p['info'] for p in parts], decision=d, outcome=stage4.outcome(d),
                       outcome_nofloor=stage4.outcome(d_nofloor), decision_nofloor=d_nofloor,
                       removed=None if d_rem is None else dict(decision=d_rem, outcome=stage4.outcome(d_rem),
                                                               outcome_nofloor=stage4.outcome(d_rem_nofloor),
                                                               decision_nofloor=d_rem_nofloor),
                       truth_prev_rank=d_nofloor.get('truth_prev_rank'), truth_self_rank=d_nofloor.get('truth_self_rank'),
                       seconds_stage2=round(t2, 1), seconds=round(time.time() - t0, 1))
            sv = {}
            for i, p in enumerate(parts):
                if len(p['masks']):
                    sv['p%d_masks' % i] = p['masks'].astype(np.uint8)
                    sv['p%d_prev' % i] = p['prev'].astype(np.float32)
                    sv['p%d_self' % i] = p['self'].astype(np.float32)
                    sv['p%d_keys' % i] = p['keys']
            sv['is_truth_prefix'] = np.array(is_t)
            np.savez_compressed(RESULTS/'e2e'/('%s_case%d%s%s.npz' % (a.split, cid, '_null' if a.null else '', a.tag)), **sv)
            jl.write(json.dumps(out, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)) + '\n')
            jl.flush()
            print(cid, r.row['source'], 'lr', out['n_lr'], 's2rank', s2rank, 'outcome', out['outcome'], 'nofloor', out['outcome_nofloor'],
                  'removed', None if d_rem is None else out['removed']['outcome_nofloor'], 'classes', d.get('n_classes'),
                  'sel_prev', d.get('selected_prev'), '%.0fs' % out['seconds'], flush=True)


if __name__ == '__main__':
    main()
