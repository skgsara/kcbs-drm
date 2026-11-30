"""Shared loader: group frames for counters near 43752489 from the contrib Dream dump."""
import sys, numpy as np
sys.path.insert(0, '/home/user/kcbs-drm/scripts'); sys.path.insert(0, '/home/user/kcbs-drm/contrib/kcbsdrm/scripts')
from pair_analyze import records, trim_loop, integrity, groups, counter
from evs_candidates import group_frames_from_du, known_mask_from_text
DUMP = '/home/user/kcbs-drm/contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin'
KEYS = '/home/user/kcbs-drm/contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz'
TARGET = 43752489
CLAIM = {0: 'a57be4e7cfc711792be278', 1: 'd2cc70cb100a0177d22ae3',
         2: 'dd7fc41616eebf879a614' + '3', 3: '9a096b98e7a30dba0dc000'}
def claim_mask():
    m = np.array([list(bytes.fromhex(CLAIM[r])) for r in range(4)], np.uint8)
    return m
def load_groups():
    r = trim_loop(records(DUMP)[0])[0]
    du, good = integrity(r)[:2]
    out = {}
    for i in groups(du, good):
        out[counter(du, i)] = du[i:i+3]
    z = np.load(KEYS); ks = {int(c): (k, s) for c, k, s in zip(z['counters'], z['ks'], z['crc_supported'])}
    return out, ks
