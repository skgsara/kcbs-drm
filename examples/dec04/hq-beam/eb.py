"""ctypes wrapper of work/hq-beam/libenvbeam.so (envbeam.c) and of the private envdec copy (P0 reference)."""
import ctypes
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT/'work/hq-beam'
LIB = WORK/'libenvbeam.so'
ENVDEC = WORK/'libenvdec.so'
BMAX = 32
NB = 22
KEY_OCT = 1 + 3*np.arange(11)          # word octet of key byte j
STEP = 322122547.0/536870912.0
L_QINT = 322122547
BQ0 = 40

_P = ctypes.c_void_p
_lib = ctypes.CDLL(str(LIB))
_lib.eb_parse_batch.argtypes = [_P, _P, ctypes.c_int, _P, _P, _P, _P, _P, _P]
_lib.eb_parse_stages.argtypes = [_P, ctypes.c_int, _P, ctypes.c_int, _P, _P, _P, _P, _P]
_lib.eb_sig_batch.argtypes = [_P, _P, ctypes.c_int, _P]
_lib.eb_score_batch.argtypes = [_P, _P, ctypes.c_int, _P, _P, _P, _P, _P, _P, _P]
_lib.eb_beam.argtypes = [ctypes.c_int, _P, _P, _P, _P, _P, _P, _P, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         ctypes.c_uint64, _P, ctypes.c_int, _P, _P, _P, _P, _P, _P, _P]
_lib.eb_emax.argtypes = [ctypes.c_int, _P, _P, _P, _P, _P, _P, _P, ctypes.c_int, ctypes.c_int, ctypes.c_uint64, _P, _P]
_lib.eb_sizeof_state.restype = ctypes.c_int

META = ('status', 'clas', 'cmode', 'lc_ns2', 'bands', 'pos', 'msb_end', 'env_end', 'ber', 'n_dec', 'n_fin',
        'range_fail', 'shift', 'low_start', 'n_pend', 'hdr')


def _c(a, dt):
    return np.ascontiguousarray(a, dtype=dt)


def known_mask(assigned, n=1):
    """(n,33) known mask: all bits known except the key bytes j not in `assigned`."""
    km = np.full((n, 33), 0xFF, np.uint8)
    for j in range(11):
        if j not in assigned:
            km[:, KEY_OCT[j]] = 0
    return km


def apply_key(cw, key, js=(0, 1, 2, 3)):
    """cw (n,33) cipher words; key (len(js),) or (n,len(js)) key bytes -> words with those bytes unmasked."""
    w = np.array(cw, np.uint8, copy=True).reshape(-1, 33)
    key = np.asarray(key, np.uint8)
    for t, j in enumerate(js):
        w[:, KEY_OCT[j]] ^= key[..., t] if key.ndim > 1 else key[t]
    return w


def parse(words, km, readmap=False):
    w = _c(np.asarray(words).reshape(-1, 33), np.uint8)
    n = len(w)
    km = _c(np.broadcast_to(np.asarray(km, np.uint8).reshape(-1, 33), (n, 33)), np.uint8)
    meta = np.zeros((n, 16), np.int32)
    bq1 = np.zeros((n, BMAX), np.int32)
    mu = np.zeros((n, BMAX))
    var = np.zeros((n, BMAX))
    E = np.zeros((n, BMAX), np.float32)
    rm = np.zeros((n, 33), np.uint8) if readmap else None
    if n:
        _lib.eb_parse_batch(w.ctypes.data, km.ctypes.data, n, meta.ctypes.data, bq1.ctypes.data, mu.ctypes.data,
                            var.ctypes.data, E.ctypes.data, rm.ctypes.data if readmap else None)
    out = {k: meta[:, i] for i, k in enumerate(META)}
    out.update(bq1=bq1, mu=mu, var=var, E=E)
    if readmap:
        out['readmap'] = rm
    return out


def parse_stages(words, kms):
    w = _c(np.asarray(words).reshape(-1, 33), np.uint8)
    kms = _c(np.asarray(kms).reshape(-1, 33), np.uint8)
    n, g = len(w), len(kms)
    meta = np.zeros((n, g, 16), np.int32)
    bq1 = np.zeros((n, g, BMAX), np.int32)
    mu = np.zeros((n, g, BMAX))
    var = np.zeros((n, g, BMAX))
    E = np.zeros((n, g, BMAX), np.float32)
    if n:
        _lib.eb_parse_stages(w.ctypes.data, n, kms.ctypes.data, g, meta.ctypes.data, bq1.ctypes.data,
                             mu.ctypes.data, var.ctypes.data, E.ctypes.data)
    out = {k: meta[:, :, i] for i, k in enumerate(META)}
    out.update(bq1=bq1, mu=mu, var=var, E=E)
    return out


def sig(words, km):
    w = _c(np.asarray(words).reshape(-1, 33), np.uint8)
    n = len(w)
    km = _c(np.broadcast_to(np.asarray(km, np.uint8).reshape(-1, 33), (n, 33)), np.uint8)
    s = np.zeros(n, np.uint64)
    if n:
        _lib.eb_sig_batch(w.ctypes.data, km.ctypes.data, n, s.ctypes.data)
    return s


class Model:
    """Score model of one fold: sigL (3,22) by lag 1..3, sigB (22,), header LLR tables (8,) for 0xF8 / 0xF9."""

    def __init__(self, sigL, sigB, hdr_f8, hdr_f9, info=None):
        self.sigL = _c(sigL, np.float64).reshape(3, NB)
        self.sigB = _c(sigB, np.float64).reshape(NB)
        self.hdr_f8 = np.asarray(hdr_f8, np.float64).reshape(8)
        self.hdr_f9 = np.asarray(hdr_f9, np.float64).reshape(8)
        self.info = info or {}

    def hdr(self, modes):
        modes = np.asarray(modes)
        return _c(np.where((modes == 0xF9)[:, None], self.hdr_f9[None, :], self.hdr_f8[None, :]), np.float64)


