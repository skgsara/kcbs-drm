"""Shared helpers for the wrong-prefix (decoy) Stage-4 study.

Imports (read-only) the handoff-check tools:
  work/handoff-check/synthetic/common.py  term_pool, term_probe, canonical_termination (exact TCQ gate)
  work/handoff-check/probe/pulse.py       pulse_matrix, mdct_cos, KEYED, KIND_PULSES

enumerate_gate() enumerates all 65,536 values of two mask bytes (ja, jb) on every LR-MDCT frame of one role
and applies the canonical-termination gate frame by frame with early exit: a candidate is decoded on frame k
only if it passed frames 0..k-1.  The surviving set is identical to decoding every candidate on every frame
and AND-ing the gate (the gate is a per-frame AND); only the work is smaller.  Decoding uses LIGHT with
stop_at_pulses=True, which leaves the termination capture and the pulses unchanged (checked:
scratch timing test, 36,864 frames, gate and pulses identical to the full decode).
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HC = ROOT/'work/handoff-check'
sys.path.insert(0, str(HC/'synthetic'))
sys.path.insert(0, str(HC/'probe'))
sys.path.insert(0, str(ROOT/'scripts'))
from common import term_pool, term_probe, canonical_termination  # noqa: E402,F401
from pulse import pulse_matrix, mdct_cos, KEYED, KIND_PULSES  # noqa: E402,F401

RESULTS = HERE/'results'
RESULTS.mkdir(exist_ok=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def json_dump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else
                                     (int(o) if isinstance(o, np.integer) else
                                      (float(o) if isinstance(o, np.floating) else str(o)))))


def base_frames(masked_L, cand_mask, js):
    """Plaintext frames (nL, 33) with every j not in js unmasked by cand_mask[j]; the js positions keep
    the ciphertext, so XOR-ing a mask value there gives the candidate plaintext."""
    out = np.array(masked_L, np.uint8, copy=True)
    for j in range(11):
        if j not in js:
            out[:, 1 + KEYED[j]] ^= cand_mask[j]
    return out


def enumerate_gate(pool, base, ctx_L, js, chunk=8192, keep_rec_fields=('bit_ar_end',)):
    """All 65,536 (x, y) mask values for positions js = (ja, jb) (index = x*256 + y), gated with the
    canonical TCQ termination on every frame of `base` (nL, 33), early exit, frames in the given order.

    Returns dict:
      idx         (S,) int  surviving candidate indices (passed every frame)
      Q           (S, nL, 640) int16 final pulses of the survivors on every frame
      alive_after (nL,) int  number of candidates alive after frames 0..k
      decoded     int      total frames decoded
    """
    nL = len(base)
    alive = np.arange(65536)
    Qs = []                      # per frame k: pulses (len(alive_k_out), 640) for candidates alive after k
    alive_after = []
    decoded = 0
    pa = 1 + KEYED[js[0]]
    pb = 1 + KEYED[js[1]]
    for k in range(nL):
        oks, Qk = [], []
        for c0 in range(0, len(alive), chunk):
            a = alive[c0:c0 + chunk]
            fr = np.broadcast_to(base[k], (len(a), 33)).copy()
            fr[:, pa] ^= (a >> 8).astype(np.uint8)
            fr[:, pb] ^= (a & 255).astype(np.uint8)
            rec = pool.light(fr, ctx=np.broadcast_to(ctx_L[k], (len(a), 5)), stop_at_pulses=True)
            decoded += len(a)
            ok = canonical_termination(rec, fr)['ok']
            P, _ = pulse_matrix(rec)
            oks.append(ok)
            Qk.append(P[ok])
        ok = np.concatenate(oks) if oks else np.zeros(0, bool)
        Qs = [q[ok] for q in Qs]
        Qs.append(np.concatenate(Qk) if Qk else np.zeros((0, 640), np.int16))
        alive = alive[ok]
        alive_after.append(int(len(alive)))
        if not len(alive):
            break
    if len(alive):
        Q = np.stack(Qs, 1)
    else:
        Q = np.zeros((0, nL, 640), np.int16)
    return dict(idx=alive, Q=Q, alive_after=alive_after, decoded=decoded)


def pair_scores(Q, prev_pairs, self_pairs):
    """Q (S, nL, 640) candidate pulses of the role's LR frames.
    prev_pairs: list of (i, P_ref (640,)) - frame i of the role against a fixed reference (role r-1).
    self_pairs: list of (i, i2) - frame i against frame i2 of the same candidate (same role, next cycle).
    Returns (prev (S,), self (S,)) mean smooth3 cosines (NaN if no pairs)."""
    S = len(Q)
    if prev_pairs and S:
        prev = np.mean([mdct_cos(Q[:, i], Pr[None]) for i, Pr in prev_pairs], 0)
    else:
        prev = np.full(S, np.nan)
    if self_pairs and S:
        selfv = np.mean([mdct_cos(Q[:, i], Q[:, i2]) for i, i2 in self_pairs], 0)
    else:
        selfv = np.full(S, np.nan)
    return prev, selfv


def summarize_vs_truth(prev, selfv, t_prev, t_self, exclude=None):
    """Compare survivor scores with the truth's.  exclude: bool mask of survivors to drop (truth itself)."""
    keep = np.ones(len(prev), bool) if exclude is None else ~exclude
    p, s = prev[keep], selfv[keep]
    out = dict(n=int(keep.sum()))
    if not len(p):
        return out
    out.update(best_prev=round(float(np.nanmax(p)), 4), best_self=round(float(np.nanmax(s)), 4) if np.isfinite(s).any() else None,
               margin_prev=round(float(t_prev - np.nanmax(p)), 4),
               margin_self=round(float(t_self - np.nanmax(s)), 4) if np.isfinite(s).any() else None,
               n_beat_prev=int((p >= t_prev).sum()), n_beat_self=int((s >= t_self).sum()),
               n_beat_both=int(((p >= t_prev) & (s >= t_self)).sum()))
    bp = int(np.nanargmax(p))
    out['self_of_best_prev'] = round(float(s[bp]), 4) if np.isfinite(s[bp]) else None
    return out
