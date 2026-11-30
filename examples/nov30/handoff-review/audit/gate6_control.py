"""E2: wrong-key control for the handoff's final gate 6 (pure-MDCT neighbour continuity) on
group 43752489 under the claimed key.

(a) Replicate the reported continuity values: S(r-1 -> r) = mean over stationary cycles
    (both frames 0xF8, non-transient under the claimed key) of
    cos(smooth3|P_{r-1,c}|, smooth3|P_{r,c}|), P = post-restore TCQ pulses (inp_vector before
    mdct_spectrum_denorm).  Baseline as in the handoff: role r's bytes j5..j10 random
    (j0..j4 at claimed: 'same p0..p12'), 300 draws; z = (S_claim - mean) / sd.
    Envelope MAD over the same cycles: mean_b |E_{r-1,c}(b) - E_{r,c}(b)| (22 log2 bands).
    Cross-group: role 3 cycle 14 -> group 43752490 role 0 cycle 0 (text key).
(b) Per-byte wrong-key sweep: for each of the 27 hidden bytes, all 256 values with the other
    42 bytes at the claimed key; score = mean of the S of every pair that involves role r.
    Reports the claimed value's rank among 256 and among the flag-free values of
    ../byte_sweep.json, and its margin over the best alternative.

All decodes: work/handoff-check/probe hq_pulse_probe, LIGHT chain mode over the 60 frames
(= exact stream pulses, see probe README), 1 process.

    python3 work/handoff-check/audit/gate6_control.py   -> gate6_control.json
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
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402
from pulse import PulseProbe, pulse_matrix, band_energies, mdct_cos  # noqa: E402

OUT = HERE / 'gate6_control.json'
RNG = np.random.default_rng(43752489)
N_BASE = 300

G, KS = load_groups()
fr = group_frames_from_du(G[TARGET])
M0 = claim_mask()
ALL = np.ones((4, 11), bool)
flags = {(e['role'], e['j']): set(e['zero_flag_values']) for e in json.load(open(HERE.parent / 'byte_sweep.json'))}


def plain_of(M):
    return unmask_group(fr, M, ALL)


def decode(pp, M):
    rec = pp.light(plain_of(M), chain=True)
    P, ok = pulse_matrix(rec)
    return rec, P, ok


with PulseProbe() as pp:
    rec0, P0, ok0 = decode(pp, M0)
    E0 = band_energies(rec0)
    stat = (fr[:, 0] == 0xF8) & ok0 & (rec0['is_transient'] == 0)
    pairs = {}
    for r in (1, 2, 3):
        cyc = [c for c in range(15) if stat[4 * c + r - 1] and stat[4 * c + r]]
        pairs[(r - 1, r)] = cyc

    def S(P, a, b):
        cyc = pairs[(a, b)]
        return float(np.mean([mdct_cos(P[4 * c + a], P[4 * c + b]) for c in cyc]))

    def MAD(E, a, b):
        cyc = pairs[(a, b)]
        return float(np.mean([np.nanmean(np.abs(E[4 * c + a, :22] - E[4 * c + b, :22])) for c in cyc]))

    res = {'claimed_mask': [bytes(M0[r]).hex() for r in range(4)],
           'stationary_pairs': {'%d->%d' % k: v for k, v in pairs.items()},
           'transient_frames_under_claim': [int(f) for f in np.where(rec0['is_transient'] == 1)[0]],
           'tcq_block_end_under_claim': {int(f): int(rec0['bit_tcq_block_end'][f]) for f in range(60) if ok0[f]}}

    # (a) replication of the reported values and z against random j5..j10
    rep = {}
    for r in (1, 2, 3):
        s_claim = S(P0, r - 1, r)
        base = []
        for _ in range(N_BASE):
            M = M0.copy()
            hi = 10 if r < 3 else 9
            M[r, 5:hi + 1] = RNG.integers(0, 256, hi - 4, dtype=np.uint8)
            base.append(S(decode(pp, M)[1], r - 1, r))
        base = np.array(base)
        rep['R%d->R%d' % (r - 1, r)] = {'S_claim': s_claim, 'baseline_mean': float(base.mean()),
                                        'baseline_sd': float(base.std(ddof=1)),
                                        'z': float((s_claim - base.mean()) / base.std(ddof=1)),
                                        'baseline_max': float(base.max()), 'n_cycles': len(pairs[(r - 1, r)]),
                                        'mad_claim': MAD(E0, r - 1, r)}
    # cross-group R3[c14] -> next group R0[c0]
    nxt = TARGET + 1
    if nxt in G and nxt in KS and KS[nxt][1].all():
        fn = group_frames_from_du(G[nxt])
        m, k = known_mask_from_text(KS[nxt][0])
        pn = unmask_group(fn, m, k)
        recn = pp.light(np.concatenate([plain_of(M0), pn[:1]]), chain=True)
        Pn, okn = pulse_matrix(recn)
        En = band_energies(recn)
        x = {'next_r0_c0_mode': '%02x' % fn[0, 0], 'valid': bool(okn[60] and okn[59]),
             'is_transient_next': int(recn['is_transient'][60])}
        if x['valid']:
            x['S_claim'] = float(mdct_cos(Pn[59], Pn[60]))
            x['mad_claim'] = float(np.nanmean(np.abs(En[59, :22] - En[60, :22])))
            base = []
            for _ in range(N_BASE):
                M = M0.copy()
                M[3, 5:10] = RNG.integers(0, 256, 5, dtype=np.uint8)
                rr = pp.light(np.concatenate([plain_of(M), pn[:1]]), chain=True)
                Pb, _ = pulse_matrix(rr)
                base.append(float(mdct_cos(Pb[59], Pb[60])))
            base = np.array(base)
            x.update(baseline_mean=float(base.mean()), baseline_sd=float(base.std(ddof=1)),
                     z=float((x['S_claim'] - base.mean()) / base.std(ddof=1)))
        rep['R3[c14]->next R0[c0]'] = x
    res['replication'] = rep

    # (b) per-byte sweep
    hidden = [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]
    sweep = []
    for (r, j) in hidden:
        involved = [(a, b) for (a, b) in pairs if r in (a, b)]
        sc = np.zeros(256)
        mad = np.zeros(256)
        nvalid = np.zeros(256, int)
        for v in range(256):
            M = M0.copy()
            M[r, j] = v
            rec, P, ok = decode(pp, M)
            E = band_energies(rec)
            sc[v] = np.mean([S(P, a, b) for a, b in involved])
            mad[v] = np.mean([MAD(E, a, b) for a, b in involved])
            nvalid[v] = int(ok[r::4][fr[r::4, 0] == 0xF8].sum())
        cv = int(M0[r, j])
        alt = np.delete(np.arange(256), cv)
        ff = sorted(v for v in flags[(r, j)] if v != cv)
        row = {'role': r, 'j': j, 'claimed': '%02x' % cv, 'pairs': ['%d->%d' % p for p in involved],
               'S_claim': float(sc[cv]),
               'rank_all': int((sc[alt] > sc[cv]).sum() + 1), 'ties_all': int((sc[alt] == sc[cv]).sum()),
               'margin_all': float(sc[cv] - sc[alt].max()),
               'best_alt_all': '%02x' % int(alt[np.argmax(sc[alt])]),
               'z_vs_alternatives': float((sc[cv] - sc[alt].mean()) / sc[alt].std(ddof=1)) if sc[alt].std() > 0 else None,
               'n_flagfree_alt': len(ff),
               'rank_flagfree': int((sc[ff] > sc[cv]).sum() + 1) if ff else None,
               'ties_flagfree': int((sc[ff] == sc[cv]).sum()) if ff else None,
               'margin_flagfree': float(sc[cv] - sc[ff].max()) if ff else None,
               'n_flagfree_within_0.01': int((sc[ff] >= sc[cv] - 0.01).sum()) if ff else None,
               'mad_claim': float(mad[cv]), 'mad_rank_all(lower better)': int((mad[alt] < mad[cv]).sum() + 1),
               'mad_ties_all': int((mad[alt] == mad[cv]).sum()),
               'n_values_all_role_f8_frames_valid': int((nvalid == nvalid[cv]).sum())}
        sweep.append(row)
        print(r, j, row['claimed'], 'rank', row['rank_all'], 'ties', row['ties_all'], 'margin %.4f' % row['margin_all'],
              'ff rank', row['rank_flagfree'], 'ff margin', row['margin_flagfree'], flush=True)
    res['per_byte'] = sweep
json.dump(res, open(OUT, 'w'), indent=1)
print(json.dumps(res['replication'], indent=1))