def anchor_arrays(frames):
    """frames: list of dicts with 'anchors': list of (lag, E22) (at most 2). -> anchors (n,2,22), valid, lag."""
    n = len(frames)
    A = np.zeros((n, 2, NB))
    v = np.zeros((n, 2), np.int32)
    lag = np.ones((n, 2), np.int32)
    for i, fr in enumerate(frames):
        for a, (L, e) in enumerate(fr['anchors'][:2]):
            A[i, a] = e
            v[i, a] = 1
            lag[i, a] = abs(int(L))
    return A, v, lag


def score(words, km, frames, model):
    w = _c(np.asarray(words).reshape(-1, 33), np.uint8)
    n = len(w)
    km = _c(np.broadcast_to(np.asarray(km, np.uint8).reshape(-1, 33), (n, 33)), np.uint8)
    A, v, lag = anchor_arrays(frames)
    hdr = model.hdr(w[:, 0])
    out = np.zeros(n)
    if n:
        _lib.eb_score_batch(w.ctypes.data, km.ctypes.data, n, A.ctypes.data, v.ctypes.data, lag.ctypes.data,
                            model.sigL.ctypes.data, model.sigB.ctypes.data, hdr.ctypes.data, out.ctypes.data)
    return out


def beam(cw, frames, model, B1=1024, B2=1024, Bf=64, seed=20261204, truth=None, n2=False):
    cw = _c(np.asarray(cw).reshape(-1, 33), np.uint8)
    nF = len(cw)
    A, v, lag = anchor_arrays(frames)
    hdr = model.hdr(cw[:, 0])
    keys = np.zeros(Bf, np.uint32)
    S = np.zeros(Bf)
    fs = np.zeros((Bf, nF))
    sg = np.zeros((Bf, nF), np.uint64)
    nout = np.zeros(1, np.int32)
    info = np.zeros(16, np.int64)
    tS = np.zeros(3)
    tr = _c(truth, np.int32) if truth is not None else None
    _lib.eb_beam(nF, cw.ctypes.data, A.ctypes.data, v.ctypes.data, lag.ctypes.data, model.sigL.ctypes.data,
                 model.sigB.ctypes.data, hdr.ctypes.data, B1, B2, Bf, ctypes.c_uint64(seed),
                 tr.ctypes.data if tr is not None else None, int(bool(n2)), keys.ctypes.data, S.ctypes.data,
                 fs.ctypes.data, sg.ctypes.data, nout.ctypes.data, info.ctypes.data, tS.ctypes.data)
    k = int(nout[0])
    kb = np.stack([(keys[:k] >> 24) & 255, (keys[:k] >> 16) & 255, (keys[:k] >> 8) & 255, keys[:k] & 255], 1)
    return dict(keys=kb.astype(np.uint8), S=S[:k], fs=fs[:k], sig=sg[:k], info=info, tS=tS)


def emax(cw, frames, model, k0, k1, seed=20261204):
    cw = _c(np.asarray(cw).reshape(-1, 33), np.uint8)
    A, v, lag = anchor_arrays(frames)
    hdr = model.hdr(cw[:, 0])
    best = np.zeros(1)
    arg = np.zeros(1, np.int32)
    _lib.eb_emax(len(cw), cw.ctypes.data, A.ctypes.data, v.ctypes.data, lag.ctypes.data, model.sigL.ctypes.data,
                 model.sigB.ctypes.data, hdr.ctypes.data, int(k0), int(k1), ctypes.c_uint64(seed),
                 best.ctypes.data, arg.ctypes.data)
    return float(best[0]), (int(arg[0]) >> 8, int(arg[0]) & 255)


# ------------------------------------------------------------------ envdec.c (reference)
_ed = ctypes.CDLL(str(ENVDEC))
_ed.envdec_batch.argtypes = [_P, ctypes.c_int, _P, _P, _P, _P]


def envdec(frames):
    fr = _c(np.asarray(frames, np.uint8).reshape(-1, 33), np.uint8)
    n = len(fr)
    meta = np.zeros((n, 8), np.int32)
    bq2 = np.zeros((n, NB), np.int32)
    dep = np.zeros((n, NB), np.int32)
    h = np.zeros((n, NB), np.int32)
    if n:
        _ed.envdec_batch(fr.ctypes.data, n, meta.ctypes.data, bq2.ctypes.data, dep.ctypes.data, h.ctypes.data)
    return dict(status=meta[:, 0], ber=meta[:, 1], env_start=meta[:, 2], env_end=meta[:, 3], cmode=meta[:, 4],
                msb_end=meta[:, 5], clas=meta[:, 6], lcmode=meta[:, 7], bq2=bq2, dep=dep, h=h)


def l_mls(lv, v):
    v = np.asarray(v, np.int64)
    lo = lv & 0xFFFF
    hi = (lv >> 16) & 0xFFFF
    if hi >= 0x8000:
        hi -= 0x10000
    return ((lo*v) >> 15) + 2*v*hi


def envdec_energies(bq2):
    bq1 = np.cumsum(bq2, axis=-1) + BQ0
    return (l_mls(L_QINT, bq1.astype(np.int16).astype(np.int64)).astype(np.float64)/16384.0).astype(np.float32)
