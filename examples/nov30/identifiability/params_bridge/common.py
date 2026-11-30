"""Shared paths and helpers for the params bridge (A2 oracle identifiability).

The frozen method lives in scripts/mask_method_params.py (imported unmodified as `mp`).  Its instrumented
decoder is built by the script itself into work/methods/params/build (`--build`); everything this bridge
produces goes under work/a2/params/.  The frozen conditional-logit weights are read from the tracked freeze
record examples/nov28/blind-mask-benchmark/method-panel/params.freeze.json ('weights_content').
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'scripts'))
import mask_method_params as mp  # noqa: E402

OUT = ROOT/'work/a2/params'
TRAIN_DIR = OUT/'train'                    # clear training streams (frames npz), replaces work/methods/params/train
DEV_DIR = OUT/'dev'                        # rebuilt DEV label files and dev.T1 inputs / truth
MODEL_DIR = OUT/'model'                    # corpora + field model
MODEL = MODEL_DIR/'model.pkl'
WEIGHTS = OUT/'weights.frozen.json'
FREEZE = ROOT/'examples/nov28/blind-mask-benchmark/method-panel/params.freeze.json'
PRIOR_STREAMS = ROOT/'work/phase1/streams/prior'
EVAL_STREAMS = ROOT/'work/phase1/streams/eval'

# sealed sources: never read, never built (protocol: syn-test split)
SEALED_SOURCES = ('wangjaesan-03-skylark', 'librosa-nutcracker', 'librosa-pistachio', 'librosa-sweetwaltz',
                  'librivox-ko-na-04', 'librivox-en-spc258', 'librivox-ja-dokoe-12')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def array_sha256(a):
    import numpy as np
    a = np.ascontiguousarray(a)
    return hashlib.sha256(f'{a.dtype.str}|{a.shape}|'.encode() + a.tobytes()).hexdigest()


def freeze():
    return json.loads(FREEZE.read_text())


def write_frozen_weights(path=WEIGHTS):
    """weights.json exactly as the frozen method wrote it (json.dumps(rec, indent=2)), from the freeze record.
    Returns (path, sha256, matches_frozen_sha256)."""
    fz = freeze()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fz['weights_content'], indent=2))
    digest = sha256(path)
    return path, digest, digest == fz['weights_sha256']


def frozen_weight_vector():
    """Weight vector over mp.FEATURES (frozen order) from the freeze record."""
    import numpy as np
    wd = freeze()['weights_content']['weights']
    return np.array([wd.get(f, 0.0) for f in mp.FEATURES])


def check_not_sealed(name):
    for s in SEALED_SOURCES:
        if str(name).startswith(s):
            raise SystemExit(f'refusing sealed source {name}')
