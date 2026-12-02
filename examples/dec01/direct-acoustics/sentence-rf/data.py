"""Manifest-pinned public RAVDESS control material, used only in fitting, sending and offline scoring."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MANIFEST = HERE.parent / 'speech-generalization/training-manifest.json'
CACHE = ROOT / 'work/dec01-iq/speech-generalization/extra'
PROTOCOL_HASH = '9bd3ca6e3d45640b86b84f4bdd59afdae9f3b71b267f26c8dfbbcdfd1e66aa1b'
N = 150


def digest(path):
    with Path(path).open('rb') as stream:
        h = sha256()
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def cohort():
    if digest(HERE / 'protocol.md') != PROTOCOL_HASH or digest(CACHE / 'manifest.json') != digest(MANIFEST):
        raise ValueError('unregistered study or RAVDESS preparation')
    rows = []
    for r in json.loads(MANIFEST.read_bytes())['sources']:
        _, _, _, emotion, intensity, statement, repeat, actor = r['id'].split('-')
        if repeat == '01' and intensity == '01':
            rows.append(dict(**r, actor=int(actor), emotion=int(emotion), label=int(statement)-1, fold=(int(actor)-1)//8))
    if len(rows) != 384 or len({(r['actor'],r['emotion'],r['label']) for r in rows}) != 384:
        raise ValueError('incomplete matched cohort')
    return rows


def read(r, pcm=False):
    p = CACHE / r['npz']
    if digest(p) != r['sha256']:
        raise ValueError(f'unexpected source hash {p}')
    with np.load(p, allow_pickle=False) as z:
        w = z['direct_octets']
        if (w.dtype != np.uint8 or w.shape != (r['frames'],33) or len(w)<N or w[:,1::3].any()):
            raise ValueError('unexpected prepared 22-octet source')
        if pcm:
            y = z['pcm']
            if y.dtype != np.int16 or y.shape != (640*len(w),):
                raise ValueError('unequal source timelines')
            return w[:N], y[:640*N]
    return w[:N]
