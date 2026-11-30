"""Verifier extra (exploratory, not a rerun): blind sequential j5 -> j8 on syn-dev role 1.

    python3 work/a3h/tcx20/verify/seq_role1.py [--cases 100] [--beam 5]

The study's L2 numbers give the target role's earlier bytes TRUE (oracle).  For role 1 the KCBS
text channel gives j0..j4 and the reference (role 0), so a sequential run needs no oracle:
  known    : role 1 j0..j4 (true; text-known in KCBS), role 0 frames (true; text-known)
  estimated: j5..j8, one byte at a time, using the study's own score (l2_test.score_candidates,
             'det': continuity on the candidate's prefix-determined lines), earlier bytes = the
             decoder's OWN estimates (greedy, and a beam of width --beam ranked by the last score)
  unknown  : j9, j10 carry one random wrong value each (as in the study's L2)
Truth is used only to label.  Cases: same eligibility as l2_test.py (>= 5 cycles with role-1 and
role-0 frames both non-transition TCX20), role 1 only, drawn with a fresh seed.
Writes verify/seq_role1.json.
"""
import argparse, json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'scripts'))
sys.dont_write_bytecode = True
import numpy as np
from common import *  # noqa
HERE = Path(__file__).resolve().parent   # verify/ (re-set: common's star import overwrites HERE)
from l2_test import score_candidates, groups_of


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', type=int, default=100)
    ap.add_argument('--beam', type=int, default=5)
    ap.add_argument('--seed', type=int, default=2026)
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
                tcx = is_tcx20(grp) & (R['kind'][g] == 1) & (R['vals'][g][:, 1] == 1)
                cyc = [c for c in range(15) if tcx[4*c + 1] and tcx[4*c]]
                if len(cyc) >= 5:
                    cases.append(dict(src=name, g=g, cyc=cyc, frames=grp,
                                      refabs=np.abs(R['x'][g][[4*c for c in cyc]].astype(np.float64))))
        sel = [cases[i] for i in sorted(rng.choice(len(cases), min(a.cases, len(cases)), replace=False))]
        res = []
        for ci, c in enumerate(sel):
            F = c['frames'][[4*cc + 1 for cc in c['cyc']]]              # true plaintext role-1 frames
            S = len(F)
            base = F.copy()
            for jj in range(5, 11):                                    # unknown bytes start wrong
                base[:, 1 + 3*jj] ^= np.uint8(rng.integers(1, 256))
            # ---- greedy ----  (candidate = XOR delta on the plaintext byte of every frame; truth = 0)
            cur = base.copy()
            greedy = []
            for j in range(5, 9):
                X = np.repeat(cur[None], 256, 0).copy()
                X[:, :, 1 + 3*j] = F[None, :, 1 + 3*j] ^ np.arange(256, dtype=np.uint8)[:, None]
                rc = tp.light(X.reshape(-1, 33), compact=320).reshape(256, S)
                sc, _ = score_candidates(rc, c['refabs'], j, False)
                v = int(np.argmax(sc['det']))
                cur[:, 1 + 3*j] = F[:, 1 + 3*j] ^ np.uint8(v)
                greedy.append(v == 0)
            # ---- beam ----
            beams = [(0.0, base.copy())]
            for j in range(5, 9):
                cand = []
                for _, bf in beams:
                    X = np.repeat(bf[None], 256, 0).copy()
                    X[:, :, 1 + 3*j] = F[None, :, 1 + 3*j] ^ np.arange(256, dtype=np.uint8)[:, None]
                    rc = tp.light(X.reshape(-1, 33), compact=320).reshape(256, S)
                    sc, _ = score_candidates(rc, c['refabs'], j, False)
                    for v in np.argsort(-sc['det'])[:a.beam]:
                        nb = bf.copy(); nb[:, 1 + 3*j] = F[:, 1 + 3*j] ^ np.uint8(v)
                        cand.append((float(sc['det'][v]), nb))
                cand.sort(key=lambda t: -t[0])
                beams = cand[:a.beam]
            chains = [tuple(int(b[0, 1 + 3*j] ^ F[0, 1 + 3*j]) for j in range(5, 9)) for _, b in beams]
            tch = (0, 0, 0, 0)                                          # truth = zero deltas
            it = dict(src=c['src'], g=c['g'], S=S, greedy_correct=greedy, greedy_all4=all(greedy),
                      greedy_first_error=(greedy.index(False) + 5) if not all(greedy) else None,
                      beam_top1_all4=chains[0] == tch, beam_contains_truth=tch in chains)
            res.append(it)
            if ci % 20 == 0:
                print(ci, it, round(time.time() - t0, 1), flush=True)
    g = np.array([r['greedy_correct'] for r in res])
    out = dict(args=vars(a), eligible_role1_cases=len(cases), cases=len(res),
               sources=sorted(set(r['src'] for r in res)),
               oracle='none for inputs (role 1 j0..j4 and role 0 are text-known in KCBS); truth only labels',
               greedy_per_byte_correct={'j%d' % j: round(float(g[:, k].mean()), 3) for k, j in enumerate(range(5, 9))},
               greedy_all_j5_j8=round(float(g.all(1).mean()), 3),
               greedy_all_j5_j8_count='%d/%d' % (int(g.all(1).sum()), len(res)),
               greedy_byte_correct_given_previous_correct={
                   'j%d' % j: round(float(g[g[:, :k].all(1), k].mean()), 3) for k, j in enumerate(range(5, 9))},
               beam_width=a.beam,
               beam_top1_all_j5_j8=round(float(np.mean([r['beam_top1_all4'] for r in res])), 3),
               beam_contains_truth=round(float(np.mean([r['beam_contains_truth'] for r in res])), 3),
               independence_estimate_from_study_role1_l2=round(0.78*0.87*0.82*0.68, 3),
               items=res, seconds=round(time.time() - t0, 1))
    (HERE/'seq_role1.json').write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k != 'items'})


if __name__ == '__main__':
    main()
