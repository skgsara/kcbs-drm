"""Real-broadcast labelled check of the prefix-determined continuity score: role 1, byte j4.

    python3 work/a3h/tcx20/scripts/l2_broadcast_role1.py [--min-cycles 5]

In KCBS the text side channel gives role 0 (all 11 bytes) and role 1 j0..j4.  So on the DEV
captures, role 1 j4 can be scored in exactly A2's L2 condition with no oracle at all:
  known   : role 1 j0..j3 (text), role 0 j0..j10 (text)   -> reference = role 0 frame of the cycle
  target  : role 1 j4 (truth = text ks[15], used only to score)
  unknown : role 1 j5..j10 (left as received, i.e. still masked = effectively random)
Groups: ks[0..15] all CRC-supported; groups whose role-0 TCX20 frames fail the exact canonical
gate (layout_termination.json: wrong text keys) are excluded.  Scored cycles: role-1 frame and
role-0 frame both TCX20 and not ACELP->TCX transition (role-1 bit 8, last_core_bs, is the MSB of
role-1 j0, which is text-known).  Controls: shuffled reference (role-0 frames of another group,
>= 50 groups away).  Writes results/l2_broadcast_role1.json.
"""
import argparse, json, time
import numpy as np
from common import *  # noqa
from l2_test import score_candidates, rank_stats, SCORES


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--min-cycles', type=int, default=5)
    ap.add_argument('--nc', type=int, default=320)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(7)
    lt = json.loads((RESULTS/'layout_termination.json').read_text())
    bad_groups = set(int(g) for g in lt['positive']['broadcast_failing_groups'])
    G, inputs = dev_groups()
    out = dict(inputs_sha256=inputs, excluded_wrong_key_groups=sorted(bad_groups), captures={})
    allitems = []
    with TcxPool(2) as tp:
        for cap, rows in G.items():
            cases = []
            for c, g, ks, crc in rows:
                if not np.all(crc[:16]) or c in bad_groups:
                    continue
                f = g.copy()
                f[0::4, 1 + KEYED] ^= np.asarray(ks[:11], np.uint8)          # role 0 clear
                f[1::4, 1 + KEYED[:5]] ^= np.asarray(ks[11:16], np.uint8)     # role 1 j0..j4 clear
                r0, r1 = f[0::4], f[1::4]
                ok0 = is_tcx20(r0) & (r0[:, 1] >> 7 == 1)    # last_core_bs = frame bit 8 = MSB of payload byte 0
                ok1 = is_tcx20(r1) & (r1[:, 1] >> 7 == 1)
                cyc = np.where(ok0 & ok1)[0]
                if len(cyc) >= a.min_cycles:
                    cases.append((c, r1[cyc], r0[cyc]))
            print(cap, 'cases', len(cases), flush=True)
            ref_all = [tp.light(r0c, compact=a.nc) for _, _, r0c in cases]
            items = []
            for ci, (c, F, R0) in enumerate(cases):
                ref = np.abs(ref_all[ci]['x'].astype(np.float64))
                if not np.all(ref_all[ci]['kind'] == 1):
                    continue
                far = [k for k, (c2, _, _) in enumerate(cases) if abs(c2 - c) >= 50]
                o = far[rng.integers(len(far))]
                ro = np.abs(ref_all[o]['x'].astype(np.float64))
                shuf = ro[rng.integers(0, len(ro), len(F))]
                S = len(F)
                X = np.repeat(F[None], 256, 0).copy()
                X[:, :, 1 + 3*4] ^= np.arange(256, dtype=np.uint8)[:, None]   # candidate delta on plaintext j4
                rc = tp.light(X.reshape(-1, 33), compact=a.nc).reshape(256, S)
                sc, valid = score_candidates(rc, ref, 4, False)
                scs, _ = score_candidates(rc, shuf, 4, False)
                it = dict(capture=cap, counter=int(c), S=S, valid=int(valid.sum()), true_valid=bool(valid[0]))
                for k in SCORES:
                    rk, t1, ties = rank_stats(sc[k]); it[k] = dict(rank=rk, top1=t1, ties=ties)
                    rk, t1, ties = rank_stats(scs[k]); it[k + '_shuf'] = dict(rank=rk, top1=t1, ties=ties)
                items.append(it)
            allitems += items
    summ = {}
    for cap in ['all'] + list(G):
        its = [i for i in allitems if cap == 'all' or i['capture'] == cap]
        if not its:
            continue
        d = dict(items=len(its), true_rejected=int(sum(not i['true_valid'] for i in its)),
                 frames_median=float(np.median([i['S'] for i in its])))
        for k in SCORES:
            for var in ('', '_shuf'):
                rk = np.array([i[k + var]['rank'] for i in its]); t1 = np.array([i[k + var]['top1'] for i in its])
                d[k + var] = dict(top1=round(float(t1.mean()), 3), top5=round(float((rk <= 5).mean()), 3),
                                  median_rank=float(np.median(rk)))
        summ[cap] = d
    out['summary'] = summ
    out['a2_best_l2_top1_tcx20_j4'] = dict(score='params', top1=0.50, note='syn-dev, 52 items, 5 sources')
    out['oracle_conditions'] = 'none: every input used to score is text-known in KCBS; truth ks[15] only labels'
    out['seconds'] = round(time.time() - t0, 1)
    out['items'] = allitems
    jdump(out, RESULTS/'l2_broadcast_role1.json')
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
