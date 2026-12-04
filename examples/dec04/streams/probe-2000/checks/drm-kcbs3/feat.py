"""Own log-mel feature for DRM vs stream comparison (independent implementation)."""
import numpy as np

SR = 16000
HOP = 160          # 10 ms -> 100 frames/s
WIN = 320          # 20 ms Hann (fits inside one 40 ms good-slot pair)
NFFT = 512
NB = 24
FMIN, FMAX = 80.0, 7000.0


def hz2mel(f):
    return 2595.0 * np.log10(1.0 + np.asarray(f) / 700.0)


def mel2hz(m):
    return 700.0 * (10 ** (np.asarray(m) / 2595.0) - 1.0)


def melbank(nb=NB, fmin=FMIN, fmax=FMAX, sr=SR, nfft=NFFT):
    edges = mel2hz(np.linspace(hz2mel(fmin), hz2mel(fmax), nb + 2))
    f = np.arange(nfft // 2 + 1) * sr / nfft
    fb = np.zeros((nb, len(f)), np.float32)
    for i in range(nb):
        lo, c, hi = edges[i], edges[i + 1], edges[i + 2]
        up = (f - lo) / (c - lo)
        dn = (hi - f) / (hi - c)
        fb[i] = np.clip(np.minimum(up, dn), 0, None)
    fb /= fb.sum(1, keepdims=True)
    return fb, edges


def logmel(x, hop=HOP, chunk=20000):
    """x: float32 mono at SR. Frame j covers samples [j*hop, j*hop+WIN). Returns [nframes, NB] log10 energies."""
    x = np.asarray(x, np.float32)
    fb, _ = melbank()
    win = np.hanning(WIN).astype(np.float32)
    xp = np.concatenate([x, np.zeros(WIN, np.float32)])
    nfr = 1 + (len(x) - 1) // hop
    out = np.empty((nfr, NB), np.float32)
    for s in range(0, nfr, chunk):
        e = min(nfr, s + chunk)
        idx = (np.arange(s, e) * hop)[:, None] + np.arange(WIN)[None, :]
        fr = xp[idx] * win
        spec = np.abs(np.fft.rfft(fr, NFFT, axis=1)) ** 2
        out[s:e] = np.log10(spec.astype(np.float32) @ fb.T + 1e-10)
    return out
