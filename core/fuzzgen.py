# SPDX-License-Identifier: GPL-3.0-only
"""Deterministic fuzz-corpus generator for the clean-room KCBS-2 core.

Clean-room, derived from core/SPEC.md. Everything here is built from SPEC section 2 (record,
packet and data-unit layout, CRC) and from random numbers: no original-decoder source is used.
`make_case(seed)` returns a list of byte strings, one per input file, plus a flag saying whether
the files end with a deliberately truncated record. The same seed always gives the same case.

Mutations (each is a function of the random generator and the record list):
  channel      per-packet corruption with a per-case probability: bit flips in payload, CRC field
               or header, zeroed packet, random packet
  badducrc     intact packets, data-unit CRC wrong (payload octet changed, packet CRC recomputed)
  wronghdr     CRC-good packet with an unexpected header octet (header swap or injected value)
  setphase     phase nibble rewritten (packet CRC recomputed, optionally the unit CRC too)
  setcounter   phase-0 counter rewritten (packet CRC recomputed, optionally the unit CRC too)
  dup/drop/swap/reorder  duplicated, missing, exchanged and shuffled records
  oddlen       a record of another length
  conflict     a CRC-good copy of a record whose packet payload differs (packet CRC recomputed,
               optionally the unit CRC fixed so the copy is itself a valid unit)
  mixed        several input files that observe the same broadcast with independent corruption
"""
from pathlib import Path
import random
import struct

HDR = (0x80, 0x01, 0x02, 0x43)
DUMP_DIR = Path(__file__).resolve().parent.parent / 'dumps'


def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c ^ 0xFFFF


def make_du(rng, counter, phase):
    b = bytearray(rng.getrandbits(8) for _ in range(716))
    b[1] = (phase << 4) | (b[1] & 15)
    if phase == 0:
        b[664:668] = counter.to_bytes(4, 'big')
    cr = crc16(bytes(b[:714]))
    b[714], b[715] = cr >> 8, cr & 255
    return bytes(b)


def pack(du, hdrs=HDR):
    out = bytearray()
    for k in range(4):
        body = bytes([hdrs[k]]) + du[179 * k:179 * k + 179]
        cr = crc16(body)
        out += body + bytes([cr >> 8, cr & 255])
    return bytes(out)


def recrc(rec, k):
    rec = bytearray(rec)
    cr = crc16(bytes(rec[182 * k:182 * k + 180]))
    rec[182 * k + 180], rec[182 * k + 181] = cr >> 8, cr & 255
    return bytes(rec)


def fix_du(rec):
    """Recompute the data-unit CRC (it lives in packet 3) and packet 3's CRC."""
    rec = bytearray(rec)
    du = b''.join(bytes(rec[182 * k + 1:182 * k + 180]) for k in range(4))
    cr = crc16(du[:714])
    rec[182 * 3 + 1 + 177], rec[182 * 3 + 1 + 178] = cr >> 8, cr & 255
    return recrc(bytes(rec), 3)


def clean_stream(rng, n_groups, base, offset):
    """Records of consecutive groups, starting `offset` records into a group."""
    recs, truth = [], []
    for g in range(n_groups + 1):
        c = (base + g) & 0xFFFFFFFF
        for ph in range(3):
            recs.append(pack(make_du(rng, c, ph)))
            truth.append((c, ph))
    return recs[offset:offset + 3 * n_groups], truth[offset:offset + 3 * n_groups]


def real_slice(rng):
    files = sorted(DUMP_DIR.glob('*.msc.bin'))
    path = files[rng.randrange(len(files))]
    data = path.read_bytes()
    recs, off = [], 0
    while off + 4 <= len(data):
        n = struct.unpack_from('<I', data, off)[0]
        recs.append(data[off + 4:off + 4 + n])
        off += 4 + n
    n = rng.randrange(20, 160)
    s = rng.randrange(0, max(1, len(recs) - n))
    return recs[s:s + n]


