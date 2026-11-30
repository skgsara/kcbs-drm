"""Audit loader: benchmark DEV captures only (Nov 25 04:48+04:57 hik, Nov 25 12:46 merged).

The handoff's group 43752489 lies in the 05:00 KST dump, which split.json assigns to the
benchmark TEST split (capture nov26-0500-3205-hl5ntr).  To avoid reading further TEST
truth, the audit's statistics use DEV captures only; the target group itself is handled
by ../load.py exactly as earlier in this session.
"""
import sys
import numpy as np

sys.path.insert(0, '/home/user/kcbs-drm/scripts')
sys.path.insert(0, '/home/user/kcbs-drm/contrib/kcbsdrm/scripts')
from pair_analyze import records, trim_loop, integrity, groups, counter, crc16  # noqa: E402

REF = '/home/user/kcbs-drm/contrib/kcbsdrm/reference/'
KEYS = '/home/user/kcbs-drm/contrib/kcbsdrm/keys/'
DEV = [
    (['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'], 'keys_2026-11-25.npz'),
    (['sf_2026-11-25_1246KST_6140_merged.bin'], 'keys_2026-11-25_1246KST_merged.npz'),
]


def dev_dus():
    """Yield (name, du (n,716) uint8, good_packets (n,), du_crc_ok (n,)) per DEV dump."""
    for dumps, _ in DEV:
        for d in dumps:
            r = trim_loop(records(REF + d)[0])[0]
            r = np.frombuffer(b''.join(map(bytes, r)), np.uint8).reshape(-1, 728) if not isinstance(r, np.ndarray) else r
            du, good, pk, dg = integrity(r)
            yield d, du, good, dg


def dev_groups():
    """{counter: du(3,716)} for complete CRC-good DEV groups and {counter: ks16} for groups whose
    16 text-derived key bytes are all CRC-supported."""
    G, K = {}, {}
    for dumps, kf in DEV:
        z = np.load(KEYS + kf)
        for c, k, s in zip(z['counters'], z['ks'], z['crc_supported']):
            if s.all():
                K[int(c)] = np.asarray(k, np.uint8)
        for d in dumps:
            r = trim_loop(records(REF + d)[0])[0]
            r = np.frombuffer(b''.join(map(bytes, r)), np.uint8).reshape(-1, 728) if not isinstance(r, np.ndarray) else r
            du, good = integrity(r)[:2]
            for i in groups(du, good):
                G.setdefault(counter(du, i), du[i:i + 3].copy())
    return G, K
