#!/usr/bin/env python3
"""align.py (../reflabel/align.py) with the masked correlation computed by FFT, for wide lag ranges.

    python align_fast.py KEYED_DIR REF.wav OUT.json [--lmin 0 --lmax 400 --win 480 --hop 240]

Same features, windows, mask, peak pick, parabolic refinement and output fields as align.py; only the
correlation over lags is computed with FFT sums (numerically equal to align.py's loop up to float
rounding). Lags whose reference span leaves the reference get r = -1, as in align.py.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import fftconvolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'reflabel'))
from align import drm_features, ref_features, FPS  # noqa: E402


def masked_corr_fft(X, m, S, k0, k1):
    """align.masked_corr over k in [k0, k1), via FFT; float64 accumulation."""
    n = len(X)
    out = np.full(k1 - k0, -1.0)
    a0, a1 = max(k0, 0), min(k1, len(S) - n + 1)
    if a1 <= a0:
        return out
    X = X.astype(np.float64)
    m = m.astype(np.float64)
    M = m.sum()
    mu = (X * m[:, None]).sum(0) / M
    U = (X - mu) * m[:, None]
    nb = np.sqrt((U * U).sum(0)) + 1e-9
    Y = S[a0:a1 + n - 1].astype(np.float64)
    # correlation c[k] = sum_t w[t] Y[k+t] for k = 0..len(Y)-n
    def corr(w, Z):
        return fftconvolve(Z, w[::-1, :] if w.ndim == 2 else w[::-1, None], mode='valid', axes=0)
    num = corr(U, Y)                       # sum_t U[t] Y[k+t]   (sum_t U[t] = 0)
    sy = corr(m, Y)                        # sum_t m Y
    syy = corr(m, Y * Y)                   # sum_t m Y^2
    ym = sy / M
    nv2 = syy - 2 * ym * sy + M * ym * ym  # sum_t m (Y - ym)^2, m in {0,1} or weights
    nv = np.sqrt(np.maximum(nv2, 0)) + 1e-9
    r = (num / (nb[None, :] * nv)).mean(1)
    out[a0 - k0:a1 - k0] = r
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('keyed')
    ap.add_argument('ref')
    ap.add_argument('out')
    ap.add_argument('--lmin', type=float, default=0.0)
    ap.add_argument('--lmax', type=float, default=400.0)
    ap.add_argument('--win', type=int, default=480)
    ap.add_argument('--hop', type=int, default=240)
    a = ap.parse_args()
    F, m_all, g, t0 = drm_features(Path(a.keyed))
    S, tS0 = ref_features(a.ref)
    res = []
    nfr = a.win * 2
    for s0 in range(0, len(g) - a.win + 1, a.hop):
        gf = float(g[s0:s0 + a.win].mean())
        if gf < 0.2:
            continue
        f0 = s0 * 2
        X, m = F[f0:f0 + nfr], m_all[f0:f0 + nfr].astype(np.float32)
        if len(X) < nfr or m.sum() < 50:
            continue
        base = (t0 + f0 / FPS - tS0) * FPS
        k0, k1 = int(np.floor(base + a.lmin * FPS)), int(np.ceil(base + a.lmax * FPS)) + 1
        r = masked_corr_fft(X, m, S, k0, k1)
        j = int(np.argmax(r))
        dj = 0.0
        if 0 < j < len(r) - 1:
            y0, y1, y2 = r[j - 1], r[j], r[j + 1]
            den = y0 - 2 * y1 + y2
            dj = 0.5 * (y0 - y2) / den if den < 0 else 0.0
        L = (k0 + j + dj - base) / FPS
        far = np.abs(np.arange(len(r)) - j) > 30
        r2 = float(r[far].max()) if far.any() else -1.0
        res.append(dict(slot0=s0, utc=dt.datetime.fromtimestamp(t0 + s0 * 0.02, dt.timezone.utc).strftime('%H:%M:%S'),
                        good_frac=round(gf, 3), L=round(float(L), 4), r=round(float(r[j]), 4), r2=round(r2, 4)))
        print(json.dumps(res[-1]), flush=True)
    Path(a.out).write_text(json.dumps(dict(keyed=a.keyed, ref=a.ref, t0_drm=t0, t0_ref=tS0, lmin=a.lmin, lmax=a.lmax,
                                           windows=res), indent=1) + '\n')


if __name__ == '__main__':
    main()
