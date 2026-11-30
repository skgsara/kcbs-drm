"""TCX20 kill test, step 3c: labelled syn-dev test in A2's L2 condition.

    python3 work/a3h/tcx20/scripts/l2_test.py [--per-role 40] [--min-cycles 5] [--nc 320]

Items: (60-frame syn-dev music group, role r in 1..3, byte j in 4..8).  A scored cycle c of
role r has frame 4c+r and its same-cycle predecessor 4c+r-1 both TCX20 and not ACELP->TCX
transition frames (their lines live on the same 25 Hz grid).  Cases with >= --min-cycles scored
cycles are eligible; --per-role cases per role are drawn at random (fixed seed).

Condition (A2's L2): bytes j' < j of the target role are TRUE (oracle), byte j is the candidate
(all 256 values), bytes j' > j carry one random wrong value each (role 3: j10 is clear, kept).
Evidence: the integer lines whose magnitude is fixed by bytes <= j (tcxprobe.determined at
level j+1 on the candidate's own decode); they do not depend on the wrong later bytes.
Reference: the TRUE role r-1 frame of the same cycle (oracle for r = 2, 3; role 0 is known in
KCBS, so r = 1 uses legitimately known data).

Scores (higher = better), averaged over the scored frames of the role:
  det  cos(smooth3(|x_c| * D_c), smooth3(|x_ref| * D_c)), D_c = determined lines of the candidate
  msb  as det, with MSB-determined lines too (magnitude xa2/2 where the escape LSBs are unknown)
  win  as det, restricted to the window W_c = D_c minus the lines already fixed by bytes < j
A candidate whose decode exits on a BER forced by the known bytes + candidate is rejected (rank last).
Controls: shuffled reference (role r-1 frames from groups of OTHER sources), decoy (rank of one
random wrong value under the true reference).
Baseline: A2's best per-byte L2 top-1 for TCX20 j4..j8 (examples/nov30/identifiability/results.md).
Writes results/l2_test.json and results/l2_items.npz.
"""
import argparse, time
import numpy as np
from common import *  # noqa

A2_L2_BEST = {4: ('params', 0.50), 5: ('acoustic', 0.04), 6: ('acoustic', 0.02), 7: ('combined', 0.10),
              8: ('combined', 0.31)}
SCORES = ['det', 'msb', 'win']


def groups_of(fr):
    n = len(fr)//60
    return [fr[60*g:60*g + 60] for g in range(n)]


def score_candidates(rc, ref_abs, j, role3):
    """rc: compact records (256, S); ref_abs: (S, nc) float |x| of the reference frames.
    Returns dict score -> (256,) and validity (256,)."""
    lvl = j + 1
    x = np.abs(rc['x'].astype(np.float64))
    D = determined(rc, lvl, role3=role3)
    Dm = determined(rc, lvl, role3=role3, approx=True)
    D0 = determined(rc, j, role3=role3)
    known_mask = (1 << lvl) - 1
    if role3:
        known_mask |= 1 << 10
    forced = (rc['kind'] != 1) & ((rc['ber_prm'] != 0) & (rc['ac_ber_code'] == 0) |
                                  ((rc['ac_ber_code'] > 0) & ((rc['ac_ber_dep'].astype(int) & ~known_mask & 0x7FF) == 0)))
    valid = ~forced.any(1)
    out = {}
    a = smooth3(x*D)
    b = smooth3(ref_abs[None]*D)
    out['det'] = cosine(a, b).mean(1)
    xm = np.where(D, x, np.where(Dm, rc['xa2']/2.0, 0.0))
    out['msb'] = cosine(smooth3(xm), smooth3(ref_abs[None]*Dm)).mean(1)
    W = D & ~D0
    out['win'] = cosine(a*W, b*W).mean(1)
    for k in out:
        out[k] = np.where(valid, out[k], -2.0)
    return out, valid


