"""Direct check of the two receivers' DRM timelines: PCM of slots that are good in both, aligned by the counter-based t0."""
import numpy as np, soundfile as sf, json
K = '/home/user/kcbs-drm/work/streams/probe-2000/keyed/'
W = '/home/user/kcbs-drm/examples/dec04/streams/probe-2000/checks/drm-kcbs3/'
a, b = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'
da, db = np.load(W + 'drm_' + a + '.npz'), np.load(W + 'drm_' + b + '.npz')
off = (float(db['t0']) - float(da['t0'])) / 0.02
print('slot offset edo->jl1edu', off)
off = int(round(off))
xa, _ = sf.read(K + a + '/keyed.wav', dtype='float32'); xb, _ = sf.read(K + b + '/keyed.wav', dtype='float32')
ga, gb = da['good'], db['good']
n = min(len(ga) - off, len(gb))
both = np.where(ga[off:off + n] & gb[:n])[0]
print('slots good in both', len(both))
res = {}
for sh in range(-3, 4):  # slot shifts to test alignment
    cs, ex = [], 0
    for i in both:
        j = i + sh
        if j < 0 or j >= len(gb):
            continue
        A = xa[(i + off) * 640:(i + off + 1) * 640]; B = xb[j * 640:(j + 1) * 640]
        if np.std(A) > 0 and np.std(B) > 0:
            cs.append(np.corrcoef(A, B)[0, 1]); ex += np.array_equal(A, B)
    cs = np.array(cs)
    res[sh] = dict(n=len(cs), median_corr=float(np.median(cs)), frac_corr_gt_0p99=float((cs > 0.99).mean()), identical=int(ex))
    print(sh, res[sh])
# sample-level lag within the matched slots (sh=0): cross-correlate over +-40 samples on concatenated common good slots
A = np.concatenate([xa[(i + off) * 640:(i + off + 1) * 640] for i in both]); B = np.concatenate([xb[i * 640:(i + 1) * 640] for i in both])
lags = range(-40, 41)
c = [np.dot(A[max(0, -l):len(A) - max(0, l)], B[max(0, l):len(B) - max(0, -l)]) for l in lags]
print('best sample lag (32 kHz) within common good slots', list(lags)[int(np.argmax(c))])
json.dump(dict(slot_offset=off, n_both=int(len(both)), by_shift=res), open(W + 'drm_vs_drm.json', 'w'), indent=1)
