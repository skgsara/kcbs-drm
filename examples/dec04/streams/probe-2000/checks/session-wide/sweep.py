"""Session-wide sweep: every DRM window (19.2 s from keyed.wav sample 0, >= 20% good slots) against a whole stream,
masked log-mel correlation (method of ../drm-kcbs3/search.py, made non-circular). For each window: the best lag over
all lags the stream covers, and r_live = the best r for L in [172, 180] s (the near-live band where the DRM matched
KCBS-3 at 174.5-176.9 s). Null for r_live: the best r in 8 s lag bands at 400 random positions at least 600 s from
the live band. Usage: sweep.py STREAM OUT.json"""
import sys, glob, json, datetime as dt, numpy as np, scipy.fft as sfft
W = sys.argv[0].rsplit('/', 1)[0] + '/'
STREAM, OUT = sys.argv[1], sys.argv[2]
FPS, NSL, NFR = 100.0, 960, 1920
LIVE = (172.0, 180.0)
st = np.load(W + 'stream_%s.npz' % STREAM)
S = st['F'].astype(np.float32); tS0 = float(st['t0']); N = len(S)
S = (S - S.mean(0)) / S.std(0)
def good_n(n):
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0: m //= p
        if m == 1: return n
        n += 1
NF = good_n(N + NFR)
Sp = np.zeros((NF, S.shape[1]), np.float32); Sp[:N] = S
Sh = sfft.rfft(Sp, axis=0); S2h = sfft.rfft(Sp * Sp, axis=0); del Sp
rng = np.random.default_rng(4)
res = []
for f in sorted(glob.glob(W + 'drm_*.npz')):
    d = np.load(f); seg = f.split('drm_')[1][:-4]
    F, m_all, g, t0 = d['F'], d['mask'], d['good'], float(d['t0'])
    for w in range(len(g) // NSL):
        gf = float(g[w * NSL:(w + 1) * NSL].mean())
        if gf < 0.2: continue
        a = w * NFR; X = F[a:a + NFR]; m = m_all[a:a + NFR].astype(np.float32)
        if len(X) < NFR: continue
        M = m.sum(); mu = (X * m[:, None]).sum(0) / M; U = (X - mu) * m[:, None]
        nb = np.sqrt((U * U).sum(0))
        Up = np.zeros((NF, X.shape[1]), np.float32); Up[:NFR] = U
        mp = np.zeros(NF, np.float32); mp[:NFR] = m
        Uh = np.conj(sfft.rfft(Up, axis=0)); Mh = np.conj(sfft.rfft(mp))[:, None]; del Up
        num = sfft.irfft(Uh * Sh, NF, axis=0); sm = sfft.irfft(Mh * Sh, NF, axis=0); sq = sfft.irfft(Mh * S2h, NF, axis=0)
        var = sq / M - (sm / M) ** 2; ok = var > 1e-3
        r = np.where(ok, num / (nb[None, :] * np.sqrt(M * np.maximum(var, 1e-3))), 0.0).mean(1)
        del num, sm, sq, var, ok
        r = r[:N - NFR + 1]                      # non-circular: stream offset k in [0, N - NFR]
        base = (t0 + a / FPS - tS0) * FPS        # L = (k - base) / FPS
        L = (np.arange(len(r)) - base) / FPS
        kb = int(np.argmax(r))
        live = (L >= LIVE[0]) & (L <= LIVE[1])
        rec = dict(seg=seg, rx=seg.split('-')[0], w=w, utc=dt.datetime.fromtimestamp(t0 + a / FPS, dt.timezone.utc).strftime('%H:%M:%S'),
                   good_frac=round(gf, 3), L_best=round(float(L[kb]), 2), r_best=round(float(r[kb]), 3), lag_range=[round(float(L[0])), round(float(L[-1]))])
        if live.any():
            jl = np.where(live)[0]; j = jl[np.argmax(r[jl])]
            rec.update(L_live=round(float(L[j]), 2), r_live=round(float(r[j]), 3))
            far = np.where(np.abs(L - 176.0) >= 600)[0]
            width = int(8 * FPS)
            if len(far) > width:
                starts = rng.choice(far[:-width], 400)
                nullv = np.array([r[s:s + width].max() for s in starts])
                rec.update(p_live=round(float((1 + (nullv >= rec['r_live']).sum()) / 401), 4),
                           null_live_p99=round(float(np.percentile(nullv, 99)), 3))
        res.append(rec)
        print(json.dumps(rec), flush=True)
json.dump(dict(stream=STREAM, stream_t0=tS0, windows=res), open(OUT, 'w'), indent=1)
