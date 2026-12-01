#!/usr/bin/env python3
"""EXPLORATORY (not registered): is the FOLLOWING role 0 as good a continuity reference for role 3 as the
same-cycle role 0 is for role 1?

Labelled L2 test in the style of round 1 (work/a3h/tcx20/scripts/l2_test.py), on the ten spent round-2 sources
only: for byte j in 4..8 of the target role, bytes < j are TRUE (oracle prefix, including j0..j3 for role 3),
byte j takes all 256 values, bytes > j carry one random wrong value (role 3's j10 is clear and stays true;
role 1's j10 random).  Score = det (lines determined by bytes <= j; role3=True for role 3), averaged over the
scored cycles.  Reported: strict top-1 (true value scores strictly above all 255 others), top-5, the top-k curve for
k = 1..16 (added after the design review), and the same with a shuffled reference (reference frames from another
source).  det_score treats role 3's j10 as known in the forced-BER test (review nit; r23lib.det_score).  References:
  role 1: role 0 of the same cycle (20 ms earlier)  -- round 1/2's reference, for comparison on the same groups
  role 3: role 0 of the NEXT cycle (20 ms later, c = 0..13)   -- the memo's anchor
          role 0 of the same cycle (60 ms earlier)            -- the alternative a receiver also has
Cases: groups whose role 1 AND role 3 both have >= 5 scored cycles against the next/same-cycle role 0 and
n_gate >= 4; sampled with a fixed seed, at most --per-source per source.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 explore_role3_ref.py [--per-source 4]
"""
import argparse
import time

import numpy as np

import r23lib as L


