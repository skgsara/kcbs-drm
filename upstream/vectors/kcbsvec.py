# SPDX-License-Identifier: GPL-2.0-or-later
"""Building blocks for the KCBS test vectors: CRC-16, packets, records, dump containers, the 60-word layout and the
digests of the harness output. Written from upstream/spec/L1-FORMAT.md. Standard library only."""

import hashlib
import struct

RECORD_LEN = 728
PACKET_LEN = 182
BODY_LEN = 179
UNIT_LEN = 716
EXPECTED_HEADERS = (0x80, 0x01, 0x02, 0x43)
MAX_RECORD_LEN = 1048576
WORD_STARTS = (7, 40, 73, 106)
CYCLE_STEP = 131


def crc16(data):
    """CRC-16: polynomial 0x1021, initial 0xFFFF, MSB first, final XOR 0xFFFF."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc ^ 0xFFFF


def stream(label, n):
    """n deterministic pseudo-random bytes named by label (SHA-256 in counter mode)."""
    out = bytearray()
    i = 0
    while len(out) < n:
        out += hashlib.sha256(('%s/%d' % (label, i)).encode()).digest()
        i += 1
    return bytes(out[:n])


def make_unit(phase, counter, variant='v0', unit_crc_ok=True):
    """A 716-byte data unit with the given phase nibble and, for phase 0, the counter field. For phase 1 and 2 the
    counter bytes are filler, as the counter has no meaning there."""
    du = bytearray(stream('unit/%d/%d/%s' % (counter, phase, variant), UNIT_LEN))
    du[1] = (phase << 4) | (du[1] & 0x0F)
    if phase == 0:
        du[664:668] = struct.pack('>I', counter & 0xFFFFFFFF)
    crc = crc16(bytes(du[:714]))
    if not unit_crc_ok:
        crc ^= 0x0101
    du[714:716] = struct.pack('>H', crc)
    return bytes(du)


def packets_of(du):
    return [du[BODY_LEN * k:BODY_LEN * (k + 1)] for k in range(4)]


def make_packet(k, body, good=True, header=None):
    """A 182-byte packet. A bad packet has its first body byte changed and keeps the CRC of the original, so its CRC
    fails and its body differs from the good copy."""
    hdr = EXPECTED_HEADERS[k] if header is None else header
    crc = crc16(bytes([hdr]) + body)
    if not good:
        body = bytes([body[0] ^ 0x5A]) + body[1:]
    return bytes([hdr]) + body + struct.pack('>H', crc)


def make_record(du, ok='1111', headers=None):
    """A 728-byte record from a unit. ok is a string of four '0'/'1' for packets 0..3; headers maps a packet
    position to a header byte to use instead of the expected one."""
    headers = headers or {}
    bodies = packets_of(du)
    return b''.join(make_packet(k, bodies[k], ok[k] == '1', headers.get(k)) for k in range(4))


def container(records, tail=b''):
    """A dump file: every record as a little-endian u32 length and its bytes, then an optional raw tail."""
    return b''.join(struct.pack('<I', len(r)) + r for r in records) + tail


def unit_from_record(rec):
    return b''.join(rec[PACKET_LEN * k + 1:PACKET_LEN * k + 1 + BODY_LEN] for k in range(4))


def word_offsets(cycle, position):
    """(mode byte offset, payload offset) of word (cycle, position) in a unit."""
    b = WORD_STARTS[position] + CYCLE_STEP * cycle
    mode = 2 + cycle if position == 0 else b - 1
    return mode, b


def unit_words(du):
    """The 20 words of one unit, in cycle-major, position-minor order, each 33 bytes (mode byte, 32 payload bytes)."""
    out = []
    for c in range(5):
        for r in range(4):
            m, b = word_offsets(c, r)
            out.append(bytes([du[m]]) + du[b:b + 32])
    return out


def word_known_mask(cycle, position, packet_ok):
    """Bit i (i = 0 mode byte, 1..32 payload bytes) is set when byte i of the word lies in a packet that is present."""
    m, b = word_offsets(cycle, position)
    offsets = [m] + list(range(b, b + 32))
    mask = 0
    for i, off in enumerate(offsets):
        if packet_ok >> (off // BODY_LEN) & 1:
            mask |= 1 << i
    return mask


def be32(x):
    return struct.pack('>I', x & 0xFFFFFFFF)


def units_digest(units):
    """units: iterable of (counter, phase, du) in output order."""
    h = hashlib.sha256()
    for c, p, du in units:
        h.update(be32(c) + bytes([p]) + du)
    return h.hexdigest()


def rows_digest(rows):
    """rows: iterable of (counter, phase, ok_mask, bodies) where bodies[k] is bytes or None."""
    h = hashlib.sha256()
    for c, p, ok, bodies in rows:
        h.update(be32(c) + bytes([p, ok]))
        for k in range(4):
            if ok >> k & 1:
                h.update(bodies[k])
    return h.hexdigest()


def words_digest(groups):
    """groups: iterable of (counter, words) for complete groups, words = 60 frames of 33 bytes."""
    h = hashlib.sha256()
    for c, words in groups:
        h.update(be32(c))
        for w in words:
            h.update(w)
    return h.hexdigest()


def g192_bytes(frames, good):
    """G.192 for EVS 13.2 kbit/s: per good frame the words 0x6B21, 264 and one word per bit (0x0081 for 1, 0x007F
    for 0), most significant bit of each byte first; per bad frame 0x6B20, 0. Little-endian 16-bit words."""
    out = bytearray()
    for frame, ok in zip(frames, good):
        if ok:
            out += struct.pack('<HH', 0x6B21, 8 * len(frame))
            for byte in frame:
                for i in range(7, -1, -1):
                    out += struct.pack('<H', 0x0081 if byte >> i & 1 else 0x007F)
        else:
            out += struct.pack('<HH', 0x6B20, 0)
    return bytes(out)