def corrupt_packet(rng, rec, k):
    rec = bytearray(rec)
    mode = rng.choice(('payload', 'payload', 'crc', 'header', 'zero', 'random'))
    lo = 182 * k
    if mode == 'payload':
        rec[lo + 1 + rng.randrange(179)] ^= 1 << rng.randrange(8)
    elif mode == 'crc':
        rec[lo + 180 + rng.randrange(2)] ^= 1 << rng.randrange(8)
    elif mode == 'header':
        rec[lo] ^= 1 << rng.randrange(8)
    elif mode == 'zero':
        rec[lo:lo + 182] = bytes(182)
    else:
        rec[lo:lo + 182] = bytes(rng.getrandbits(8) for _ in range(182))
    return bytes(rec)


def channel(rng, recs, p):
    out = []
    for r in recs:
        if len(r) == 728:
            for k in range(4):
                if rng.random() < p:
                    r = corrupt_packet(rng, r, k)
        out.append(r)
    return out


def op_badducrc(rng, recs):
    i = rng.randrange(len(recs))
    if len(recs[i]) == 728:
        k = rng.randrange(4)
        r = bytearray(recs[i])
        pos = 182 * k + 1 + rng.randrange(170)
        r[pos] ^= 1 << rng.randrange(8)
        recs[i] = recrc(bytes(r), k)
    return recs


def op_wronghdr(rng, recs):
    i = rng.randrange(len(recs))
    if len(recs[i]) == 728:
        r = bytearray(recs[i])
        if rng.random() < 0.5:                      # swap two packets' headers
            a, b = rng.sample(range(4), 2)
            r[182 * a], r[182 * b] = r[182 * b], r[182 * a]
            recs[i] = recrc(recrc(bytes(r), a), b)
        else:
            k = rng.randrange(4)
            r[182 * k] = rng.choice((0x00, 0x55, 0x80, 0x01, 0x02, 0x43, 0xFF))
            recs[i] = recrc(bytes(r), k)
    return recs


def op_setphase(rng, recs):
    i = rng.randrange(len(recs))
    if len(recs[i]) == 728:
        r = bytearray(recs[i])
        r[2] = (rng.choice((0, 1, 2, 3, 5, 15)) << 4) | (r[2] & 15)   # du[1] is packet 0 body octet 1
        r = recrc(bytes(r), 0)
        recs[i] = fix_du(r) if rng.random() < 0.5 else r
    return recs


def op_setcounter(rng, recs):
    i = rng.randrange(len(recs))
    if len(recs[i]) == 728:
        r = bytearray(recs[i])
        base = 182 * 3 + 1 + (664 - 3 * 179)
        cur = int.from_bytes(r[base:base + 4], 'big')
        new = rng.choice((cur + 1, cur - 1, cur + 2, cur, cur ^ 0x80000000, 0, 0xFFFFFFFF)) & 0xFFFFFFFF
        r[base:base + 4] = new.to_bytes(4, 'big')
        r = recrc(bytes(r), 3)
        recs[i] = fix_du(r) if rng.random() < 0.5 else r
    return recs


def op_dup(rng, recs):
    i = rng.randrange(len(recs))
    j = i + 1 if rng.random() < 0.6 else rng.randrange(len(recs) + 1)
    recs.insert(j, recs[i])
    return recs


def op_drop(rng, recs):
    i = rng.randrange(len(recs))
    n = rng.choice((1, 1, 1, 2, 3, 5))
    del recs[i:i + n]
    return recs


def op_swap(rng, recs):
    if len(recs) > 1:
        i, j = rng.sample(range(len(recs)), 2)
        recs[i], recs[j] = recs[j], recs[i]
    return recs


def op_reorder(rng, recs):
    i = rng.randrange(len(recs))
    n = rng.randrange(3, 7)
    blk = recs[i:i + n]
    rng.shuffle(blk)
    recs[i:i + n] = blk
    return recs


