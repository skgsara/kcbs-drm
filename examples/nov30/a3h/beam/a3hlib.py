"""Shared code for the blind pure-HQ A3.H pipeline study (work/a3h/beam).

Read-only imports from work/handoff-check (probe, synthetic/common.py, role0-labelled envdec).
Frames are 264-bit EVS 13.2 kbps SWB frames (N, 33) uint8; payload byte 3j of a role-r frame
(frame byte 1 + 3j, frame bits 8+24j .. 15+24j) is XORed with mask[r, j]; mask[3, 10] = 0.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HC = ROOT/'work/handoff-check'
STREAMS = ROOT/'work/phase1/streams'
RESULTS = HERE/'results'
sys.path.insert(0, str(HC/'probe'))
sys.path.insert(0, str(ROOT/'scripts'))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


syn = _load('hc_syn_common', HC/'synthetic/common.py')          # term_probe, term_pool, canonical_termination
r0 = _load('hc_r0_common', HC/'role0-labelled/common.py')        # envdec, energies, energy_ber
from pulse import (band_horizon, smooth3, cosine, mdct_cos, ctx_after, ctx_from_stream, pulse_matrix,  # noqa: E402,F401
                   KEYED, KIND_PULSES, RESET_CTX, PROBE_SUFFIXES, suffix_fill, NBIN)

term_probe, term_pool, canonical_termination = syn.term_probe, syn.term_pool, syn.canonical_termination
envdec, energies, energy_ber = r0.envdec, r0.energies, r0.energy_ber
BQ0 = 40                      # role0-labelled/validate_envdec.py (24,389/24,389 exact)
MUSIC = syn.MUSIC
LR_MODES = (0xF8, 0xF9, 0xFA, 0xFB)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_dump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))


def fub(j_next):
    """First unknown frame bit when mask bytes j < j_next are assigned."""
    return 8 + 24*j_next


# ----------------------------------------------------------------------------- hashing / ordering
_FNV = np.uint64(0x100000001b3)


def tie_key(prefix, seed):
    """Deterministic per-candidate tie-break key (uint64) from the prefix bytes (C, L)."""
    prefix = np.asarray(prefix, np.uint64)
    k = np.full(len(prefix), np.uint64(0xcbf29ce484222325) ^ np.uint64(seed), np.uint64)
    with np.errstate(over='ignore'):
        for i in range(prefix.shape[1]):
            k = (k ^ prefix[:, i]) * _FNV
            k ^= k >> np.uint64(29)
    return k


def code_of(prefix):
    """uint64 code of prefixes (C, L <= 8): big-endian bytes; parent code = code >> 8."""
    prefix = np.asarray(prefix, np.uint64)
    c = np.zeros(len(prefix), np.uint64)
    for i in range(prefix.shape[1]):
        c = (c << np.uint64(8)) | prefix[:, i]
    return c


# ----------------------------------------------------------------------------- determined bins
def det_bins(rec, first_unknown_bit):
    """Fast exact equivalent of pulse.determined_bins (band horizon <= first_unknown_bit on
    pulses_raw), vectorised over the band layouts.  rec: (N,) -> (N, 640) bool."""
    rec = np.asarray(rec).reshape(-1)
    n = len(rec)
    hb = band_horizon(rec)                                        # (N, 32)
    key = np.concatenate([rec['band_start'], rec['band_end'], rec['bands'][:, None],
                          (rec['stage'][:, None] >= 6).astype(np.int16)], 1)
    uk, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    maps = np.full((len(uk), NBIN), -1, np.int16)
    for u, row in enumerate(uk):
        if row[-1] == 0:
            continue
        nb = int(row[64])
        for b in range(nb):
            s, e = int(row[b]), int(row[32 + b])
            maps[u, s:e + 1] = b
    bidx = maps[inv]                                              # (N, 640)
    h = np.take_along_axis(hb, np.clip(bidx, 0, 31).astype(np.int64), 1)
    h = np.where(bidx >= 0, h, -1)
    return (h >= 0) & (h <= first_unknown_bit) & (n > 0)


def smooth3f(x):
    """float32 smooth3 along the last axis (same kernel as pulse.smooth3)."""
    x = np.asarray(x, np.float32)
    y = np.empty_like(x)
    y[..., 1:-1] = 0.25*x[..., :-2] + 0.5*x[..., 1:-1] + 0.25*x[..., 2:]
    y[..., 0] = 0.75*x[..., 0] + 0.25*x[..., 1]
    y[..., -1] = 0.75*x[..., -1] + 0.25*x[..., -2]
    return y


def det_cont(rec, R, first_unknown_bit):
    """Stage-2 score per (candidate, frame): masked cosine between smooth3(|pulses_raw| * det)
    and the reference R = smooth3(|P_ref|), both restricted to the candidate's determined bins
    det (exact: band horizon <= first_unknown_bit).  rec (C, F), R (F, 640) -> (C, F) float32;
    0 where the frame did not reach the pulses or no determined bin carries energy."""
    C, F = rec.shape
    det = det_bins(rec.reshape(-1), first_unknown_bit).reshape(C, F, NBIN)
    ok = rec['kind'] == KIND_PULSES
    det &= ok[..., None]
    S = smooth3f(np.abs(rec['pulses_raw']).astype(np.float32) * det) * det
    Rm = R[None].astype(np.float32) * det
    num = (S*Rm).sum(-1)
    den = np.sqrt((S*S).sum(-1) * (Rm*Rm).sum(-1))
    return np.where(den > 0, num/np.maximum(den, 1e-12), 0.0).astype(np.float32), det.sum(-1)


# ----------------------------------------------------------------------------- frame building
def set_bytes(frames, js, values):
    """frames (..., 33) ciphertext; XOR mask bytes `values` (C, len(js)) into payload bytes 3j.
    Returns (C,) + frames.shape plaintext candidates."""
    values = np.asarray(values, np.uint8)
    out = np.broadcast_to(frames, (len(values),) + frames.shape).copy()
    for i, j in enumerate(js):
        sl = (slice(None),) + (None,)*(frames.ndim - 1)
        out[..., 1 + KEYED[j]] ^= values[:, i][sl]
    return out
