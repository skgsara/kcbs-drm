"""Side check: 6100 kHz AM envelope vs kcbs3, blind L in [-300, 300] s, 10 s windows every 5 s, own log-mel (bands < 4 kHz)."""
import sys, json, datetime as dt, numpy as np, soundfile as sf, scipy.fft as sfft
from scipy.signal import resample_poly
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, melbank, SR
W = sys.argv[0].rsplit('/', 1)[0] + '/'
PR = '/home/user/kcbs-drm/work/streams/probe-2000/'
OUT = sys.argv[1]; FILES = sys.argv[2:]
FPS = 100.0
_, edges = melbank(); centres = edges[1:-1]; B = np.where(centres < 4000)[0]
st = np.load(W + 'stream_feat.npz'); S = st['F'].astype(np.float64)[:, B]; tS0 = float(st['t0'])
S = (S - S.mean(0)) / S.std(0)


def xcorr(X, Ss):
    n = X.shape[0]; Ns = Ss.shape[0]; NF = sfft.next_fast_len(Ns + n)
    U = X - X.mean(0); nb = np.sqrt((U * U).sum(0))
    ones = np.zeros(NF); ones[:n] = 1
    Sh = sfft.rfft(Ss, NF, axis=0); S2h = sfft.rfft(Ss ** 2, NF, axis=0)
    Uh = np.conj(sfft.rfft(U, NF, axis=0)); Mh = np.conj(sfft.rfft(ones))[:, None]
    kk = Ns - n + 1
    num = sfft.irfft(Uh * Sh, NF, axis=0)[:kk]; sm = sfft.irfft(Mh * Sh, NF, axis=0)[:kk]; sq = sfft.irfft(Mh * S2h, NF, axis=0)[:kk]
    var = np.maximum(sq / n - (sm / n) ** 2, 1e-9)
    return (num / (nb[None, :] * np.sqrt(n * var))).mean(1)


rows = []
for name in FILES:
    rc = json.load(open(PR + 'iq/' + name + '.wav.json'))
    a = rc['first_timestamp_sample_and_unix_ns']
    t0 = a[1] / 1e9 - a[0] / rc['sample_rate_hz']
    x, sr = sf.read(PR + 'amwav/' + name + '.wav', dtype='float32')
    assert sr == 12000
    y = resample_poly(x - x.mean(), 4, 3).astype(np.float32)
    F = logmel(y)[:, B].astype(np.float64)
    n = 1000
    for s in range(0, F.shape[0] - n, 500):
        base = (t0 + s / FPS - tS0) * FPS
        k0 = int(np.ceil(base - 300 * FPS)); k1 = int(np.floor(base + 300 * FPS))
        if k0 < 0 or k1 + n > S.shape[0]:
            continue
        r = xcorr(F[s:s + n], S[k0:k1 + n])
        Lg = (k0 + np.arange(len(r)) - base) / FPS
        k = int(np.argmax(r)); far = np.abs(Lg - Lg[k]) > 1
        rows.append(dict(file=name, rx=name.split('-')[0], utc_start=t0 + s / FPS, L=round(float(Lg[k]), 3), r=round(float(r[k]), 4), r2=round(float(r[far].max()), 4)))
    print(name, 't0', dt.datetime.utcfromtimestamp(t0), 'windows', sum(1 for q in rows if q['file'] == name), flush=True)
json.dump(dict(bands=B.tolist(), rows=rows), open(OUT, 'w'))
