"""Shared code for the role-0 labelled test of the handoff's Stage 1 and Stage 3.

Data: the seven Nov 25-26 Dream dumps in contrib/kcbsdrm/reference/sf_*.bin with the
text-derived ks[0..15] in contrib/kcbsdrm/keys/*.npz (role 0 j0..j10, role 1 j0..j4).
"""
import ctypes
import hashlib
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(ROOT/'contrib/kcbsdrm/scripts'))
sys.path.insert(0, str(ROOT/'work/handoff-check/probe'))
from pair_analyze import records, trim_loop, integrity, groups, counter  # noqa: E402
from evs_candidates import group_frames_from_du  # noqa: E402

REF = ROOT/'contrib/kcbsdrm/reference'
KEYS = ROOT/'contrib/kcbsdrm/keys'
# (capture tag, dump, key archive)
CAPTURES = [
    ('1125_0448_hik', REF/'sf_2026-11-25_0448KST_3205_hik.bin', KEYS/'keys_2026-11-25.npz'),
    ('1125_0457_hik', REF/'sf_2026-11-25_0457KST_3205_hik.bin', KEYS/'keys_2026-11-25.npz'),
    ('1125_1246_merged', REF/'sf_2026-11-25_1246KST_6140_merged.bin', KEYS/'keys_2026-11-25_1246KST_merged.npz'),
    ('1125_2242_hl5ntr', REF/'sf_2026-11-25_2242KST_3205_hl5ntr.bin', KEYS/'keys_2026-11-25_2242KST_3205_hl5ntr.npz'),
    ('1126_0500_hl5ntr', REF/'sf_2026-11-26_0500KST_3205_hl5ntr.bin', KEYS/'keys_2026-11-26_0500KST_3205_hl5ntr.npz'),
    ('1126_0642_merged', REF/'sf_2026-11-26_0642KST_merged.bin', KEYS/'keys_2026-11-26_0642KST_merged.npz'),
    ('1126_1008_merged', REF/'sf_2026-11-26_1008KST_merged.bin', KEYS/'keys_2026-11-26_1008KST_merged.npz'),
]
F8 = 0xF8
NCYC = 15


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_all():
    """{counter: dict(capture, frames (60,33) masked, ks16, full)} over all captures.
    A counter seen in two dumps (0448/0457 share keys) keeps its first copy; copies are
    checked to be byte-identical."""
    out = {}
    dup_mismatch = 0
    for tag, dump, keys in CAPTURES:
        r = trim_loop(records(str(dump))[0])[0]
        du, good = integrity(r)[:2]
        z = np.load(keys)
        ks = {int(c): (k, s) for c, k, s in zip(z['counters'], z['ks'], z['crc_supported'])}
        for i in groups(du, good):
            c = counter(du, i)
            fr = group_frames_from_du(du[i:i+3])
            if c in out:
                dup_mismatch += int(not np.array_equal(out[c]['frames'], fr))
                continue
            if c in ks:
                k16, sup = ks[c]
                out[c] = dict(capture=tag, frames=fr, ks16=np.asarray(k16, np.uint8),
                              full=bool(np.asarray(sup).all()))
            else:
                out[c] = dict(capture=tag, frames=fr, ks16=None, full=False)
    return out, dup_mismatch


def role_masks(ks16):
    """(role-0 mask (11,), role-1 known j0..j4 (5,))."""
    ks16 = np.asarray(ks16, np.uint8)
    return ks16[:11].copy(), ks16[11:16].copy()


def frame_index(cycle, role):
    return 4*cycle + role


def stationary_f8(frames, role, mask_j0):
    """(15,) bool: role-r frame of each cycle is mode 0xF8 and its plaintext class bit
    (frame bit 8 = MSB of payload byte 0) is 0 (HQ_NORMAL), given that role's ks j0."""
    idx = np.array([frame_index(c, role) for c in range(NCYC)])
    mode = frames[idx, 0]
    p0 = frames[idx, 1] ^ np.uint8(mask_j0)
    return (mode == F8) & ((p0 & 0x80) == 0)


# --------------------------------------------------------------------- envelope decoder
_lib = ctypes.CDLL(str(HERE/'libenvdec.so'))
_lib.envdec_batch.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                              ctypes.c_void_p, ctypes.c_void_p]
BANDS = 22
L_QINT = 322122547          # xcore_config_32kHz_013200bps_long (rom_com.c:14222), Q29 = 0.6
BQ0 = None                  # calibrated against the probe (validate_envdec.py), see bq0()


def envdec(frames):
    """Decode the HQ_NORMAL 22-band envelope of plaintext frames (..., 33).
    Returns dict of arrays with leading shape frames.shape[:-1]:
      status (0 decoded, 1 transient = not decoded), ber (read past bit 264),
      env_start, env_end, cmode, msb_end (small-symbol mode only), clas, lcmode,
      bq2 (..,22) differential indices, dep (..,22), h (..,22) horizon of band k."""
    fr = np.ascontiguousarray(np.asarray(frames, np.uint8).reshape(-1, 33))
    n = len(fr)
    meta = np.zeros((n, 8), np.int32)
    bq2 = np.zeros((n, BANDS), np.int32)
    dep = np.zeros((n, BANDS), np.int32)
    h = np.zeros((n, BANDS), np.int32)
    if n:
        _lib.envdec_batch(fr.ctypes.data, n, meta.ctypes.data, bq2.ctypes.data, dep.ctypes.data,
                          h.ctypes.data)
    lead = np.asarray(frames).shape[:-1]
    out = dict(status=meta[:, 0], ber=meta[:, 1], env_start=meta[:, 2], env_end=meta[:, 3],
               cmode=meta[:, 4], msb_end=meta[:, 5], clas=meta[:, 6], lcmode=meta[:, 7],
               bq2=bq2, dep=dep, h=h)
    return {k: v.reshape(lead + v.shape[1:]) for k, v in out.items()}


def l_mls(lv, v):
    """basop L_mls(Lv, v) (lib_com/basop32.c:2256) for int arrays v (no saturation needed
    for |v| < 2^12 and Lv = L_QINT)."""
    v = np.asarray(v, np.int64)
    lo = lv & 0xFFFF
    hi = (lv >> 16) & 0xFFFF
    if hi >= 0x8000:
        hi -= 0x10000
    return ((lo*v) >> 15) + 2*v*hi


def energies(dec, bq0):
    """log2 band energies (..., 22) float64 from envdec() output: exactly
    band_energy[k] = (float)(L_mls(L_qint, bq1[k]) / 2^14)."""
    bq1 = np.cumsum(dec['bq2'], axis=-1) + bq0
    return (l_mls(L_QINT, bq1).astype(np.float64) / 16384.0).astype(np.float32).astype(np.float64)


def energy_ber(E):
    """band_energy > 45.0f or < -6.7f -> BER_detect (hq_lr_dec.c:156)."""
    return (E > np.float32(45.0)) | (E < np.float32(-6.7))


def masked_bit_start(j):
    return 8 + 24*j


def set_role_bytes(frames, mask11, known_js, fill=None, unknown_js=()):
    """Plaintext (N,33): XOR mask[j] into payload byte 3j for j in known_js; SET payload
    byte 3j to fill[t] for unknown_js[t] (if fill given); other bytes as received."""
    out = np.array(frames, np.uint8, copy=True)
    for j in known_js:
        out[..., 1 + 3*j] ^= np.uint8(mask11[j])
    if fill is not None:
        for t, j in enumerate(unknown_js):
            out[..., 1 + 3*j] = np.uint8(fill[t])
    return out
