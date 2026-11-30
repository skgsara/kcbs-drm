"""E6: combine the available gate approximations per byte, add a positive control on exact
bytes, and test whether the gate-6 statistic has competing optima (double-dipping check).

(A) 27 hidden bytes of 43752489, others at the claimed key: F = flag-free values
    (../byte_sweep.json, full decoder), T = values for which every HQ frame of the role passes
    TAIL_OK(d=0) (tail_check.py), S = gate-6 statistic (gate6_control.py).  Reports |F & T|,
    survivors within 0.01 of S_claim, and the claimed value's rank inside F & T.
(B) Positive control with exact truth: the 16 text-revealed bytes (role 0 j0..j10, role 1
    j0..j4; CRC-supported) swept over 256 values, others at the claimed key.  Role 0 pairs:
    R0->R1 and R3[c-1]->R0[c]; role 1 pairs: R0->R1 and R1->R2.
(C) Coordinate ascent on role 3 bytes j4..j9 (p12..p27) from random starts, maximising
    S(R2->R3) (i) over all values, (ii) over TAIL_OK values only; other 37 bytes at the claimed
    key.  If ascent from random starts reaches other keys with S >= S_claim, the statistic alone
    does not single out the claimed key.  Role-3 frames are decoded with the LIGHT context of
    the claimed stream (exact: role-3 bytes cannot change the role-2 frame that precedes them;
    checked against chain mode below).

    python3 work/handoff-check/audit/combined.py   -> combined.json
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, '/home/user/kcbs-drm/scripts')
sys.path.insert(0, '/home/user/kcbs-drm/work/handoff-check/probe')
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, unmask_group  # noqa: E402
from pulse import PulseProbe, pulse_matrix, mdct_cos, ctx_from_stream, KIND_PULSES  # noqa: E402
from tailcrit import tail_ok  # noqa: E402  (identical copy of tail_check.tail_ok)

OUT = HERE / 'combined.json'
RNG = np.random.default_rng(20261130)
G, KS = load_groups()
fr = group_frames_from_du(G[TARGET])
M0 = claim_mask()
ALL = np.ones((4, 11), bool)
FLAGFREE = {(e['role'], e['j']): set(e['zero_flag_values']) for e in json.load(open(HERE.parent / 'byte_sweep.json'))}

with PulseProbe() as pp:
    pl0 = unmask_group(fr, M0, ALL)
    rec0 = pp.light(pl0, chain=True)
    P0, ok0 = pulse_matrix(rec0)
    hq = rec0['kind'] == KIND_PULSES
    stat = (fr[:, 0] == 0xF8) & ok0 & (rec0['is_transient'] == 0)
    pairs = {(a, a + 1): [c for c in range(15) if stat[4 * c + a] and stat[4 * c + a + 1]] for a in range(3)}
    wrap = [c for c in range(1, 15) if stat[4 * (c - 1) + 3] and stat[4 * c]]      # R3[c-1] -> R0[c]

    def S_pair(P, a, b):
        if (a, b) == (3, 0):
            return float(np.mean([mdct_cos(P[4 * (c - 1) + 3], P[4 * c]) for c in wrap]))
        return float(np.mean([mdct_cos(P[4 * c + a], P[4 * c + b]) for c in pairs[(a, b)]]))

    def involved(r):
        if r == 0:
            return [(0, 1), (3, 0)]
        return [(r - 1, r)] + ([(r, r + 1)] if r < 3 else [])

    def sweep(r, j, M_base):
        S = np.zeros(256)
        T = np.zeros(256, bool)
        frames_r = [f for f in range(r, 60, 4) if hq[f]]
        for v in range(256):
            M = M_base.copy()
            M[r, j] = v
            pl = unmask_group(fr, M, ALL)
            rr = pp.light(pl, chain=True)
            P, _ = pulse_matrix(rr)
            S[v] = np.mean([S_pair(P, a, b) for a, b in involved(r)])
            T[v] = tail_ok(pl[frames_r], rr[frames_r], 0).all()
        return S, T

    res = {'pairs': {'%d->%d' % k: v for k, v in pairs.items()}, 'wrap_R3_to_R0': wrap}
    # (A)
    A = []
    for (r, j) in [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]:
        S, T = sweep(r, j, M0)
        cv = int(M0[r, j])
        F = np.zeros(256, bool)
        F[list(FLAGFREE[(r, j)])] = True
        FT = F & T
        alt = FT.copy()
        alt[cv] = False
        row = {'role': r, 'j': j, 'claimed': '%02x' % cv, 'n_flagfree': int(F.sum()), 'n_tail_ok': int(T.sum()),
               'n_flagfree_and_tail_ok': int(FT.sum()), 'claimed_in_FT': bool(FT[cv]),
               'rank_in_FT': int((S[alt] > S[cv]).sum() + 1),
               'n_FT_alternatives_within_0.01': int((S[alt] >= S[cv] - 0.01).sum()),
               'n_FT_alternatives_within_0.03': int((S[alt] >= S[cv] - 0.03).sum()),
               'FT_alternatives_scoring_higher': ['%02x' % v for v in np.where(alt & (S > S[cv]))[0]],
               'margin_in_FT': float(S[cv] - S[alt].max()) if alt.any() else None}
        A.append(row)
        print('A', r, j, row['claimed'], row['n_flagfree'], row['n_tail_ok'], row['n_flagfree_and_tail_ok'],
              'rank', row['rank_in_FT'], 'within.01', row['n_FT_alternatives_within_0.01'], flush=True)
    res['A_hidden'] = A
    # (B) positive control on exact text-revealed bytes
    B = []
    for (r, j) in [(0, j) for j in range(11)] + [(1, j) for j in range(5)]:
        S, T = sweep(r, j, M0)
        cv = int(M0[r, j])
        alt = np.delete(np.arange(256), cv)
        row = {'role': r, 'j': j, 'truth': '%02x' % cv, 'rank': int((S[alt] > S[cv]).sum() + 1),
               'ties': int((S[alt] == S[cv]).sum()), 'margin': float(S[cv] - S[alt].max()),
               'n_within_0.01': int((S[alt] >= S[cv] - 0.01).sum()), 'truth_tail_ok': bool(T[cv]),
               'n_tail_ok': int(T.sum()), 'rank_within_tail_ok': int((S[alt][T[alt]] > S[cv]).sum() + 1)}
        B.append(row)
        print('B', r, j, row['truth'], 'rank', row['rank'], 'ties', row['ties'], 'margin %.4f' % row['margin'], flush=True)
    res['B_exact_positive_control'] = B

    # (C) coordinate ascent, role 3 j4..j9
    ctx0 = ctx_from_stream(rec0)
    f3 = [f for f in range(3, 60, 4) if hq[f]]
    cyc23 = pairs[(2, 3)]

    def S23_role3(M, return_tail=False):
        pl = unmask_group(fr, M, ALL)
        rr = pp.light(pl[f3], ctx=ctx0[f3])
        P3, _ = pulse_matrix(rr)
        idx = {f: i for i, f in enumerate(f3)}
        s = float(np.mean([mdct_cos(P0[4 * c + 2], P3[idx[4 * c + 3]]) for c in cyc23]))
        if return_tail:
            return s, bool(tail_ok(pl[f3], rr, 0).all())
        return s
    chk = pp.light(pl0[f3], ctx=ctx0[f3])
    res['C_ctx_light_equals_chain'] = bool((pulse_matrix(chk)[0] == P0[f3]).all())
    s_claim = S23_role3(M0)
    res['C_S_claim'] = s_claim
    runs = []
    for mode in ('all', 'tail_ok'):
        for start in range(8):
            M = M0.copy()
            M[3, 4:10] = RNG.integers(0, 256, 6, dtype=np.uint8)
            best = S23_role3(M)
            for it in range(4):
                changed = False
                for j in range(4, 10):
                    vals = np.zeros(256)
                    oks = np.ones(256, bool)
                    for v in range(256):
                        Mv = M.copy()
                        Mv[3, j] = v
                        if mode == 'tail_ok':
                            vals[v], oks[v] = S23_role3(Mv, True)
                        else:
                            vals[v] = S23_role3(Mv)
                    vals[~oks] = -1
                    v = int(np.argmax(vals))
                    if vals[v] > best + 1e-12 and v != M[3, j]:
                        M[3, j] = v
                        best = float(vals[v])
                        changed = True
                if not changed:
                    break
            runs.append({'mode': mode, 'start': start, 'final_S': best, 'final_bytes_j4_j9': bytes(M[3, 4:10]).hex(),
                         'equals_claim': bool((M[3, 4:10] == M0[3, 4:10]).all()),
                         'bytes_equal_to_claim': int((M[3, 4:10] == M0[3, 4:10]).sum()), 'sweeps': it + 1})
            print('C', runs[-1], flush=True)
    res['C_runs'] = runs
    res['C_claim_bytes_j4_j9'] = bytes(M0[3, 4:10]).hex()
json.dump(res, open(OUT, 'w'), indent=1)