def op_oddlen(rng, recs):
    i = rng.randrange(len(recs))
    n = rng.choice((1, 100, 727, 729, 730, 1456))
    r = (recs[i] * 3)[:n]
    recs[i] = r
    return recs


def op_conflict(rng, recs):
    """Insert a CRC-good copy of record i whose payload differs in one packet."""
    i = rng.randrange(len(recs))
    if len(recs[i]) != 728:
        return recs
    r = bytearray(recs[i])
    k = rng.randrange(4)
    pos = 182 * k + 1 + rng.randrange(170)
    r[pos] ^= 1 << rng.randrange(8)
    r = recrc(bytes(r), k)
    if rng.random() < 0.5:
        r = fix_du(r)
    recs.insert(i + 1 if rng.random() < 0.5 else rng.randrange(len(recs) + 1), r)
    return recs


def op_franken(rng, recs):
    """Two copies of a phase-0 record whose packets 1 and 2 are good in different copies: the pooled
    packets agree wherever both copies have them but the assembled unit fails its CRC."""
    cand = [i for i, r in enumerate(recs) if len(r) == 728 and (r[2] >> 4) == 0]
    if not cand:
        return recs
    i = rng.choice(cand)
    a = bytearray(recs[i])
    a[182 * 2 + 1 + rng.randrange(170)] ^= 0xFF
    a = bytearray(recrc(bytes(a), 2))            # copy B: packet 2 differs, CRC good
    a[182 * 1 + 5] ^= 1                          # ... and packet 1 damaged
    b = bytearray(recs[i])
    b[182 * 2 + 3] ^= 1                          # copy A: packet 2 damaged, packet 1 original
    recs[i:i + 1] = [bytes(b), bytes(a)]
    return recs


OPS = (op_franken, op_badducrc, op_wronghdr, op_setphase, op_setcounter, op_dup, op_drop, op_swap, op_reorder,
       op_oddlen, op_conflict)


def make_file(rng, base_recs):
    recs = list(base_recs)
    if not recs:
        return recs
    p = rng.choice((0.0, 0.0, 0.01, 0.03, 0.08, 0.15, 0.3, 0.5))
    recs = channel(rng, recs, p)
    for _ in range(rng.choice((0, 0, 1, 2, 3, 6, 12))):
        if not recs:
            break
        recs = rng.choice(OPS)(rng, recs)
    return recs


def dump_bytes(recs, tail=b''):
    return b''.join(struct.pack('<I', len(r)) + r for r in recs) + tail


def make_case(seed):
    """Return (list of file byte strings, truncated_tail flag, description)."""
    rng = random.Random(seed)
    kind = rng.choice(('synthetic', 'synthetic', 'real'))
    if kind == 'synthetic':
        base_counter = rng.choice((rng.randrange(1 << 32), 0xFFFFFFF0, 25463783, rng.randrange(1 << 26)))
        n_groups = rng.randrange(4, 40)
        base, _ = clean_stream(rng, n_groups, base_counter, rng.randrange(3))
        views = [base]
    else:
        base = real_slice(rng)
        views = [base]
    n_files = rng.choice((1, 1, 1, 2, 2, 3))
    for _ in range(n_files - 1):
        lo = rng.randrange(0, max(1, len(base) // 3))
        hi = len(base) - rng.randrange(0, max(1, len(base) // 3))
        views.append(base[lo:hi])
    files = [make_file(rng, v) for v in views]
    truncated = rng.random() < 0.1
    out = []
    for recs in files:
        tail = b''
        if truncated:
            tail = rng.choice((b'\x01\x02', struct.pack('<I', 728) + bytes(rng.randrange(50) for _ in range(40))))
        out.append(dump_bytes(recs, tail))
    return out, truncated, '%s files=%d truncated=%s' % (kind, n_files, truncated)
