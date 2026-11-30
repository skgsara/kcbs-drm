"""Evidence (i) in a joint search: exhaustive two-byte enumerations with the exact TCX20 gate.

    python3 work/a3h/tcx20/scripts/stage4_tcx.py [--cases-a 10] [--cases-b 5]

Analogue of work/handoff-check/synthetic/stage4.py for TCX20.  Syn-dev music groups (same
eligibility as l2_test.py: >= 5 scored cycles).  Everything except the two enumerated bytes is
TRUE (oracle: true prefix and true other bytes).  All 65,536 pairs; every TCX20 frame of the
role is decoded for every pair.
  mode A: (j8, j9);  mode B: (j9, j10) (roles 1-2 only; role 3's j10 is clear).
Gate: tcxprobe.canonical(strict=True) on every TCX20 frame of the role; also reported with the
near-exact variant (strict=False).  Survivors are ranked by full-spectrum cross-role continuity
(mean cos(smooth3|x|) to the true role r-1 frame over scored cycles; oracle reference for r=2,3).
Pairs whose decoded |x| equals the truth on every TCX20 frame of the role are counted as truth's
class (they differ only in signs / residual bits / LSB-free bits).
Writes results/stage4_tcx.json.
"""
import argparse, time
import numpy as np
from common import *  # noqa


def groups_of(fr):
    return [fr[60*g:60*g + 60] for g in range(len(fr)//60)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases-a', type=int, default=10)
    ap.add_argument('--cases-b', type=int, default=5)
    ap.add_argument('--seed', type=int, default=11)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(a.seed)
    cases = []
    with TcxPool(2) as tp:
        for pool, name in sources('music'):
            fr, _ = load_source(pool, name)
            G = groups_of(fr)
            if not G:
                continue
            R = tp.light(np.stack(G), compact=320)
            for g, grp in enumerate(G):
                ok = is_tcx20(grp) & (R['kind'][g] == 1) & (R['vals'][g][:, 1] == 1)
                for r in (1, 2, 3):
                    cyc = [c for c in range(15) if ok[4*c + r] and ok[4*c + r - 1]]
                    allt = [c for c in range(15) if is_tcx20(grp)[4*c + r]]
                    if len(cyc) >= 5:
                        cases.append(dict(src=name, g=g, r=r, cyc=cyc, allt=allt, grp=grp,
                                          ref=np.abs(R['x'][g][[4*c + r - 1 for c in cyc]].astype(np.float64)),
                                          hm=int((R['ac_hm'][g][[4*c + r for c in allt]] != 0).sum())))
        res = []
        plan = [('A', (8, 9), i) for i in rng.choice(len(cases), a.cases_a, replace=False)]
        cb = [i for i, c in enumerate(cases) if c['r'] in (1, 2)]
        plan += [('B', (9, 10), i) for i in rng.choice(cb, a.cases_b, replace=False)]
        pairs = np.stack(np.meshgrid(np.arange(256), np.arange(256), indexing='ij'), -1).reshape(-1, 2)
        for mode, (j1, j2), ci in plan:
            c = cases[ci]
            T = c['grp'][[4*cc + c['r'] for cc in c['allt']]]          # all TCX20 frames of the role
            n = len(T)
            X = np.repeat(T[None], len(pairs), 0)
            X[:, :, 1 + 3*j1] ^= pairs[:, 0, None].astype(np.uint8)
            X[:, :, 1 + 3*j2] ^= pairs[:, 1, None].astype(np.uint8)
            rec = tp.light(X.reshape(-1, 33), compact=1)
            g1 = canonical(rec, X.reshape(-1, 33))['ok'].reshape(len(pairs), n)
            g2 = canonical(rec, X.reshape(-1, 33), strict=False)['ok'].reshape(len(pairs), n)
            surv = np.where(g1.all(1))[0]
            surv2 = np.where(g2.all(1))[0]
            # score survivors (incl. truth = index 0) by full-spectrum continuity on scored cycles
            sidx = [c['allt'].index(cc) for cc in c['cyc']]
            Xs = X[surv][:, sidx]
            rs = tp.light(Xs.reshape(-1, 33), compact=320).reshape(len(surv), len(sidx))
            xa = np.abs(rs['x'].astype(np.float64))
            score = cosine(smooth3(xa), smooth3(c['ref'][None])).mean(1)
            # truth's |x| class on all TCX20 frames
            ra = tp.light(X[surv].reshape(-1, 33), compact=320).reshape(len(surv), n)
            same = (np.abs(ra['x'].astype(np.int32)) == np.abs(ra['x'][0:1].astype(np.int32))).all((1, 2))
            t = int(np.where(surv == 0)[0][0])
            distinct = ~same
            higher = int((score[distinct] > score[t]).sum())
            margin = float(score[t] - score[distinct].max()) if distinct.any() else None
            item = dict(mode=mode, bytes=[j1, j2], src=c['src'], g=c['g'], r=c['r'], tcx20_frames=n,
                        hm_frames=c['hm'], scored_frames=len(sidx), truth_passes=bool(g1[0].all()),
                        survivors_strict=int(len(surv) - 1), survivors_near_exact=int(len(surv2) - 1),
                        truth_class_size=int(same.sum()), distinct_false_survivors=int(distinct.sum()),
                        per_frame_pass_wrong=round(float(g1[1:].mean()), 4),
                        truth_rank_among_distinct=higher + 1, margin_vs_best_distinct=margin)
            res.append(item)
            print(item, round(time.time() - t0, 1), flush=True)
    out = dict(items=res, oracle_conditions='true bytes everywhere except the two enumerated; true role r-1 '
                                            'reference for the continuity ranking (oracle for r=2,3)',
               probe_sha256=sha256(OUT/'probe/tcx_probe'), seconds=round(time.time() - t0, 1))
    for mode in ('A', 'B'):
        its = [i for i in res if i['mode'] == mode]
        out['summary_' + mode] = dict(
            cases=len(its), truth_passes=sum(i['truth_passes'] for i in its),
            survivors_strict_median=float(np.median([i['survivors_strict'] for i in its])),
            survivors_strict=[i['survivors_strict'] for i in its],
            distinct_false_survivors=[i['distinct_false_survivors'] for i in its],
            truth_class_sizes=[i['truth_class_size'] for i in its],
            truth_first_among_distinct=sum(i['truth_rank_among_distinct'] == 1 for i in its))
    jdump(out, RESULTS/'stage4_tcx.json')
    print(out['summary_A'], out['summary_B'])


if __name__ == '__main__':
    main()
