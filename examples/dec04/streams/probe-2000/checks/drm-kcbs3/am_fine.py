"""1 ms-resolution AM(6100)-vs-kcbs3 lags for AM windows that matched in am_check.json (side check of step sizes)."""
import sys, json, csv, subprocess, threading, datetime as dt, numpy as np, soundfile as sf, scipy.fft as sfft
from scipy.signal import resample_poly
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, melbank, SR, WIN
W = sys.argv[0].rsplit('/', 1)[0] + '/'
PR = '/home/user/kcbs-drm/work/streams/probe-2000/'
P = PR + 'streams/kcbs3/'
H = 16
_, edges = melbank(); B = np.where(edges[1:-1] < 4000)[0]
rows = list(csv.DictReader(open(P + 'segments.csv')))
pdt = np.array([dt.datetime.strptime(r['program_date_time'], '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() for r in rows])
seq = np.array([int(r['seq']) for r in rows])
i0 = int(np.argmax(pdt >= dt.datetime(2026, 12, 4, 21, 58, tzinfo=dt.timezone.utc).timestamp()))
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'mpegts', '-i', 'pipe:0', '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', 'pipe:1'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
def feed():
    for s in seq[i0:]:
        p.stdin.write(open(P + 'index%d.ts' % s, 'rb').read())
    p.stdin.close()
th = threading.Thread(target=feed); th.start(); raw = p.stdout.read(); p.wait(); th.join()
xs = np.frombuffer(raw, np.float32).copy(); del raw
tS = float(pdt[i0])


def xcorr(X, Ss):
    n = X.shape[0]; Ns = Ss.shape[0]; NF = sfft.next_fast_len(Ns + n)
    U = X - X.mean(0); nb = np.sqrt((U * U).sum(0)); ones = np.zeros(NF); ones[:n] = 1
    Sh = sfft.rfft(Ss, NF, axis=0); S2h = sfft.rfft(Ss ** 2, NF, axis=0)
    Uh = np.conj(sfft.rfft(U, NF, axis=0)); Mh = np.conj(sfft.rfft(ones))[:, None]
    kk = Ns - n + 1
    num = sfft.irfft(Uh * Sh, NF, axis=0)[:kk]; sm = sfft.irfft(Mh * Sh, NF, axis=0)[:kk]; sq = sfft.irfft(Mh * S2h, NF, axis=0)[:kk]
    var = np.maximum(sq / n - (sm / n) ** 2, 1e-9)
    return (num / (nb[None, :] * np.sqrt(n * var))).mean(1)


am = json.load(open(W + 'am_check.json'))['rows']
out = []
cache = {}
for row in sorted(am, key=lambda x: x['utc_start']):
    if row['r'] < 0.5 or not any(abs(row['L'] - c) < 0.05 for c in (56.34, 55.80, 55.925)):
        continue
    f = row['file']
    if f not in cache:
        rc = json.load(open(PR + 'iq/' + f + '.wav.json')); a = rc['first_timestamp_sample_and_unix_ns']
        x, _ = sf.read(PR + 'amwav/' + f + '.wav', dtype='float32')
        cache = {f: (a[1] / 1e9 - a[0] / rc['sample_rate_hz'], resample_poly(x - x.mean(), 4, 3).astype(np.float32))}
    t0, y = cache[f]
    s0 = int(round((row['utc_start'] - t0) * SR / H)) * H; n = 10000
    X = logmel(y[s0:s0 + n * H + WIN], hop=H)[:n][:, B].astype(np.float64)
    tw = t0 + s0 / SR
    ss = int(round((tw + row['L'] - 0.15 - tS) * SR))
    Sx = logmel(xs[ss:ss + (n + 300) * H + WIN], hop=H)[:n + 300][:, B].astype(np.float64)
    r = xcorr(X, Sx); Lg = tS + ss / SR - tw + np.arange(len(r)) / 1000
    k = int(np.argmax(r)); off = 0.0
    if 0 < k < len(r) - 1:
        a_, b_, c_ = r[k - 1], r[k], r[k + 1]; den = a_ - 2 * b_ + c_; off = 0.5 * (a_ - c_) / den if den else 0.0
    out.append(dict(rx=row['rx'], file=f, utc_start=tw, L10=row['L'], L_fine=round(float(Lg[k] + off / 1000), 4), r=round(float(r[k]), 4)))
    print(out[-1]['rx'], dt.datetime.utcfromtimestamp(tw).strftime('%H:%M:%S'), row['L'], out[-1]['L_fine'], out[-1]['r'], flush=True)
json.dump(out, open(sys.argv[1], 'w'), indent=0)
