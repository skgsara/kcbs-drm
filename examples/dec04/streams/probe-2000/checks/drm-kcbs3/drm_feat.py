"""DRM keyed.wav -> 16 kHz -> log-mel at 100 fps, plus per-frame good mask from keyed.192."""
import json, sys, numpy as np, soundfile as sf
from scipy.signal import resample_poly
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, SR, HOP, WIN

K = '/home/user/kcbs-drm/work/streams/probe-2000/keyed/'
C_REF, T_REF = 44000000, 1795934381.232


def slots(path):
    w = np.fromfile(path, dtype='<u2')
    i = 0; good = []
    while i < len(w):
        good.append(w[i] == 0x6b21); i += 2 + int(w[i + 1])
    return np.array(good)


for seg in sys.argv[2:]:
    r = json.load(open(K + seg + '/report.json'))
    t0 = T_REF + (r['first_counter'] - C_REF) * 1.2
    g = slots(K + seg + '/keyed.192')
    x, sr = sf.read(K + seg + '/keyed.wav', dtype='float32')
    assert sr == 32000 and len(x) == 640 * len(g)
    y = resample_poly(x, 1, 2).astype(np.float32)
    F = logmel(y)
    n = F.shape[0]
    st = np.arange(n) * HOP  # first sample (16 kHz) of frame j
    lo = (st * 2) // 640               # slot of first sample (32 kHz slots of 640 samples)
    hi = ((st + WIN - 1) * 2) // 640   # slot of last sample
    gp = np.concatenate([g, [False]])  # beyond end = bad
    m = gp[np.minimum(lo, len(g))] & gp[np.minimum(hi, len(g))]
    # (a 20 ms window spans at most 2 slots)
    # 'active' variant: slot good or within 2 slots of a good slot (role-1 fill between good pairs)
    gi = g.astype(int); act = np.convolve(gi, np.ones(5, int), 'same') > 0
    ap = np.concatenate([act, [False]])
    ma = ap[np.minimum(lo, len(g))] & ap[np.minimum(hi, len(g))]
    print(seg, 't0', t0, 'frames', n, 'good slots', g.mean(), 'good frames', m.mean(), 'active frames', ma.mean())
    np.savez(sys.argv[1] + '/drm_' + seg + '.npz', F=F, mask=m, mask_active=ma, good=g, t0=t0, fps=SR / HOP)
