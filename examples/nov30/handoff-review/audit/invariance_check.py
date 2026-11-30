"""E1: test the handoff's Stage-3 claim on exact truth.

Claim (handoff 3.4): pulses decoded before the arithmetic decoder reaches p21 (frame bit 176,
incl. its 16-bit look-ahead) are '100% determined by (p0..p18), independent of p21..p30', and
the bins where four probe suffixes (p21,p24,p27,p30) = 00000000 / ffffffff / 55aa55aa /
aa55aa55 give identical pulses ('inv' bins, 11-21 nonzero per frame) lock real pulse peaks.

Source fact checked here: tcq_core_LR_dec() decodes the 10 LSB-TCQ path symbols
(LoadTCQdata) AFTER all bands, i.e. from the end of the TCQ block (~p27/p30), and
RestoreTCQdec() then rewrites up to 2*TCQ_AMP = 20 nonzero magnitudes (5m -> 5m +- 1) in the
FIRST-decoded qualifying bands.  So the post-restore inp_vector (what the handoff's
hq_pulse_probe returns) can depend on p21..p30 even in early bands; the raw TCQ pulses cannot.

Data: exact plaintext of role-0 0xF8 frames (ks[0..10] CRC-supported) in the DEV captures,
decoded per frame from the reset context with work/handoff-check/probe (hq_pulse_probe, 1 process).

    python3 work/handoff-check/audit/invariance_check.py   -> invariance_check.json
"""
import json
import sys
from pathlib import Path

import numpy as np

from dev_load import dev_groups

sys.path.insert(0, '/home/user/kcbs-drm/scripts')
sys.path.insert(0, '/home/user/kcbs-drm/work/handoff-check/probe')
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402
from pulse import PulseProbe, pulse_matrix, bin_horizon, PROBE_SUFFIXES, FRAME_BYTES  # noqa: E402

OUT = Path(__file__).resolve().parent / 'invariance_check.json'
P21_BIT = 8 + 8 * 21          # 176
SUFFIX_POS = [1 + 21, 1 + 24, 1 + 27, 1 + 30]   # frame bytes of p21, p24, p27, p30
RNG = np.random.default_rng(20261130)
N_RANDOM = 4                  # extra random suffixes: truth vs suffix comparisons only

G, K = dev_groups()
truth = []
for c in sorted(K):
    if c not in G:
        continue
    fr = group_frames_from_du(G[c])
    m, kn = known_mask_from_text(K[c])
    p = unmask_group(fr, m, kn)
    for f in range(0, 60, 4):          # role 0: all 11 mask bytes known exactly
        if p[f, 0] == 0xF8:
            truth.append(p[f])
T = np.array(truth, np.uint8)
n = len(T)
variants = [bytes(s) for s in PROBE_SUFFIXES] + [bytes(RNG.integers(0, 256, 4, dtype=np.uint8)) for _ in range(N_RANDOM)]
stack = np.repeat(T[None], 1 + len(variants), 0)
for k, s in enumerate(variants):
    for t, pos in enumerate(SUFFIX_POS):
        stack[k + 1, :, pos] = s[t]
with PulseProbe() as pp:
    rec = pp.light(stack.reshape(-1, FRAME_BYTES), stop_at_pulses=True).reshape(1 + len(variants), n)
P, valid = pulse_matrix(rec)
R, _ = pulse_matrix(rec, raw=True)
tr = rec[0]
nontr = valid.all(0) & (tr['is_transient'] == 0)
H = bin_horizon(tr)                                 # from the truth record (raw-pulse horizon)
early = (H >= 0) & (H <= P21_BIT)

res = {'frames_role0_f8': int(n), 'frames_used_nontransient_all_valid': int(nontr.sum()),
       'variants': [v.hex() for v in variants]}
sel = nontr
# 1. raw pulses: early bins must agree with truth for every suffix
raw_diff = np.zeros(n, int)
post_diff = np.zeros(n, int)
post_absdiff = np.zeros(n, int)
for k in range(1, 1 + len(variants)):
    raw_diff += ((R[k] != R[0]) & early).sum(1)
    post_diff += ((P[k] != P[0]) & early).sum(1)
    post_absdiff += ((np.abs(P[k]) != np.abs(P[0])) & early).sum(1)
res['early_bins_per_frame_median'] = float(np.median(early[sel].sum(1)))
res['early_nonzero_truth_bins_per_frame_median'] = float(np.median((early & (P[0] != 0))[sel].sum(1)))
res['raw_early_bins_differing_from_truth_total'] = int(raw_diff[sel].sum())
res['post_early_bins_differing_from_truth_total(any variant, summed)'] = int(post_diff[sel].sum())
res['frames_with_any_post_early_difference'] = int((post_diff[sel] > 0).sum())
res['frames_with_any_post_early_abs_difference'] = int((post_absdiff[sel] > 0).sum())
# restore effect on the truth itself: bins where pulses != 5 * raw
restored = (P[0] != 5 * R[0]) & (R[0] != 0)
res['truth_restored_bins_per_frame_median_max'] = [float(np.median(restored[sel].sum(1))), int(restored[sel].sum(1).max())]
res['truth_restored_bins_that_are_early_fraction'] = float((restored & early)[sel].sum() / max(1, restored[sel].sum()))
# 2. the handoff's inv mask (4 probe suffixes, post-restore pulses) vs truth
Q = P[1:5]
inv = (Q[0] == Q[1]) & (Q[0] == Q[2]) & (Q[0] == Q[3])
inv_nz = inv & (Q[0] != 0)
res['inv_nonzero_bins_per_frame'] = {'median': float(np.median(inv_nz[sel].sum(1))),
                                     'p10_p90': [float(np.percentile(inv_nz[sel].sum(1), 10)), float(np.percentile(inv_nz[sel].sum(1), 90))]}
res['inv_nonzero_bins_total'] = int(inv_nz[sel].sum())
res['inv_nonzero_bins_not_equal_truth'] = int((inv_nz & (Q[0] != P[0]))[sel].sum())
res['inv_nonzero_bins_abs_not_equal_truth'] = int((inv_nz & (np.abs(Q[0]) != np.abs(P[0])))[sel].sum())
res['inv_zero_bins_where_truth_nonzero'] = int((inv & (Q[0] == 0) & (P[0] != 0))[sel].sum())
res['frames_with_any_inv_bin_not_equal_truth'] = int(((inv & (Q[0] != P[0])).sum(1) > 0)[sel].sum())
res['early_nonzero_truth_bins_excluded_from_inv_fraction'] = float(
    ((early & (P[0] != 0) & ~inv)[sel].sum()) / max(1, (early & (P[0] != 0))[sel].sum()))
json.dump(res, open(OUT, 'w'), indent=1)
print(json.dumps(res, indent=1))
