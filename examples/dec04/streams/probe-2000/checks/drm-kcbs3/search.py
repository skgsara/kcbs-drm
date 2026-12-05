"""Blind masked log-mel correlation search DRM windows vs kcbs3 stream, L in [-300, 300] s,
plus permutation (random large circular shift) null and optional local time reversal of the stream.
Own implementation. Usage: search.py OUTPREFIX MASK(good|active) REVERSE(0|1) NDRAWS"""
import sys, json, time, datetime as dt, numpy as np, scipy.fft as sfft

W = sys.argv[0].rsplit('/', 1)[0] + '/'
OUT, MASK, REV, ND = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
SEGS = ['jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z']
FPS = 100.0
LMAX = 300.0
BL = 10  # block length (frames) for null bookkeeping
CLAIMS = [175.0, 176.73, 176.89]

st = np.load(W + 'stream_feat.npz')
S = st['F'].astype(np.float32)
tS0 = float(st['t0'])
N = S.shape[0]
S = (S - S.mean(0)) / S.std(0)
if REV:
    # time-reverse the stream locally: frames from 21:56:00 UTC to the end of the recording
    r0 = int(np.ceil((dt.datetime(2026, 12, 4, 21, 56, tzinfo=dt.timezone.utc).timestamp() - tS0) * FPS))
    S[r0:] = S[r0:][::-1].copy()


def smooth5(n):
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0:
                m //= p
        if m == 1 and n % BL == 0:
            return n
        n += 1


NF = smooth5(N + 4000)
Sp = np.zeros((NF, S.shape[1]), np.float32); Sp[:N] = S
Sh = sfft.rfft(Sp, axis=0)
S2h = sfft.rfft(Sp * Sp, axis=0)
del Sp
NBLK = NF // BL
print('N', N, 'NF', NF, flush=True)


def cluster(lags, tol=0.1):
    """largest number of lags inside an interval of width 2*tol; returns (count, centre)."""
    x = np.sort(np.asarray(lags)); best, c = 0, np.nan; j = 0
    for i in range(len(x)):
        while x[i] - x[j] > 2 * tol + 1e-9:
            j += 1
        if i - j + 1 > best:
            best, c = i - j + 1, 0.5 * (x[i] + x[j])
    return best, c


