"""keyed.wav -> 16 kHz log-mel at 100 fps + good-frame mask (copied from ../drm-kcbs3/drm_feat.py; all segments)."""
import json, sys, glob, os, numpy as np, soundfile as sf
from scipy.signal import resample_poly
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, HOP, WIN
K = '/home/user/kcbs-drm/work/streams/probe-2000/keyed/'
C_REF, T_REF = 44000000, 1795934381.232
def slots(path):
    w = np.fromfile(path, dtype='<u2'); i = 0; good = []
    while i < len(w):
        good.append(w[i] == 0x6b21); i += 2 + int(w[i + 1])
    return np.array(good)
for kd in sorted(glob.glob(K + '*-6140-*/')):
    seg = kd.rstrip('/').split('/')[-1]
    if not os.path.exists(kd + 'report.json') or not os.path.exists(kd + 'keyed.wav'):
        continue
    r = json.load(open(kd + 'report.json'))
    t0 = T_REF + (r['first_counter'] - C_REF) * 1.2
    g = slots(kd + 'keyed.192')
    x, sr = sf.read(kd + 'keyed.wav', dtype='float32')
    assert sr == 32000 and len(x) == 640 * len(g), (seg, len(x), len(g))
    F = logmel(resample_poly(x, 1, 2).astype(np.float32))
    st = np.arange(F.shape[0]) * HOP
    lo = (st * 2) // 640; hi = ((st + WIN - 1) * 2) // 640
    gp = np.concatenate([g, [False]])
    m = gp[np.minimum(lo, len(g))] & gp[np.minimum(hi, len(g))]
    print(seg, 't0', t0, 'good slots %.3f' % g.mean())
    np.savez(sys.argv[1] + '/drm_' + seg + '.npz', F=F, mask=m, good=g, t0=t0)
