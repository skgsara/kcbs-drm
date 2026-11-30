"""E5: how much does the TCQ end-of-block (tail) consistency discriminate late mask bytes?

Source facts: tcq_core_LR_enc() memsets its buffer to 0, arithmetic-codes into it with
max_bits = bit_budget, calls ar_encoder_done() and pushes ALL bit_budget bits
(lib_enc/tcq_core_enc.c:105-109, 369, 384-393).  So in an encoder-produced frame the bits after
the arithmetic code's end, up to the TCQ block end, are zero.  The decoder never checks this.
Criterion (approximation of the handoff's 'probe-layout' / tcq-tree end condition, using the
probe's bit_ar_end = position after ar_decoder_done's 14-bit rollback):
    TAIL_OK(frame) := bit_ar_end <= bit_tcq_block_end  and  frame bits [bit_ar_end + d, block_end) == 0
for slack d = 0, 1, 2.

(1) Positive control: exact DEV role-0 0xF8 frames (ks[0..10] CRC-supported): fraction TAIL_OK.
(2) Negative control: the same frames with p30 (j10) replaced by each of 256 values: fraction
    TAIL_OK per wrong value.
(3) Target group under the claimed key: per hidden byte, number of the 256 values for which every
    HQ frame of the role is TAIL_OK.

    python3 work/handoff-check/audit/tail_check.py   -> tail_check.json
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, '/home/user/kcbs-drm/scripts')
sys.path.insert(0, '/home/user/kcbs-drm/work/handoff-check/probe')
from dev_load import dev_groups  # noqa: E402
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402
from pulse import PulseProbe, FRAME_BYTES, KIND_PULSES  # noqa: E402

OUT = HERE / 'tail_check.json'


def tail_ok(frames, rec, d):
    """(n,) bool for frames (n,33) and their LIGHT records."""
    bits = np.unpackbits(np.asarray(frames, np.uint8), axis=1)       # (n, 264) MSB first
    ok = np.zeros(len(frames), bool)
    for i, r in enumerate(rec):
        if r['kind'] != KIND_PULSES:
            continue
        a, e = int(r['bit_ar_end']), int(r['bit_tcq_block_end'])
        if a > e:
            continue
        ok[i] = not bits[i, min(e, a + d):e].any()
    return ok


res = {}
G, K = dev_groups()
T = []
for c in sorted(K):
    if c not in G:
        continue
    p = unmask_group(group_frames_from_du(G[c]), *known_mask_from_text(K[c]))
    T += [p[f] for f in range(0, 60, 4) if p[f, 0] == 0xF8]
T = np.array(T, np.uint8)
with PulseProbe() as pp:
    rec = pp.light(T)
    v = rec['kind'] == KIND_PULSES
    res['dev_role0_f8_frames'] = int(len(T))
    res['dev_role0_f8_frames_reaching_tcq'] = int(v.sum())
    res['dev_truth_ar_end_minus_block_end_hist'] = {str(k): int(n) for k, n in zip(*np.unique(
        rec['bit_ar_end'][v].astype(int) - rec['bit_tcq_block_end'][v].astype(int), return_counts=True))}
    res['dev_truth_block_end_hist'] = {str(k): int(n) for k, n in zip(*np.unique(rec['bit_tcq_block_end'][v], return_counts=True))}
    for d in (0, 1, 2):
        res['dev_truth_tail_ok_fraction_d%d' % d] = float(tail_ok(T[v], rec[v], d).mean())
    # negative control: p30 replaced by every value (truth included as value p30_true)
    sub = T[v][:2000]
    acc = {0: [], 1: [], 2: []}
    for val in range(256):
        X = sub.copy()
        X[:, 31] = val
        rr = pp.light(X)
        same = sub[:, 31] == val
        for d in (0, 1, 2):
            acc[d].append(tail_ok(X[~same], rr[~same], d).mean())
    for d in (0, 1, 2):
        res['dev_wrong_p30_tail_ok_fraction_d%d_mean_over_values' % d] = float(np.mean(acc[d]))

    # (3) target group, claimed key
    Gt, KS = load_groups()
    fr = group_frames_from_du(Gt[TARGET])
    M0 = claim_mask()
    ALL = np.ones((4, 11), bool)
    rec0 = pp.light(unmask_group(fr, M0, ALL), chain=True)
    hq = rec0['kind'] == KIND_PULSES
    res['target_hq_frames'] = [int(f) for f in np.where(hq)[0]]
    for d in (0, 1, 2):
        res['target_claim_tail_ok_d%d' % d] = int(tail_ok(unmask_group(fr, M0, ALL)[hq], rec0[hq], d).sum())
    hidden = [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]
    per = []
    for (r, j) in hidden:
        frames_r = [f for f in range(r, 60, 4) if hq[f]]
        cnt = {0: [], 1: [], 2: []}
        for val in range(256):
            M = M0.copy()
            M[r, j] = val
            pl = unmask_group(fr, M, ALL)
            rr = pp.light(pl, chain=True)
            for d in (0, 1, 2):
                okf = tail_ok(pl[frames_r], rr[frames_r], d)
                if okf.all():
                    cnt[d].append(val)
        row = {'role': r, 'j': j, 'claimed': '%02x' % M0[r, j], 'n_role_hq_frames': len(frames_r)}
        for d in (0, 1, 2):
            row['n_values_all_tail_ok_d%d' % d] = len(cnt[d])
            row['claimed_passes_d%d' % d] = int(M0[r, j]) in cnt[d]
            row['values_d%d' % d] = ['%02x' % x for x in cnt[d]][:40]
        per.append(row)
        print(r, j, row['claimed'], [row['n_values_all_tail_ok_d%d' % d] for d in (0, 1, 2)],
              [row['claimed_passes_d%d' % d] for d in (0, 1, 2)], flush=True)
    res['target_per_byte'] = per
json.dump(res, open(OUT, 'w'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'target_per_byte'}, indent=1))