def rank_stats(s, t=0):
    """tie-aware: rank = 1 + #higher; top1 credit = 1/(1+#ties) if no higher."""
    higher = int((s > s[t]).sum())
    ties = int((s == s[t]).sum()) - 1
    return higher + 1, (1.0/(1 + ties) if higher == 0 else 0.0), ties


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-role', type=int, default=40)
    ap.add_argument('--min-cycles', type=int, default=5)
    ap.add_argument('--nc', type=int, default=320)
    ap.add_argument('--seed', type=int, default=43)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(a.seed)
    # ---------------- eligible cases ----------------
    cases, inputs = [], {}
    with TcxPool(2) as tp:
        for pool, name in sources('music'):
            fr, path = load_source(pool, name)
            inputs[str(path.relative_to(ROOT))] = sha256(path)
            G = groups_of(fr)
            if not G:
                continue
            R = tp.light(np.stack(G), compact=a.nc)          # (ng, 60)
            for g, grp in enumerate(G):
                tcx = is_tcx20(grp) & (R['kind'][g] == 1) & (R['vals'][g][:, 1] == 1)   # non-transition TCX20
                for r in (1, 2, 3):
                    cyc = [c for c in range(15) if tcx[4*c + r] and tcx[4*c + r - 1]]
                    if len(cyc) >= a.min_cycles:
                        cases.append(dict(src=name, pool=pool, g=g, r=r, cyc=cyc,
                                          frames=grp, refabs=np.abs(R['x'][g][[4*c + r - 1 for c in cyc]]
                                                                     .astype(np.float64))))
        elig = {r: sum(1 for c in cases if c['r'] == r) for r in (1, 2, 3)}
        print('eligible cases', elig, 'sources', sorted(set(c['src'] for c in cases)), flush=True)
        sel = []
        for r in (1, 2, 3):
            idx = [i for i, c in enumerate(cases) if c['r'] == r]
            sel += list(rng.choice(idx, size=min(a.per_role, len(idx)), replace=False))
        sel = [cases[i] for i in sorted(sel)]
        # reference pool for the shuffled control: (src, refabs rows)
        items = []
        for ci, c in enumerate(sel):
            S = len(c['cyc'])
            F = c['frames'][[4*cc + c['r'] for cc in c['cyc']]]            # (S, 33) true plaintext
            role3 = c['r'] == 3
            # shuffled reference: same number of frames from cases of other sources
            others = [o for o in cases if o['src'] != c['src']]
            o = others[rng.integers(len(others))]
            pick = rng.integers(0, len(o['refabs']), S)
            shuf = o['refabs'][pick]
            for j in range(4, 9):
                X = np.repeat(F[None], 256, 0).copy()
                X[:, :, 1 + 3*j] ^= np.arange(256, dtype=np.uint8)[:, None]     # candidate delta; truth = 0
                for jj in range(j + 1, 11):
                    if role3 and jj == 10:
                        continue
                    X[:, :, 1 + 3*jj] ^= np.uint8(rng.integers(1, 256))          # one random wrong value
                rc = tp.light(X.reshape(-1, 33), compact=a.nc).reshape(256, S)
                sc, valid = score_candidates(rc, c['refabs'], j, role3)
                scs, _ = score_candidates(rc, shuf, j, role3)
                decoy = int(rng.integers(1, 256))
                it = dict(case=ci, src=c['src'], g=c['g'], r=c['r'], j=j, S=S, valid=int(valid.sum()),
                          true_valid=bool(valid[0]),
                          n_new_true=int(((determined(rc[0], j + 1, role3=role3) & ~determined(rc[0], j, role3=role3))
                                          & (rc['x'][0] != 0)).sum()))
                for k in SCORES:
                    rk, t1, ties = rank_stats(sc[k])
                    it[k] = dict(rank=rk, top1=t1, ties=ties)
                    rk, t1, ties = rank_stats(scs[k])
                    it[k + '_shuf'] = dict(rank=rk, top1=t1, ties=ties)
                    # decoy: rank of a wrong value among all 256 under the true reference
                    rk, t1, ties = rank_stats(sc[k], decoy)
                    it[k + '_decoy'] = dict(rank=rk, top1=t1, ties=ties)
                items.append(it)
            if ci % 10 == 0:
                print(ci, len(sel), round(time.time() - t0, 1), flush=True)
    # ---------------- summary ----------------
    summ = {}
    for j in range(4, 9):
        sj = {}
        for r in ('all', 1, 2, 3):
            its = [i for i in items if i['j'] == j and (r == 'all' or i['r'] == r)]
            if not its:
                continue
            d = dict(items=len(its), sources=len(set(i['src'] for i in its)),
                     true_rejected=int(sum(not i['true_valid'] for i in its)),
                     valid_candidates_median=float(np.median([i['valid'] for i in its])),
                     new_nonzero_lines_true_median=float(np.median([i['n_new_true'] for i in its])))
            for k in SCORES:
                for var in ('', '_shuf', '_decoy'):
                    rk = np.array([i[k + var]['rank'] for i in its])
                    t1 = np.array([i[k + var]['top1'] for i in its])
                    d[k + var] = dict(top1=round(float(t1.mean()), 3), top5=round(float((rk <= 5).mean()), 3),
                                      top32=round(float((rk <= 32).mean()), 3), median_rank=float(np.median(rk)),
                                      mean_log2_rank=round(float(np.log2(rk).mean()), 3))
                # source-cluster bootstrap CI of top1
                srcs = sorted(set(i['src'] for i in its))
                bs = []
                for _ in range(2000):
                    pick = rng.choice(srcs, len(srcs))
                    vals = [i[k]['top1'] for s in pick for i in its if i['src'] == s]
                    bs.append(np.mean(vals))
                d[k]['top1_ci95_source_bootstrap'] = [round(float(np.percentile(bs, 2.5)), 3),
                                                      round(float(np.percentile(bs, 97.5)), 3)]
            sj[str(r)] = d
        sj['a2_best_l2_top1'] = dict(score=A2_L2_BEST[j][0], top1=A2_L2_BEST[j][1], items=52, sources=5)
        summ['j%d' % j] = sj
    out = dict(args=vars(a), eligible_cases=elig, selected_cases=len(sel),
               selected_by_source={s: sum(1 for c in sel if c['src'] == s) for s in sorted(set(c['src'] for c in sel))},
               oracle_conditions=['true earlier bytes j\' < j of the target role (A2 L2)',
                                  'true role r-1 reference frame of the same cycle (oracle for roles 2 and 3; '
                                  'role 0 is text-known in KCBS)',
                                  'case selection uses true TCX20 / non-transition status of the target role frames'],
               inputs_sha256=inputs, probe_sha256=sha256(OUT/'probe/tcx_probe'), summary=summ,
               seconds=round(time.time() - t0, 1))
    jdump(out, RESULTS/'l2_test.json')
    np.savez_compressed(RESULTS/'l2_items.npz', items=np.array([str(i) for i in items]))
    for j in range(4, 9):
        d = summ['j%d' % j]['all']
        print('j%d items %d | det top1 %.3f (shuf %.3f, decoy %.3f) msb %.3f win %.3f | A2 %.2f' % (
            j, d['items'], d['det']['top1'], d['det_shuf']['top1'], d['det_decoy']['top1'], d['msb']['top1'],
            d['win']['top1'], A2_L2_BEST[j][1]))
    print('done', out['seconds'])


if __name__ == '__main__':
    main()
