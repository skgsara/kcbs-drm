"""Shared pieces of the exhaustive family: corpus access, key sets and counter forms (Python mirrors of exh.c),
library ciphers used for planting and confirmation, and the exh binary location.

The library ciphers are the `cryptography` package's AES and SM4 (OpenSSL backend), an implementation independent
of exh.c; kat.py checks both against the published vectors before anything else runs.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import match  # noqa: E402

ROOT = HERE.parents[3]
OUT = ROOT / 'work/key-sweep/exhaustive'
OUT.mkdir(parents=True, exist_ok=True)
EXH = OUT / 'exh'
KATSRC = OUT / 'kat-src'
SEED = 20261130

KEYSETS = ['o0', 'o4', 'o8', 'o12', 'r4', 'hexl', 'hexu', 'hexl2', 'hexu2']
# key sets that contain the task's registered key encodings (each covers its BE and LE reading, see key_ints)
REGISTERED_KEYSETS = {'o0': ['BE32@0', 'LE32@0'], 'o12': ['BE32@12', 'LE32@12'], 'r4': ['BE32 x4', 'LE32 x4']}
FORMS = ['be0', 'be4', 'be8', 'be12', 'le0', 'le4', 'le8', 'le12']
# registered plaintexts: BE32@12, BE32@0, LE32@0 and "128-bit BE" (byte-identical to BE32@12 for a 32-bit counter);
# LE32@12 is added so that four distinct plaintexts are covered; be4/be8/le4/le8 are extra.
REGISTERED_FORMS = ['be12', 'be0', 'le0', 'le12']
EXTRACTIONS = {'id': lambda b: bytes(b), 'bsw': lambda b: bsw(b), 'rev': lambda b: bytes(b)[::-1]}


def bsw(b):
    b = bytes(b)
    return b''.join(b[i:i + 4][::-1] for i in range(0, 16, 4))


def key_bytes(keyset, i):
    i = int(i) & 0xFFFFFFFF
    b = i.to_bytes(4, 'big')
    if keyset in ('o0', 'o4', 'o8', 'o12'):
        off = int(keyset[1:])
        return bytes(off) + b + bytes(12 - off)
    if keyset == 'r4':
        return b * 4
    if keyset in ('hexl', 'hexu', 'hexl2', 'hexu2'):
        h = f'{i:08x}' if keyset.startswith('hexl') else f'{i:08X}'
        h = h.encode()
        return h + h if keyset.endswith('2') else h + bytes(8)
    raise ValueError(keyset)


def key_ints(keyset, i):
    """The integer k under each nominal encoding that yields key_bytes(keyset, i)."""
    i = int(i) & 0xFFFFFFFF
    le = int.from_bytes(i.to_bytes(4, 'big'), 'little')
    if keyset in ('o0', 'o4', 'o8', 'o12', 'r4'):
        return {'be': i, 'le': le}
    return {'hex': i}


def form_block(v, f):
    v = int(v) & 0xFFFFFFFF
    off = int(f[2:])
    b = v.to_bytes(4, 'big' if f.startswith('be') else 'little')
    return bytes(off) + b + bytes(12 - off)


def ecb(cipher, key, block, dec=False):
    alg = algorithms.AES(bytes(key)) if cipher == 'aes' else algorithms.SM4(bytes(key))
    c = Cipher(alg, modes.ECB())
    op = c.decryptor() if dec else c.encryptor()
    return op.update(bytes(block)) + op.finalize()


def load_capture(name='march16-idle'):
    z = match.load()
    names = list(z['capture_names'])
    m = z['capture'] == names.index(name)
    o = np.argsort(z['counter'][m])
    return dict(counter=z['counter'][m][o].astype(np.int64), ks=z['ks'][m][o], capture=name)


def capture_names():
    return [str(x) for x in match.load()['capture_names']]


def derangement(n, seed):
    rng = np.random.default_rng(seed)
    while True:
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return p


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)))