wins = []
for seg in SEGS:
    d = np.load(W + 'drm_' + seg + '.npz')
    F, m_all, g, t0 = d['F'], d['mask' if MASK == 'good' else 'mask_active'], d['good'], float(d['t0'])
    for wl in (19.2, 10.0):
        nfr = int(round(wl * FPS)); nsl = int(round(wl / 0.02))
        for w in range(len(g) // nsl):
            gf = g[w * nsl:(w + 1) * nsl].mean()
            if gf < 0.2:
                continue
            a = w * nfr
            wins.append(dict(seg=seg, rx=seg.split('-')[0], wl=wl, w=w, a=a, t0=t0, gf=float(gf), F=F[a:a + nfr], m=m_all[a:a + nfr]))
print('windows', len(wins), flush=True)

res = []; blk = []
tt = time.time()
for i, wd in enumerate(wins):
    X, m = wd['F'], wd['m'].astype(np.float32)
    n = len(m); M = m.sum()
    mu = (X * m[:, None]).sum(0) / M
    U = (X - mu) * m[:, None]
    nb = np.sqrt((U * U).sum(0))
    Up = np.zeros((NF, X.shape[1]), np.float32); Up[:n] = U
    mp = np.zeros(NF, np.float32); mp[:n] = m
    Uh = np.conj(sfft.rfft(Up, axis=0)); del Up
    Mh = np.conj(sfft.rfft(mp))[:, None]
    num = sfft.irfft(Uh * Sh, NF, axis=0)
    sm = sfft.irfft(Mh * Sh, NF, axis=0)
    sq = sfft.irfft(Mh * S2h, NF, axis=0)
    var = sq / M - (sm / M) ** 2
    ok = var > 1e-3
    rb = np.where(ok, num / (nb[None, :] * np.sqrt(M * np.maximum(var, 1e-3))), 0.0)
    r = rb.mean(1).astype(np.float32)
    del num, sm, sq, var, rb, ok
    # offsets k: stream frame k aligned to DRM frame a -> L = tS0 + k/FPS - (t0 + a/FPS)
    base = (wd['t0'] + wd['a'] / FPS - tS0) * FPS
    klo = int(np.ceil(base - LMAX * FPS)); khi = int(np.floor(base + LMAX * FPS))
    assert klo >= 0 and khi + n <= N, (klo, khi, n, N)
    seg_r = r[klo:khi + 1]
    kb = int(np.argmax(seg_r)); Lk = (klo + np.arange(len(seg_r)) - base) / FPS
    Lbest = float(Lk[kb]); rbest = float(seg_r[kb])
    far = np.abs(Lk - Lbest) > 1.0
    r2 = float(seg_r[far].max())
    med = float(np.median(seg_r)); mad = float(np.median(np.abs(seg_r - med))) * 1.4826
    rc = {}
    for c in CLAIMS:
        sel = np.abs(Lk - c) <= 0.02
        rc[str(c)] = [float(seg_r[sel].max()), float(Lk[sel][np.argmax(seg_r[sel])])]
    utc = wd['t0'] + wd['a'] / FPS
    res.append(dict(rx=wd['rx'], seg=wd['seg'], wl=wd['wl'], w=wd['w'], utc_start=dt.datetime.utcfromtimestamp(utc).strftime('%H:%M:%S.%f')[:-3],
                    utc_unix=utc, good_frac=round(wd['gf'], 3), mask_frames=int(M), L_best=round(Lbest, 3), r_best=round(rbest, 4),
                    r_second_far=round(r2, 4), z_robust=round((rbest - med) / mad, 2), r_at_claims=rc))
    blk.append(dict(bmax=r.reshape(NBLK, BL).max(1), barg=r.reshape(NBLK, BL).argmax(1).astype(np.uint8), klo=klo, khi=khi, base=base))
    if i % 20 == 0:
        print(i, res[-1]['rx'], res[-1]['wl'], res[-1]['w'], res[-1]['L_best'], res[-1]['r_best'], '%.0fs' % (time.time() - tt), flush=True)
    del r

# observed cluster statistics
groups = {}
for wl in (19.2, 10.0):
    for g_ in ('jl1edu', 'edo', 'pooled'):
        idx = [i for i, x in enumerate(res) if x['wl'] == wl and (g_ == 'pooled' or x['rx'] == g_)]
        groups['%s_%s' % (g_, wl)] = idx
obs = {k: cluster([res[i]['L_best'] for i in v]) for k, v in groups.items()}
print('observed clusters', obs, flush=True)

# permutation null: same random circular shift of the stream for all windows of a draw
rng = np.random.default_rng(20261204)
shifts = rng.integers(60000, 300001, ND) * rng.choice([-1, 1], ND)
nullL = np.zeros((ND, len(res))); nullR = np.zeros((ND, len(res)))
for di, s in enumerate(shifts):
    for i, b in enumerate(blk):
        k0, k1 = b['klo'] + s, b['khi'] + s
        bi = np.arange(k0 // BL, k1 // BL + 1) % NBLK
        v = b['bmax'][bi]; j = int(np.argmax(v))
        k = bi[j] * BL + int(b['barg'][bi[j]])
        # lag relative to the shifted search centre (circular distance from k0)
        dk = (k - k0) % NF
        nullL[di, i] = (b['klo'] + dk - b['base']) / FPS
        nullR[di, i] = v[j]
nullC = {k: np.array([cluster(nullL[di, v])[0] for di in range(ND)]) for k, v in groups.items()}
summ = {}
for k in groups:
    nc = nullC[k]
    summ[k] = dict(n_windows=len(groups[k]), obs_cluster=obs[k][0], obs_centre=round(float(obs[k][1]), 3),
                   null_p95=float(np.percentile(nc, 95)), null_p99=float(np.percentile(nc, 99)), null_max=int(nc.max()),
                   null_mean=float(nc.mean()), p_value=float((1 + (nc >= obs[k][0]).sum()) / (1 + ND)),
                   null_hist=np.bincount(nc).tolist())
for i, x in enumerate(res):
    x['p_peak_vs_shift_null'] = float((1 + (nullR[:, i] >= x['r_best']).sum()) / (1 + ND))
json.dump(dict(mask=MASK, reverse=REV, ndraws=ND, stream_t0=tS0, windows=res, cluster_summary=summ,
               shifts_s=(shifts / FPS).tolist()), open(OUT + '.json', 'w'), indent=1)
np.savez_compressed(OUT + '_null.npz', nullL=nullL.astype(np.float32), nullR=nullR.astype(np.float32), shifts=shifts)
print(json.dumps(summ, indent=1))
print('done %.0fs' % (time.time() - tt))
