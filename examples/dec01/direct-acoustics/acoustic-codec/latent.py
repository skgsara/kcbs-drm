"""A donor-trained continuous EnCodec-state estimator and its matched waveform-only control."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'acoustic-codec'
PRIOR = FIELD/'acoustic-posterior'
PROTOCOL = 'b5abe6c34e0726aa0386c7d5137542b677d3e82063a27b413319ea283aff7ffc'
REGISTRY = 'e24dc5ea2fbfe14e04f633c686f216b4d5ccbe62462180376d06ac2da4b0c852'
SOURCE = 'f7ca98d6b7a8851c829bf2da5c925ea28b4adff6f63e3bbf527aa2a97b5511a6'
SEED = 2026120421
NAMES = ('s01','s03','s06','s08','s12','s13','s16','s18','s21','s23','s26','s28','s31','s33','s37','s38')
ARMS = ('source','roundtrip','spectral','candidate','pure','shuffled')


def digest(path):
    with Path(path).open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def check(path, pin):
    if digest(path) != pin:
        raise ValueError(f'File hash differs at {path}')
    return path


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path, obj):
    with Path(path).open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def clock(words, hops):
    if hops != (3*words+1)//2:
        raise ValueError('Unexpected continuous codec clock')
    # floor((hop+1/2)*50/75), clipped for the single terminal padded half-word.
    return np.minimum((2*np.arange(hops)+1)//3, words-1)


def features(z, x):
    if z.dtype != np.float32 or z.shape[1:] != (128,) or x.shape[1:] != (402,):
        raise ValueError('Invalid acoustic-codec input')
    hops = np.arange(len(z))
    left, right = z[np.maximum(0,hops-2)], z[np.minimum(len(z)-1,hops+2)]
    return np.column_stack((z, (left+right)*.5, (right-left)*.5, x[clock(len(x),len(z))])).astype('f4')


def normalize(x, m, spectral):
    a = np.clip((x-m['xm'])/m['xs'], -6, 6)
    if spectral:
        a[:,384+120:] = 0
    return a


def fit(x, y, spectral):
    rng = np.random.default_rng(SEED)
    n, hidden, out = x.shape[1], 96, y.shape[1]
    m = dict(xm=x.mean(axis=0,dtype=float).astype('f4'), xs=np.maximum(x.std(axis=0,dtype=float),1e-4).astype('f4'),
             ym=y.mean(axis=0,dtype=float).astype('f4'), ys=np.maximum(y.std(axis=0,dtype=float),1e-4).astype('f4'))
    a = normalize(x,m,spectral)
    t = (y-m['ym'])/m['ys']
    lim = np.sqrt(6/(n+hidden))
    weights = dict(w=rng.uniform(-lim,lim,(n,hidden)).astype('f4'), b=np.zeros(hidden,'f4'),
                   v=np.zeros((hidden,out),'f4'), c=np.zeros(out,'f4'))
    first = {k:np.zeros_like(p) for k,p in weights.items()}
    second = {k:np.zeros_like(p) for k,p in weights.items()}
    losses = []
    for step in range(1,601):
        idx = rng.integers(len(a),size=256)
        batch = a[idx]
        h = np.tanh(batch @ weights['w'] + weights['b'])
        err = h @ weights['v'] + weights['c'] - t[idx]
        dy = (2/err.size)*err
        dh = (dy @ weights['v'].T)*(1-h**2)
        gradient = dict(w=batch.T @ dh, b=dh.sum(axis=0), v=h.T @ dy, c=dy.sum(axis=0))
        for k,p in weights.items():
            first[k] = .9*first[k] + .1*gradient[k]
            second[k] = .999*second[k] + .001*gradient[k]**2
            p -= .001*(first[k]/(1-.9**step))/(np.sqrt(second[k]/(1-.999**step))+1e-8)
        if step in (1,100,300,600):
            losses.append(float(np.mean(err**2)))
    return {**m, **weights}, losses


def residual(x, m, spectral=False):
    output = np.empty((len(x),len(m['ym'])), dtype='f4')
    for start in range(0,len(x),2048):
        sl = slice(start,start+2048)
        a = normalize(x[sl],m,spectral)
        h = np.tanh(a @ m['w'] + m['b'])
        output[sl] = (h @ m['v'] + m['c'])*m['ys'] + m['ym']
    if not np.isfinite(output).all():
        raise ValueError('Nonfinite estimated neural codec state')
    return output


def permute(correction, byte):
    mode = byte[clock(len(byte),len(correction))]
    order = np.arange(len(mode))
    for v in np.unique(mode):
        rows = np.flatnonzero(mode == v)
        order[rows] = np.random.default_rng(SEED+int(v)).permutation(rows)
    return correction[order]


def pcm(y, source):
    if y.shape != source.shape or not np.isfinite(y).all():
        raise ValueError('Invalid rendered waveform')
    rounded = np.rint(y)
    silent = ~np.any(source.reshape(-1,640),axis=1)
    rounded.reshape(-1,640)[silent] = 0
    clipped = int(np.count_nonzero((rounded < -32768) | (rounded > 32767)))
    return np.clip(rounded,-32768,32767).astype(np.int16),clipped
