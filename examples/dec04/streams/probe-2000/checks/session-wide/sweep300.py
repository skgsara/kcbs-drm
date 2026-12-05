"""Re-check after the review (post hoc): every DRM window (19.2 s from keyed.wav sample 0, >= 20% good slots) against a
whole stream, with sweep.py's masked log-mel correlation. Per window: the best lag over all lags the stream covers, and
  pm300      = the best r for L in [-300, 300] s (PLAN.md's live-relay range), with a null from the best r in 600 s
               lag bands at 400 random positions at least 600 s outside that range;
  b70_78     = the best r for L in [70, 78] s, null from 8 s bands at 400 random positions at least 600 s away;
  b3624_3632 = the same for L in [3624, 3632] s (KCBS-3's 3,554.24 s repeat of the 74.4 s lag).
The near-live band is not recomputed here (see sweep.py). Usage: sweep300.py STREAM OUT.json"""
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
        def band(lo, hi, width_s, nnull=400):
            sel = np.where((L >= lo) & (L <= hi))[0]
            if not len(sel): return None
            j = sel[np.argmax(r[sel])]
            out = dict(L=round(float(L[j]), 2), r=round(float(r[j]), 3))
            width = int(width_s * FPS)
            far = np.where((L < lo - 600) | (L > hi + 600))[0]
            far = far[far + width < len(r)]
            far = far[(L[far + width - 1] < lo - 600) | (L[far] > hi + 600)]
            if len(far) > 0:
                starts = rng.choice(far, nnull)
                nullv = np.array([r[s:s + width].max() for s in starts])
                out.update(p=round(float((1 + (nullv >= out['r']).sum()) / (nnull + 1)), 4),
                           null_p99=round(float(np.percentile(nullv, 99)), 3))
            return out
        rec['pm300'] = band(-300.0, 300.0, 600.0)
        rec['b70_78'] = band(70.0, 78.0, 8.0)
        rec['b3624_3632'] = band(3624.0, 3632.0, 8.0)
        res.append(rec)
        print(json.dumps(rec), flush=True)
json.dump(dict(stream=STREAM, stream_t0=tS0, windows=res), open(OUT, 'w'), indent=1)
