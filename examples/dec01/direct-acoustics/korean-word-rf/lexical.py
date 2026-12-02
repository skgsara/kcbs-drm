"""Fixed five-class classifiers for six observed word frames."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'sentence-rf'))
from features import DIRECT, MODE_IDENTITY, physical_features

SHUFFLES=tuple(f'shuffle_{i:02}' for i in range(17))
ARMS=('direct','mode',*SHUFFLES)


def features(word):
    if word.shape!=(6,33) or word.dtype!=np.uint8 or word[:,~DIRECT].any():
        raise ValueError('expected six directly observed EVS words')
    mode=MODE_IDENTITY[word[:,0]]
    physical=physical_features(word,np.broadcast_to(DIRECT,word.shape))
    x=np.column_stack((mode,physical))
    result=dict(mode=mode.ravel(),direct=x.ravel())
    seed=int.from_bytes(sha256(word[:,DIRECT].tobytes()).digest()[:8],'little')
    for i,key in enumerate(SHUFFLES):
        rng=np.random.default_rng([64287,seed,i])
        result[key]=x[rng.permutation(6)].ravel()
    return result


def fit(x,y):
    x=np.asarray(x,dtype=np.float64)
    y=np.asarray(y)
    count=np.bincount(y,minlength=5)
    if not count.min():
        raise ValueError('training class missing')
    weight=(len(y)/(5*count))[y]
    mean=x.mean(axis=0)
    scale=np.maximum(x.std(axis=0),.05)
    ridge=Ridge(alpha=100.,solver='cholesky').fit(np.clip((x-mean)/scale,-6,6),
                2*np.eye(5)[y]-1,sample_weight=weight)
    return mean,scale,ridge.coef_,ridge.intercept_


def predict(weights,x):
    mu,sd,coef,bias=weights
    return np.clip((x-mu)/sd,-6,6)@coef.T+bias


def learned(donors):
    y=np.concatenate([r['y'] for r in donors])
    words=np.concatenate([r['words'] for r in donors])
    data=[features(w) for w in words]
    return {k:fit([d[k] for d in data],y) for k in ARMS}
