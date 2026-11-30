"""Locate and load every local archive of complete KCBS-2 groups (all three phases CRC-good).

Returns, per source file, {counter: bytes(3*716)} of complete groups. Mode bytes are the
only payload-derived field the census uses; nothing here unmasks audio.
"""
import binascii, collections, glob, gzip, hashlib, os, struct, sys
import numpy as np

ROOT = '/home/user/kcbs-drm'
sys.path.insert(0, ROOT + '/contrib/kcbsdrm/scripts')
from pair_analyze import records as pa_records, trim_loop, integrity, groups as pa_groups, counter as pa_counter

PACKET_HEADERS = (0x80, 0x01, 0x02, 0x43)
# Synthetic transmissions / fixtures, not broadcast receptions: excluded.
EXCLUDE = ('examples/receiver-control/phase-anchors/synthetic-native.msc.bin.gz',
           'examples/receiver-control/fixture/sender-msc.bin.gz')


def crc16(b):
    return binascii.crc_hqx(bytes(b), 0xFFFF) ^ 0xFFFF


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def du_ok(du):
    return crc16(du[:714]) == int.from_bytes(du[714:716], 'big')


# ---------------------------------------------------------------- length-prefixed MSC dumps
def msc_records(path):
    """Tolerant walk of 4-byte LE length-prefixed records; yields (du bytes or None, all packets ok)."""
    raw = open(path, 'rb').read()
    if path.endswith('.gz'):
        raw = gzip.decompress(raw)
    i, out, odd = 0, [], collections.Counter()
    while i + 4 <= len(raw):
        n = struct.unpack_from('<I', raw, i)[0]
        if n == 0 or n > 1 << 20:
            odd['bad_length'] += 1
            break
        if i + 4 + n > len(raw):
            odd['truncated_tail'] += 1
            break
        rec = raw[i + 4:i + 4 + n]
        i += 4 + n
        if n != 728:
            odd[n] += 1
            out.append(None)
            continue
        good = all(crc16(rec[q*182:q*182+180]) == int.from_bytes(rec[q*182+180:q*182+182], 'big')
                   and rec[q*182] == PACKET_HEADERS[q] for q in range(4))
        du = b''.join(rec[q*182+1:q*182+180] for q in range(4))
        out.append(du if good and du_ok(du) else None)
    return out, odd


def groups_from_sequence(dus):
    """Consecutive CRC-good DUs tagged phase 0,1,2 -> {counter: 2148 bytes}."""
    g = {}
    for k in range(len(dus) - 2):
        a, b, c = dus[k:k+3]
        if a is None or b is None or c is None:
            continue
        if (a[1], b[1], c[1]) != (0x00, 0x10, 0x20):
            continue
        cnt = int.from_bytes(a[664:668], 'big')
        g.setdefault(cnt, []).append(a + b + c)
    return g


def load_dream(path):
    r, odd = pa_records(path)
    r, off, cnt = trim_loop(r)
    du, good = integrity(r)[:2]
    g = {}
    for i in pa_groups(du, good):
        dg = [du_ok(bytes(du[i+p])) for p in range(3)]
        if all(dg):
            g.setdefault(pa_counter(du, i), []).append(bytes(du[i:i+3].ravel()))
    meta = dict(records=int(len(r)), loop_trim_offset=off, loop_repeats=int(cnt), other_sizes=dict(odd))
    return g, meta


def load_msc(path):
    dus, odd = msc_records(path)
    return groups_from_sequence(dus), dict(records=len(dus), odd={str(k): v for k, v in odd.items()})


def load_npz(path):
    z = np.load(path, allow_pickle=False)
    g, meta = {}, dict(kind=None)
    if {'counters', 'phases', 'du'} <= set(z.files):
        meta['kind'] = 'data_units'
        by = collections.defaultdict(dict)
        bad = 0
        for c, p, row in zip(z['counters'], z['phases'], z['du']):
            b = row.tobytes()
            if not du_ok(b) or b[1] >> 4 != int(p) or (int(p) == 0 and int.from_bytes(b[664:668], 'big') != int(c)):
                bad += 1
                continue
            by[int(c)][int(p)] = b
        for c, ph in by.items():
            if len(ph) == 3:
                g.setdefault(c, []).append(ph[0] + ph[1] + ph[2])
        meta.update(rows=int(len(z['counters'])), bad_rows=bad)
    elif {'ticks', 'packets', 'packet_ok'} <= set(z.files):
        meta['kind'] = 'packets'
        by = collections.defaultdict(dict)
        for t, pk, ok in zip(z['ticks'], z['packets'], z['packet_ok']):
            if not ok.all():
                continue
            b = pk.tobytes()
            c, p = divmod(int(t), 3)
            if du_ok(b) and b[1] >> 4 == p and (p or int.from_bytes(b[664:668], 'big') == c):
                by[c][p] = b
        for c, ph in by.items():
            if len(ph) == 3:
                g.setdefault(c, []).append(ph[0] + ph[1] + ph[2])
        meta.update(rows=int(len(z['ticks'])))
    elif {'tick', 'ordinal', 'wire'} <= set(z.files):
        meta['kind'] = 'wire'
        pk = {}
        for t, q, w in zip(z['tick'], z['ordinal'], z['wire']):
            w = w.tobytes()
            if w[0] == PACKET_HEADERS[int(q)] and crc16(w[:180]) == int.from_bytes(w[180:182], 'big'):
                pk[int(t), int(q)] = w[1:180]
        by = collections.defaultdict(dict)
        for t in {t for t, q in pk}:
            if all((t, q) in pk for q in range(4)):
                b = b''.join(pk[t, q] for q in range(4))
                c, p = divmod(t, 3)
                if du_ok(b) and b[1] >> 4 == p and (p or int.from_bytes(b[664:668], 'big') == c):
                    by[c][p] = b
        for c, ph in by.items():
            if len(ph) == 3:
                g.setdefault(c, []).append(ph[0] + ph[1] + ph[2])
        meta.update(rows=int(len(z['tick'])))
    return g, meta


def find_sources():
    """(category, relative path) for every candidate archive."""
    out = []
    for p in sorted(glob.glob(ROOT + '/contrib/kcbsdrm/reference/sf_*.bin')):
        cat = 'march_dream' if 'signon' in p else 'nov_dream'
        out.append((cat, os.path.relpath(p, ROOT)))
    for p in sorted(glob.glob(ROOT + '/dumps/*.msc.bin')):
        out.append(('march_msc', os.path.relpath(p, ROOT)))
    for p in sorted(glob.glob(ROOT + '/examples/**/*', recursive=True)):
        rel = os.path.relpath(p, ROOT)
        if not os.path.isfile(p) or rel in EXCLUDE or '/byte-sensitivity/' in rel:
            continue
        b = os.path.basename(p)
        if b.endswith('msc.bin') or b.endswith('msc.bin.gz'):
            out.append(('example_msc', rel))
        elif b.endswith('.npz'):
            out.append(('example_npz', rel))
    return out


def load(cat, rel):
    path = os.path.join(ROOT, rel)
    if os.path.getsize(path) == 0:
        return {}, dict(empty=True)
    if cat == 'nov_dream' or cat == 'march_dream':
        return load_dream(path)
    if cat in ('march_msc', 'example_msc'):
        return load_msc(path)
    return load_npz(path)
