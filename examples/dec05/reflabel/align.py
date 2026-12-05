#!/usr/bin/env python3
"""Per-window lag between a keyed DRM render and a stream reference (development data only).

    python align.py KEYED_DIR REF.wav OUT.json [--lmin 170 --lmax 182 --win 480 --hop 240]

KEYED_DIR is a keyed_listen.py output (keyed.wav at 32 kHz, keyed.192, report.json). REF.wav is a
ref_audio.py output with its .json (t0 on the stream's PDT clock). The DRM slot clock is the
counter clock of the probe checks: slot 0 of counter c starts at T_REF + (c - C_REF) * 1.2 s.

For each window of WIN slots (hop HOP) with at least 20% good slots: masked log-mel correlation
(16 kHz, 10 ms hop, 24 bands, the probe checks' feature) over lags L = PDT - DRM time in
[LMIN, LMAX] s, peak refined by a parabola. Writes per window: start slot, UTC, good fraction,
L, r, and the second-best r outside +-0.3 s of the peak.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'examples/dec04/streams/probe-2000/checks/session-wide'))
from feat import logmel, HOP, WIN  # noqa: E402

C_REF, T_REF = 44000000, 1795934381.232
FPS = 100.0


def good_slots(path):
    w = np.fromfile(path, dtype='<u2')
    i, good = 0, []
    while i < len(w):
        good.append(w[i] == 0x6b21)
        i += 2 + int(w[i + 1])
    return np.array(good)


def drm_features(kd):
    r = json.loads((kd/'report.json').read_text())
    t0 = T_REF + (r['first_counter'] - C_REF) * 1.2
    g = good_slots(kd/'keyed.192')
    x, sr = sf.read(str(kd/'keyed.wav'), dtype='float32')
    assert sr == 32000 and len(x) == 640 * len(g)
    F = logmel(resample_poly(x, 1, 2).astype(np.float32))
    st = np.arange(F.shape[0]) * HOP
    lo, hi = (st * 2) // 640, ((st + WIN - 1) * 2) // 640
    gp = np.concatenate([g, [False]])
    m = gp[np.minimum(lo, len(g))] & gp[np.minimum(hi, len(g))]
    return F, m, g, t0


def ref_features(ref):
    meta = json.loads(Path(str(ref) + '.json').read_text())
    x, sr = sf.read(str(ref), dtype='float32')
    F = logmel(resample_poly(x, 16000, sr).astype(np.float32))
    return F, float(meta['t0'])


def masked_corr(X, m, S, k0, k1):
    """Mean over bands of the masked correlation of X (n, B) with S[k:k+n] for k in [k0, k1)."""
    n = len(X)
    M = m.sum()
    mu = (X * m[:, None]).sum(0) / M
    U = (X - mu) * m[:, None]
    nb = np.sqrt((U * U).sum(0)) + 1e-9
    out = np.full(k1 - k0, -1.0)
    for i, k in enumerate(range(k0, k1)):
        if k < 0 or k + n > len(S):
            continue
        Y = S[k:k + n]
        ym = (Y * m[:, None]).sum(0) / M
        V = (Y - ym) * m[:, None]
        nv = np.sqrt((V * V).sum(0)) + 1e-9
        out[i] = float(((U * V).sum(0) / (nb * nv)).mean())
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('keyed')
    ap.add_argument('ref')
    ap.add_argument('out')
    ap.add_argument('--lmin', type=float, default=170.0)
    ap.add_argument('--lmax', type=float, default=182.0)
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
        r = masked_corr(X, m, S, k0, k1)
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
    Path(a.out).write_text(json.dumps(dict(keyed=a.keyed, ref=a.ref, t0_drm=t0, t0_ref=tS0, windows=res), indent=1) + '\n')


if __name__ == '__main__':
    main()
