"""Shared setup for the MDCT-continuity reproduction of group 43752489.

Frame index in a group: f = 4*cyc + role (cyc 0..14).  Role r frame's masked payload byte 3j
is XORed with mask[r, j]; role 3 j10 is clear (mask 0).

Decode model (step 1): STREAM = group 43752488 (role 0 frames only, CRC-keyed ks[0..15];
roles 1-3 erased) followed by all 60 frames of 43752489 under the claimed key, then frame 0
of 43752490 (role 0, its own ks[0..15]) continuing the stream.
Candidate frames of ONE role are decoded with LIGHT and the per-frame context taken from
that stream (exact: the context of a role-r frame is the state left by frame f-1, which is
an unchanged role-(r-1) frame; no claimed frame uses SPT shortening, see README).
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
HC = HERE.parent
sys.path.insert(0, str(HC))
sys.path.insert(0, str(HC/'probe'))
from load import load_groups, claim_mask, TARGET, DUMP, KEYS  # noqa: E402,F401
from evs_candidates import group_frames_from_du, known_mask_from_text, unmask_group  # noqa: E402
import pulse  # noqa: E402
from pulse import (PulseProbe, ProbePool, pulse_matrix, band_energies, smooth3, cosine,  # noqa: E402,F401
                   mdct_cos, ctx_from_stream, plaintext, KEYED, invariant_bins)

HQ_CYC = list(range(6, 15))          # cycles carrying the 0xF8 LR-MDCT frames
RESULTS = HERE/'results'
RESULTS.mkdir(exist_ok=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def dump_json(name, obj):
    (RESULTS/name).write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))


class Setup:
    """Frames, claimed plaintext and the reference STREAM decode."""

    def __init__(self, probe=None):
        G, KS = load_groups()
        self.fr = group_frames_from_du(G[TARGET])                    # (60, 33) masked
        self.M = claim_mask()                                       # (4, 11) claimed
        self.M[3, 10] = 0                                           # role 3 j10 is clear
        self.plain = unmask_group(self.fr, self.M, np.ones((4, 11), bool))
        # history 43752488: role 0 only
        h = TARGET - 1
        mh, kh = known_mask_from_text(KS[h][0])
        self.hist = unmask_group(group_frames_from_du(G[h]), mh, kh)
        self.hgood = np.zeros(60, bool)
        self.hgood[0::4] = True
        # next group 43752490: role 0 exact
        n = TARGET + 1
        mn, kn = known_mask_from_text(KS[n][0])
        self.nxt = unmask_group(group_frames_from_du(G[n]), mn, kn)
        self.ks16 = {c: bytes(KS[c][0]).hex() for c in (h, TARGET, n)}
        self.crc16 = {c: bool(np.all(KS[c][1])) for c in (h, TARGET, n)}
        own = probe is None
        pp = PulseProbe() if own else probe
        try:
            pp.reset_stream()
            rh, _ = pp.stream(self.hist, self.hgood, pcm=False)
            rt, self.pcm_t = pp.stream(self.plain, None, pcm=True)
            rn, _ = pp.stream(self.nxt[:1], None, pcm=False)
        finally:
            if own:
                pp.close()
        self.rec_hist, self.rec, self.rec_next0 = rh, rt, rn[0]
        allrec = np.concatenate([rh, rt, rn])
        ctx = ctx_from_stream(allrec)
        self.ctx = ctx[60:120]                                     # (60, 5) context entering each target frame
        self.ctx_next0 = ctx[120]
        self.P, self.ok = pulse_matrix(self.rec)
        self.Pn0, self.okn0 = pulse_matrix(rn)
        self.E = band_energies(self.rec)
        self.stat = self.ok & (self.rec['is_transient'] == 0)
        self.statn0 = bool(self.okn0[0] and rn['is_transient'][0] == 0)

    # ---------- frame sets ----------
    def hq_frames(self, r):
        return np.array([4*c + r for c in HQ_CYC])

    def pairs(self, kind, r):
        """List of (frame_a, frame_b) pairs (frame index; 'n0' = next group's role-0 cycle-0)
        with both frames stationary LR-MDCT under the claim.
        kind 'prev': (r-1 -> r) same cycle [the handoff's statistic]
             'next': (r -> r+1) same cycle; for r = 3: R3[c] -> R0[c+1], c = 6..13, and R3[14] -> n0
             'self': (r, c) -> (r, c+1), same role 80 ms apart, c = 6..13
             'x3':   r must be 3; only R3[14] -> n0 (the handoff's cross-group pair)"""
        out = []
        for c in HQ_CYC:
            if kind == 'prev':
                a, b = 4*c + r - 1, 4*c + r
            elif kind == 'next':
                a = 4*c + r
                b = 4*(c + 1) if r == 3 else 4*c + r + 1
            elif kind == 'self':
                if c == 14:
                    continue
                a, b = 4*c + r, 4*(c + 1) + r
            elif kind == 'x3':
                if c != 14:
                    continue
                a, b = 59, 60
            sa = self.stat[a]
            sb = self.statn0 if b == 60 else self.stat[b]
            if sa and sb:
                out.append((a, b))
        return out

    def ref_pulses(self, idx):
        """Claimed / exact pulses of frame idx (60 = next group's frame 0)."""
        return self.Pn0[0] if idx == 60 else self.P[idx]


def role_candidates(S, r, frames_idx, values, js):
    """Plaintext candidate frames for role r: frames_idx (n,), values (K, len(js)) mask bytes for
    positions js, all other j at the claimed mask.  Returns (K, n, 33)."""
    K = len(values)
    masks = np.repeat(S.M[r][None], K, 0)
    masks[:, js] = values
    fr = S.fr[frames_idx]                                       # (n, 33) masked
    out = np.repeat(fr[None], K, 0).copy()
    for t, j in enumerate(range(11)):
        out[:, :, 1 + KEYED[j]] ^= masks[:, j][:, None]
    return out


def decode_role(pp, S, frames_idx, cands, stop=True):
    """LIGHT-decode candidate frames (K, n, 33) at positions frames_idx with the stream context.
    Returns P (K, n, 640), ok (K, n), rec."""
    K, n = cands.shape[:2]
    ctx = np.broadcast_to(S.ctx[frames_idx][None], (K, n, 5)).reshape(-1, 5)
    rec = pp.light(cands.reshape(-1, 33), ctx=ctx, stop_at_pulses=stop).reshape(K, n)
    P, ok = pulse_matrix(rec)
    return P, ok, rec


def pair_stat(S, pairs, Pr_by_frame):
    """Mean smooth3 cosine over pairs; Pr_by_frame: dict frame -> (K, 640) candidate pulses for the
    frames being varied (others from the claimed/exact decode).  Returns (K,)."""
    vals = []
    for a, b in pairs:
        pa = Pr_by_frame.get(a, S.ref_pulses(a))
        pb = Pr_by_frame.get(b, S.ref_pulses(b))
        vals.append(mdct_cos(pa, pb))
    v = np.array(vals)
    return v.mean(0)


def rank_desc(value, others):
    """Rank of value among value+others when sorted descending: 1 + #(others > value); also ties."""
    others = np.asarray(others)
    return int((others > value).sum()) + 1, int((others == value).sum())


def rank_asc(value, others):
    others = np.asarray(others)
    return int((others < value).sum()) + 1, int((others == value).sum())
