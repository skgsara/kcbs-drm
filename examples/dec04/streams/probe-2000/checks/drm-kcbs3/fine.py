"""Fine (1 ms hop) log-mel masked correlation around the candidate lags, per matching window and on a
common UTC grid for both receivers. Usage: fine.py OUTJSON"""
import sys, json, csv, subprocess, threading, datetime as dt, numpy as np, soundfile as sf, scipy.fft as sfft
from scipy.signal import resample_poly
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, SR, WIN

W = sys.argv[0].rsplit('/', 1)[0] + '/'
OUT = sys.argv[1]
K = '/home/user/kcbs-drm/work/streams/probe-2000/keyed/'
P = '/home/user/kcbs-drm/work/streams/probe-2000/streams/kcbs3/'
SEGS = ['jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z']
H = 16  # 1 ms hop at 16 kHz
CAND = [175.304, 174.544, 175.024, 176.744, 176.904]
CLAIM = [175.0, 176.73, 176.89]
SEARCH = 0.5

# --- stream excerpt: one consecutive run from the first segment with PDT >= 21:58:00 UTC, placed at its PDT
rows = list(csv.DictReader(open(P + 'segments.csv')))
pdt = np.array([dt.datetime.strptime(r['program_date_time'], '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() for r in rows])
seq = np.array([int(r['seq']) for r in rows])
i0 = int(np.argmax(pdt >= dt.datetime(2026, 12, 4, 21, 58, tzinfo=dt.timezone.utc).timestamp()))
assert np.all(np.diff(seq[i0:]) == 1)
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'mpegts', '-i', 'pipe:0', '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', 'pipe:1'],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
def feed():
    for s in seq[i0:]:
        p.stdin.write(open(P + 'index%d.ts' % s, 'rb').read())
    p.stdin.close()
th = threading.Thread(target=feed); th.start(); raw = p.stdout.read(); p.wait(); th.join()
xs = np.frombuffer(raw, np.float32).copy(); del raw
tS = float(pdt[i0])
print('stream excerpt from', dt.datetime.utcfromtimestamp(tS), len(xs) / SR, 's', flush=True)

# --- DRM audio
drm = {}
for seg in SEGS:
    d = np.load(W + 'drm_' + seg + '.npz')
    x, _ = sf.read(K + seg + '/keyed.wav', dtype='float32')
    drm[seg.split('-')[0]] = dict(y=resample_poly(x, 1, 2).astype(np.float32), g=d['good'], t0=float(d['t0']))
    del x


def drm_win(rx, ts, wl):
    """features + good mask for DRM receiver rx over UTC [ts, ts+wl) at 1 ms hop (ts snapped to a 1 ms sample grid)"""
    D = drm[rx]
    s0 = int(round((ts - D['t0']) * SR / H)) * H
    n = int(round(wl * 1000))
    seg = D['y'][s0:s0 + n * H + WIN]
    if s0 < 0 or len(seg) < n * H + WIN:
        return None
    F = logmel(seg, hop=H)[:n]
    st = s0 + np.arange(n) * H
    lo = (st * 2) // 640; hi = ((st + WIN - 1) * 2) // 640
    gp = np.concatenate([D['g'], [False]]); L = len(D['g'])
    m = gp[np.minimum(lo, L)] & gp[np.minimum(hi, L)]
    gf = D['g'][s0 * 2 // 640:(s0 + n * H) * 2 // 640].mean()
    return F, m, D['t0'] + s0 / SR, gf


def stream_feat(t_start, n):
    s0 = int(round((t_start - tS) * SR))
    seg = xs[s0:s0 + n * H + WIN]
    return logmel(seg, hop=H)[:n], tS + s0 / SR


def masked_xcorr(X, m, S):
    """mean over bands of masked Pearson r between X (n x B, mask m) and S[k:k+n] for k = 0..len(S)-n"""
    n = len(m); Ns = S.shape[0]; NF = sfft.next_fast_len(Ns + n)
    m = m.astype(np.float64); M = m.sum()
    mu = (X * m[:, None]).sum(0) / M
    U = (X - mu) * m[:, None]; nb = np.sqrt((U * U).sum(0))
    Sh = sfft.rfft(S.astype(np.float64), NF, axis=0); S2h = sfft.rfft(S.astype(np.float64) ** 2, NF, axis=0)
    Uh = np.conj(sfft.rfft(U, NF, axis=0)); Mh = np.conj(sfft.rfft(m, NF))[:, None]
    kk = Ns - n + 1
    num = sfft.irfft(Uh * Sh, NF, axis=0)[:kk]
    sm = sfft.irfft(Mh * Sh, NF, axis=0)[:kk]; sq = sfft.irfft(Mh * S2h, NF, axis=0)[:kk]
    var = np.maximum(sq / M - (sm / M) ** 2, 1e-9)
    return (num / (nb[None, :] * np.sqrt(M * var))).mean(1)


def fine(rx, ts, wl, Lc):
    r = drm_win(rx, ts, wl)
    if r is None:
        return None
    X, m, tw, gf = r
    if m.sum() < 50:
        return None
    n = len(m); ns = n + int(2 * SEARCH * 1000)
    S, ts0 = stream_feat(tw + Lc - SEARCH, ns)
    rr = masked_xcorr(X, m, S)
    Lg = ts0 - tw + np.arange(len(rr)) / 1000.0
    k = int(np.argmax(rr))
    off = 0.0
    if 0 < k < len(rr) - 1:
        a, b, c = rr[k - 1], rr[k], rr[k + 1]
        den = a - 2 * b + c
        off = 0.5 * (a - c) / den if den != 0 else 0.0
    half = Lg[rr >= rr[k] - 0.5 * (rr[k] - np.median(rr))]
    out = dict(rx=rx, utc_start=dt.datetime.utcfromtimestamp(tw).strftime('%H:%M:%S.%f')[:-3], utc_unix=tw, wl=wl, good_frac=round(float(gf), 3),
               mask_frames_1ms=int(m.sum()), L_peak_1ms=round(float(Lg[k]), 4), L_peak_interp=round(float(Lg[k] + off / 1000), 4),
               r_peak=round(float(rr[k]), 4), r_median_pm0p5s=round(float(np.median(rr)), 4),
               halfheight_span=[round(float(half.min()), 3), round(float(half.max()), 3)])
    for c in CLAIM + CAND:
        j = int(np.argmin(np.abs(Lg - c)))
        if abs(Lg[j] - c) < 0.0015:
            out['r_at_%.3f' % c] = round(float(rr[j]), 4)
    return out


res = json.load(open(W + 'res_good.json'))
per_window = []
for x in sorted(res['windows'], key=lambda x: x['utc_unix']):
    c = [cc for cc in CAND if abs(x['L_best'] - cc) <= 0.1]
    if not c:
        continue
    f = fine(x['rx'], x['utc_unix'], x['wl'], c[0])
    if f:
        f.update(w=x['w'], cand=c[0], L_best_10ms=x['L_best'])
        per_window.append(f)
        print('win', f['rx'], f['wl'], f['w'], f['utc_start'], 'cand', c[0], 'fine', f['L_peak_1ms'], f['L_peak_interp'], f['r_peak'], flush=True)

# common UTC grid in the overlap of both receivers, 10 s windows; search around each candidate, keep the best
common = []
t_ov0 = max(drm['jl1edu']['t0'], drm['edo']['t0']); t_ov1 = min(drm['jl1edu']['t0'] + len(drm['jl1edu']['g']) * 0.02, drm['edo']['t0'] + len(drm['edo']['g']) * 0.02)
t = np.ceil(t_ov0 / 10) * 10
while t + 10 <= t_ov1:
    row = dict(utc_start=dt.datetime.utcfromtimestamp(t).strftime('%H:%M:%S'))
    for rx in ('jl1edu', 'edo'):
        best = None
        for Lc in (175.024, 176.744):
            f = fine(rx, t, 10.0, Lc)
            if f and (best is None or f['r_peak'] > best['r_peak']):
                best = f
        if best:
            row[rx] = dict(gf=best['good_frac'], L=best['L_peak_interp'], r=best['r_peak'], M=best['mask_frames_1ms'])
    common.append(row)
    print('common', row, flush=True)
    t += 10
json.dump(dict(per_window=per_window, common_grid=common, stream_excerpt_t0=tS), open(OUT, 'w'), indent=1)