def ranks(s, t):
    """strict rank of the true value t (1 = strictly best)."""
    return int((s > s[t]).sum() + (s == s[t]).sum())       # ties count against the truth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-source', type=int, default=4)
    ap.add_argument('--max-seconds', type=float, default=420)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(31)
    res = dict(label='EXPLORATORY: spent syn-dev sources only; oracle-prefix L2 test; not a registered '
                     'measurement', inputs={}, items=[])
    with L.TcxProbe() as tp:
        # ---- collect candidate groups and reference frames
        cases, shuffle_bank = [], []
        for name in L.SPENT:
            fr, inp = L.load_flat(name)
            res['inputs'].update(inp)
            G = fr.reshape(-1, 60, 33)
            tcx = L.core_class(fr[:, 0]) == 1
            hdr = np.zeros(len(fr), dtype=[('kind', 'i2'), ('lcb', 'i2'), ('hm', 'i2')])
            idx = np.where(tcx)[0]
            R = tp.light(fr[idx], compact=1)
            hdr['kind'][idx] = R['kind']
            hdr['lcb'][idx] = R['vals'][:, L.VI['last_core_bs']]
            hdr['hm'][idx] = R['vals'][:, L.VI['ctx_hm_flag']]
            ntok = tcx & (hdr['kind'] == 1) & (hdr['lcb'] == 1)
            pool = []
            for g in range(len(G)):
                f1 = [60*g + 4*c + 1 for c in range(15)]
                f3 = [60*g + 4*c + 3 for c in range(15)]
                sc1 = [c for c in range(15) if ntok[f1[c]] and ntok[f1[c] - 1]]
                sc3n = [c for c in range(14) if ntok[f3[c]] and ntok[f3[c] + 1]]
                sc3s = [c for c in range(15) if ntok[f3[c]] and ntok[f3[c] - 3]]
                ng1 = sum(1 for f in f1 if tcx[f] and hdr['kind'][f] == 1 and hdr['hm'][f] == 0)
                ng3 = sum(1 for f in f3 if tcx[f] and hdr['kind'][f] == 1 and hdr['hm'][f] == 0)
                if len(sc1) >= 5 and len(sc3n) >= 5 and len(sc3s) >= 5 and ng1 >= 4 and ng3 >= 4:
                    pool.append((g, sc1, sc3n, sc3s))
            for g, sc1, sc3n, sc3s in [pool[i] for i in rng.permutation(len(pool))[:a.per_source]]:
                cases.append(dict(src=name, g=g, grp=G[g].copy(), sc1=sc1, sc3n=sc3n, sc3s=sc3s))
            # bank of TCX20 role-0 frames for the shuffled-reference control
            r0 = [f for f in range(0, len(fr), 4) if ntok[f]]
            shuffle_bank.append((name, fr[rng.choice(r0, size=min(200, len(r0)), replace=False)]))
        res['n_cases'] = len(cases)
        print('cases', len(cases), '%.0fs' % (time.time() - t0), flush=True)
        # ---- L2 items
        for ci, c in enumerate(cases):
            if time.time() - t0 > a.max_seconds:
                res['stopped_early'] = 'time budget reached after %d cases' % ci
                break
            grp = c['grp']
            others = [b for (n, b) in shuffle_bank if n != c['src']]
            ob = others[rng.integers(len(others))]
            for role, conds in ((1, [('r0_same_cycle', c['sc1'], -1)]),
                                (3, [('r0_next_cycle', c['sc3n'], +1), ('r0_same_cycle', c['sc3s'], -3)])):
                for j in range(4, 9):
                    for cond, sc, off in conds:
                        tf = np.array([4*cc + role for cc in sc])
                        frames = grp[tf].copy()
                        top = 10 if role == 3 else 11                     # role 3: j10 is clear
                        for jj in range(j + 1, top):
                            frames[:, 1 + 3*jj] ^= np.uint8(rng.integers(1, 256))   # one wrong mask value per byte
                        X = np.repeat(frames[None], 256, 0)
                        # candidate = mask value v applied as XOR to the TRUE plaintext: v = 0 is the truth
                        X[:, :, 1 + 3*j] ^= np.arange(256, dtype=np.uint8)[:, None]
                        rc = tp.light(X.reshape(-1, 33), compact=L.NC).reshape(256, len(tf))
                        ref = tp.light(grp[tf + off], compact=L.NC)
                        refx = np.abs(ref['x'].astype(np.float64))
                        s = L.det_score(rc, refx, j, role3=(role == 3))
                        sh = ob[rng.choice(len(ob), size=len(tf), replace=False)]
                        shr = tp.light(sh, compact=L.NC)
                        ss = L.det_score(rc, np.abs(shr['x'].astype(np.float64)), j, role3=(role == 3))
                        res['items'].append(dict(src=c['src'], g=c['g'], role=role, j=j, ref=cond, S=len(tf),
                                                 rank=ranks(s, 0), rank_shuffled=ranks(ss, 0),
                                                 truth_is_ber=bool(s[0] == -2.0)))
            print('case %d/%d %s g%d  %.0fs' % (ci + 1, len(cases), c['src'], c['g'], time.time() - t0), flush=True)
    # ---- summary
    summ = {}
    for role, cond in ((1, 'r0_same_cycle'), (3, 'r0_next_cycle'), (3, 'r0_same_cycle')):
        for j in range(4, 9):
            it = [x for x in res['items'] if x['role'] == role and x['ref'] == cond and x['j'] == j]
            if not it:
                continue
            r = np.array([x['rank'] for x in it])
            rs = np.array([x['rank_shuffled'] for x in it])
            summ['role%d/%s/j%d' % (role, cond, j)] = dict(n=len(it), top1=float((r == 1).mean()),
                                                         top5=float((r <= 5).mean()),
                                                         shuffled_top1=float((rs == 1).mean()),
                                                         shuffled_top5=float((rs <= 5).mean()),
                                                         # added after the design review: top-k curve to k = 16
                                                         topk={k: float((r <= k).mean()) for k in range(1, 17)})
    res['summary'] = summ
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_role3_reference.json')
    print('wrote', p, '%.0fs' % res['seconds'])
    for k, v in summ.items():
        print(k, v)


if __name__ == '__main__':
    main()
