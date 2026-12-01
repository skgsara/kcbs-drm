"""Shared helpers for the TCX20 value study (work/a3h2/tcx20-value).

Imports (read-only) A1's steady-state harness (examples/nov30/byte-sensitivity/steady.py) and the TCX20
probe API (work/a3h/tcx20/probe/tcxprobe.py).  Never writes outside work/a3h2/tcx20-value.
"""
import hashlib
import importlib.util
import json
import sys
import zlib
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
STUDY = SCRIPTS.parent
ROOT = STUDY.parents[2]
RESULTS = STUDY / 'results'
CACHE = STUDY / 'cache'
STREAMS = ROOT / 'work/phase1/streams'
TMP = CACHE / 'tmp'

spec = importlib.util.spec_from_file_location('a1_steady', ROOT / 'examples/nov30/byte-sensitivity/steady.py')
steady = importlib.util.module_from_spec(spec)
spec.loader.exec_module(steady)

sys.path.insert(0, str(ROOT / 'work/a3h/tcx20/probe'))
from tcxprobe import TcxProbe, TcxPool, canonical, is_tcx20  # noqa: E402,F401

KEYED = np.arange(0, 32, 3)
B27 = 1 + KEYED[9]     # frame byte of mask j9 (payload byte 27)
B30 = 1 + KEYED[10]    # frame byte of mask j10 (payload byte 30)
L, RATE = steady.L, steady.RATE
SEED = 20261201
D = 5

TUNING = [('prior', 'wjs-01-happy-country')]
EVAL = [('eval', 'librosa-brahms'), ('eval', 'librosa-fishin'), ('eval', 'librosa-vibeace'),
        ('eval', 'nov27-programme'), ('eval', 'wangjaesan-02-seashore'),
        ('prior', 'wjs-04-merry-laughter'), ('prior', 'wjs-07-wellside'), ('prior', 'wjs-10-return-voyage'),
        ('prior', 'wjs-13-cuckoos')]
A1_SET = ['librosa-brahms', 'librosa-fishin', 'librosa-vibeace', 'nov27-programme', 'wangjaesan-02-seashore']
POOL = dict((n, p) for p, n in TUNING + EVAL)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256(path):
    return sha256_bytes(Path(path).read_bytes())


def jdump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))


def load_stream(name):
    z = np.load(STREAMS / POOL[name] / f'{name}.npz')
    return z['frames'].astype(np.uint8), z['clean_pcm'].astype(np.float32)


def rng_for(*parts):
    return np.random.default_rng([SEED] + [p if isinstance(p, int) else zlib.crc32(str(p).encode()) for p in parts])


def mode_classes(frames):
    m = frames[:, 0]
    return dict(tcx=(m & 0xFC) == 0xFC, hq=(m & 0xFC) == 0xF8, f8=m == 0xF8)


def eligibility(tcx, f8, G):
    """tcx_elig (G,4): >= 5 cycles with role r and role r-1 both TCX20 (r = 1..3); hq_elig (G,4): >= 5 F8 frames."""
    t = tcx[:G * 60].reshape(G, 15, 4)
    h = f8[:G * 60].reshape(G, 15, 4)
    te = np.zeros((G, 4), bool)
    for r in (1, 2, 3):
        te[:, r] = (t[:, :, r] & t[:, :, r - 1]).sum(1) >= 5
    he = h.sum(1) >= 5
    he[:, 0] = False
    return te, he


def perframe(x, ref):
    """Per-20-ms-window pieces of steady.metrics (same windows, bins and active rule as A1)."""
    n = min(len(x), len(ref)) // L * L
    x, ref = x[:n], ref[:n]
    e = x - ref
    X, R, E = x.reshape(-1, L), ref.reshape(-1, L), e.reshape(-1, L)
    fr, fe = (R ** 2).sum(1), (E ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    w = np.hanning(L).astype(np.float32)
    S = 20 * np.log10(np.abs(np.fft.rfft(X * w, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(R * w, axis=1)) + 1)
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    return dict(fe=fe.astype(np.float64), lsd_lo=np.sqrt((S[:, lo] ** 2).mean(1)), lsd_hi=np.sqrt((S[:, hi] ** 2).mean(1)),
                fr=fr.astype(np.float64), active=active)


def eq_map(v, curve, ps):
    """A1's mapping: monotone envelope of the mean calibration curve, linear interpolation, inf beyond the end."""
    yy = np.maximum.accumulate(np.asarray(curve, float))
    v = np.asarray(v, float)
    out = np.interp(v, yy, ps)
    return np.where(v <= yy[-1], out, np.inf)
