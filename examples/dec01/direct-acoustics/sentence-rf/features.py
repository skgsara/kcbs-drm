"""Fixed acoustic and nuisance features from a single 150-word received trial."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'speech-generalization'))
from physical_features import DIRECT, physical_features

SHUFFLES = tuple(f'shuffle_{i:02}' for i in range(17))
ARMS = ('active_duration','mode','direct','early','late',*SHUFFLES)
MODE_IDENTITY = np.eye(256, dtype=np.float32)


def interval(words):
    voiced = np.flatnonzero(np.isin(words[:,0] & 0xfc, (0x50, 0x58, 0x98)))
    if len(voiced) < 8:
        return 0, len(words)
    first, last = np.quantile(voiced, [.05, .95])
    return max(0,int(np.floor(first))-6), min(len(words),int(np.ceil(last))+7)


def pool(x, first, end):
    edges = np.linspace(first, end, 13)
    # Fractional overlap gives a well-defined average even for short active runs.
    sample = np.arange(first,end)
    fractions = np.maximum(0, np.minimum(edges[1:,None],sample+1) - np.maximum(edges[:-1,None],sample))
    return (fractions @ x[first:end] / fractions.sum(axis=1,keepdims=True)).astype(np.float32)


def direct_features(words):
    if words.dtype != np.uint8 or words.shape != (150,33) or words[:,~DIRECT].any():
        raise ValueError('expected 150 directly projected words')
    first, end = interval(words)
    span = np.asarray([first,end-first], dtype=np.float32)
    mode = words[:,0]
    pooled_mode = pool(MODE_IDENTITY[mode], first, end)
    x = physical_features(words, np.broadcast_to(DIRECT,words.shape))

    def features(selected, payload):
        binned = np.column_stack([pooled_mode, pool(payload,first,end)])
        return np.r_[span,binned[selected].ravel()]

    out = {'active_duration':span, 'mode':np.r_[span,pooled_mode.ravel()],
           'direct':features(slice(None),x),'early':features(slice(6),x),'late':features(slice(6,None),x)}
    seed = int.from_bytes(sha256(words[:,DIRECT].tobytes()).digest()[:8], 'little')
    strata = [np.flatnonzero(mode == m) for m in np.unique(mode)]
    for i, arm in enumerate(SHUFFLES):
        rng = np.random.default_rng([21867,seed,i])
        permutation = np.arange(len(words))
        for same_mode in strata:
            permutation[same_mode] = rng.permutation(same_mode)
        out[arm] = features(slice(None), x[permutation])
    return out


def predict(weights, x):
    mean, scale, coef, bias = weights
    return np.clip((np.asarray(x, dtype=np.float64)-mean)/scale, -6, 6) @ coef + bias
