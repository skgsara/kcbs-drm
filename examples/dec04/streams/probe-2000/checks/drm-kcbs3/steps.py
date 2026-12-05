"""Sliding-window lag track (restricted lag range) to locate lag steps; all four DRM segments that cover 21:49-22:30.
Usage: steps.py OUTJSON WL STEP LMIN LMAX"""
import sys, json, datetime as dt, numpy as np, scipy.fft as sfft
W = sys.argv[0].rsplit('/', 1)[0] + '/'
OUT, WL, STEP, LMIN, LMAX = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
FPS = 100.0
EPOCHS = [175.304, 174.544, 175.024, 176.744, 176.904]
SEGS = ['edo-6140-20261204T214752Z', 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z', 'jl1edu-6140-20261204T222105Z']
st = np.load(W + 'stream_feat.npz'); S = st['F'].astype(np.float64); tS0 = float(st['t0'])
S = (S - S.mean(0)) / S.std(0)


def masked_xcorr(X, m, Ss):
    n = len(m); Ns = Ss.shape[0]; NF = sfft.next_fast_len(Ns + n)
    m = m.astype(np.float64); M = m.sum()
    mu = (X * m[:, None]).sum(0) / M; U = (X - mu) * m[:, None]; nb = np.sqrt((U * U).sum(0))
    Sh = sfft.rfft(Ss, NF, axis=0); S2h = sfft.rfft(Ss ** 2, NF, axis=0)
    Uh = np.conj(sfft.rfft(U, NF, axis=0)); Mh = np.conj(sfft.rfft(m, NF))[:, None]
    kk = Ns - n + 1
    num = sfft.irfft(Uh * Sh, NF, axis=0)[:kk]; sm = sfft.irfft(Mh * Sh, NF, axis=0)[:kk]; sq = sfft.irfft(Mh * S2h, NF, axis=0)[:kk]
    var = np.maximum(sq / M - (sm / M) ** 2, 1e-9)
    return (num / (nb[None, :] * np.sqrt(M * var))).mean(1)


rows = []
for seg in SEGS:
    d = np.load(W + 'drm_' + seg + '.npz'); F = d['F'].astype(np.float64); m_all = d['mask']; t0 = float(d['t0'])
    n = int(round(WL * FPS)); step = int(round(STEP * FPS))
    for a in range(0, len(m_all) - n, step):
        m = m_all[a:a + n]
        if m.sum() < 60:
            continue
        base = (t0 + a / FPS - tS0) * FPS
        k0 = int(np.ceil(base + LMIN * FPS)); k1 = int(np.floor(base + LMAX * FPS))
        if k0 < 0 or k1 + n > len(S):
            continue
        r = masked_xcorr(F[a:a + n], m, S[k0:k1 + n])
        Lg = (k0 + np.arange(len(r)) - base) / FPS
        k = int(np.argmax(r))
        row = dict(rx=seg.split('-')[0], seg=seg, utc_mid=t0 + (a + n / 2) / FPS, M=int(m.sum()), L=round(float(Lg[k]), 3), r=round(float(r[k]), 4))
        for e in EPOCHS:
            j = int(np.argmin(np.abs(Lg - e)));
            row['r%.3f' % e] = round(float(r[max(0, j - 1):j + 2].max()), 4)
        rows.append(row)
json.dump(dict(WL=WL, STEP=STEP, LMIN=LMIN, LMAX=LMAX, rows=rows), open(OUT, 'w'))
print(len(rows))
