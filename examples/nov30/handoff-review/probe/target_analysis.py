"""Worked example of the pulse API on group 43752489: the handoff's Stage-3 / Stage-5
spectral statistics, recomputed with this probe, plus an exactness check of the
handoff's 4-suffix "invariant bin" heuristic against the probe's exact band horizons.

    python3 work/handoff-check/probe/target_analysis.py

1. pure-MDCT smooth3 cosine between adjacent roles in the same cycle (non-transient
   LR-MDCT frames of cycles 6-14) and R3[cyc 14] -> 43752490 R0[cyc 0]; z-score against
   random wrong suffixes that keep the role's true j0..j4 (p0..p12) and draw j5..j10
   (role 3: j5..j9) uniformly, one draw per candidate mask (shared by the role's frames);
   22-band log2 envelope MAD for the same pairs.
2. invariant bins: per role 1-3 frame, unknown = j7..j10 (role 3: j7..j9) with the claimed
   j0..j6; inv from the four probe suffixes vs bins whose band horizon <= bit 176 (first
   bit of payload byte 21 = j7), i.e. whose raw TCQ pulses provably do not depend on
   j7..j10.
NOTE: this uses the CLAIMED key for roles 1-3 (not independently verified here); the
baseline is a control for the statistic, not a proof of the key.
Writes results/target_analysis.json.
"""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402
from pulse import (PulseProbe, pulse_matrix, band_energies, band_horizon, mdct_cos, zscore,  # noqa: E402
                   invariant_bins, plaintext, KEYED)


def main(n_random=300, seed=5):
    rng = np.random.default_rng(seed)
    G, KS = load_groups()
    fr = group_frames_from_du(G[TARGET])
    M = claim_mask()
    plain = unmask_group(fr, M, np.ones((4, 11), bool))
    m1, k1 = known_mask_from_text(KS[TARGET + 1][0])
    nxt = unmask_group(group_frames_from_du(G[TARGET + 1]), m1, k1)
    res = {}
    with PulseProbe() as pp:
        rec = pp.light(plain, chain=True)          # == STREAM pulses (history_test.py)
        P, ok = pulse_matrix(rec)
        E = band_energies(rec)
        stat = ok & (rec['is_transient'] == 0)
        pairs = {}
        for r in (1, 2, 3):
            cyc = [c for c in range(6, 15) if stat[4*c + r - 1] and stat[4*c + r]]
            a = np.array([4*c + r - 1 for c in cyc])
            b = np.array([4*c + r for c in cyc])
            true_cos = float(mdct_cos(P[a], P[b]).mean())
            mad = float(np.nanmean(np.abs(E[a, :22] - E[b, :22])))
            # random wrong suffixes j5..j10 (role 3: j5..j9), true j0..j4
            js = list(range(5, 11 if r != 3 else 10))
            cand = np.repeat(fr[None, b], n_random, 0)                     # (K, nb, 33) masked
            vals = rng.integers(0, 256, (n_random, len(js))).astype(np.uint8)
            stack = []
            for k in range(n_random):
                mk = M[r].copy()
                mk[js] = vals[k]
                stack.append(plaintext(cand[k], mk))
            stack = np.array(stack)
            ctx = np.zeros((n_random, len(b), 5), np.int16)                # see README: SPT unused here
            rr = pp.light(stack.reshape(-1, 33), ctx=ctx.reshape(-1, 5)).reshape(n_random, len(b))
            Q, qok = pulse_matrix(rr)
            base = mdct_cos(P[a][None], Q).mean(1)
            pairs['R%d->R%d' % (r - 1, r)] = dict(cycles=cyc, frames=b.tolist(), cos_mean=round(true_cos, 4),
                                                  baseline_mean=round(float(base.mean()), 4),
                                                  baseline_std=round(float(base.std(ddof=1)), 4),
                                                  z=round(float(zscore(true_cos, base)), 2),
                                                  rank_of_true_among_random=int((base >= true_cos).sum()) + 1,
                                                  random_decodes_valid=int(qok.sum()), env_mad=round(mad, 4))
        rn = pp.light(nxt[0:1])
        Pn, okn = pulse_matrix(rn)
        En = band_energies(rn)
        pairs['R3[cyc14]->%d R0[cyc0]' % (TARGET + 1)] = dict(
            cos=round(float(mdct_cos(P[59], Pn[0])), 4) if ok[59] and okn[0] else None,
            env_mad=round(float(np.nanmean(np.abs(E[59, :22] - En[0, :22]))), 4))
        res['adjacent_role_similarity'] = pairs
        print(json.dumps(pairs, indent=1))

        # ---- invariant bins vs exact horizons ----
        inv_rows = []
        H = band_horizon(rec)
        for r in (1, 2, 3):
            frames_r = np.array([4*c + r for c in range(6, 15) if ok[4*c + r]])
            unknown = [7, 8, 9, 10] if r != 3 else [7, 8, 9]
            inv = invariant_bins(pp, fr[frames_r], M[r], unknown)
            first_bit = 8 + 24*unknown[0]
            for i, f in enumerate(frames_r):
                det = np.zeros(640, bool)
                for k in range(int(rec['bands'][f])):
                    if 0 <= H[f, k] <= first_bit:
                        det[rec['band_start'][f, k]:rec['band_end'][f, k] + 1] = True
                nzP = P[f] != 0
                inv_rows.append(dict(frame=int(f), role=r, transient=int(rec['is_transient'][f]),
                                     inv_bins=int(inv.inv[i].sum()), inv_nonzero=int((inv.inv[i] & (inv.Q0[i] != 0)).sum()),
                                     exact_det_bins=int(det.sum()), exact_det_nonzero=int((det & nzP).sum()),
                                     inv_not_det=int((inv.inv[i] & ~det).sum()),
                                     inv_not_det_nonzero=int((inv.inv[i] & ~det & (inv.Q0[i] != 0)).sum()),
                                     det_not_inv=int((det & ~inv.inv[i]).sum()),
                                     det_raw_equal_true=bool(np.array_equal(inv.rec['pulses_raw'][0, i][det],
                                                                            rec['pulses_raw'][f][det])),
                                     Q0_equals_true_on_inv=bool(np.array_equal(inv.Q0[i][inv.inv[i]], P[f][inv.inv[i]])),
                                     inv_wrong=int((inv.inv[i] & (inv.Q0[i] != P[f])).sum()),
                                     inv_wrong_true_nonzero=int((inv.inv[i] & (inv.Q0[i] != P[f]) & nzP).sum()),
                                     det_final_wrong=int((det & (inv.Q0[i] != P[f])).sum())))
        res['invariant_bins'] = inv_rows
        s = {k: int(sum(r[k] for r in inv_rows)) for k in ('inv_bins', 'inv_nonzero', 'exact_det_bins', 'exact_det_nonzero',
                                                           'inv_not_det', 'inv_not_det_nonzero', 'det_not_inv',
                                                           'inv_wrong', 'inv_wrong_true_nonzero', 'det_final_wrong')}
        s['frames'] = len(inv_rows)
        s['det_raw_equal_true_all'] = all(r['det_raw_equal_true'] for r in inv_rows)
        s['Q0_equals_true_on_inv_all'] = all(r['Q0_equals_true_on_inv'] for r in inv_rows)
        s['inv_nonzero_per_frame_range'] = [min(r['inv_nonzero'] for r in inv_rows), max(r['inv_nonzero'] for r in inv_rows)]
        res['invariant_bins_summary'] = s
        print(json.dumps(s, indent=1))
    (HERE/'results'/'target_analysis.json').write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
