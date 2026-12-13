# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate and verify layer-L2 test vectors: scrolling text records (text/) and
text-key model, idle, acceptance, unmasking and solver vectors (l2/).

Synthetic modes (check, write, inputs) use the Python standard library only and
compute every expected value directly from L2-FORMAT.md and KCBS-KEYS-ABI.md.

Differential mode (oracle WORKDIR) checks the vector suite against the project's
existing tools via blackbox.sh:
  - scripts/parse_text_records.py (base grammar, NEVER --extended) on text/ T01..T17
  - scripts/group_text_keys.py (idle_key and solve_group) on l2/ solver vectors

Usage:
  python3 -I -B gen_l2_vectors.py check
  python3 -I -B gen_l2_vectors.py write
  python3 -I -B gen_l2_vectors.py inputs OUTDIR
  python3 -B    gen_l2_vectors.py oracle WORKDIR   (spec/verifier only; needs blackbox.sh)
"""

import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
import kcbsvec as K  # noqa: E402

GPL = 'SPDX-License-Identifier: GPL-2.0-or-later'

# ---------------------------------------------------------------- helpers

IDLE_PREFIX = b'\x68\xf0TextMessage is sending...'
FILL_UNIT = 0xBBBB
FILL_BLOCK = b'\xbb' * 16

ALLOWED_CHARSET_RANGES = (
    (0x0009, 0x000A),
    (0x000D, 0x000D),
    (0x0020, 0x007E),
    (0x00A1, 0x00AC),
    (0x00AE, 0x00FF),
    (0x1100, 0x11FF),
    (0x2010, 0x2027),
    (0x2030, 0x205E),
    (0x2100, 0x2189),
    (0x2460, 0x26FF),
    (0x3001, 0x303F),
    (0x3041, 0x3096),
    (0x3099, 0x30FF),
    (0x3131, 0x318E),
    (0x3200, 0x321E),
    (0x3220, 0x33FF),
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xAC00, 0xD7A3),
    (0xF900, 0xFA6D),
    (0xFA70, 0xFAD9),
    (0xFF01, 0xFF5E),
    (0xFF61, 0xFFBE),
    (0xFFC2, 0xFFC7),
    (0xFFCA, 0xFFCF),
    (0xFFD2, 0xFFD7),
    (0xFFDA, 0xFFDC),
)

ALNUM_CHARSET_RANGES = (
    (0x0030, 0x0039),
    (0x0041, 0x005A),
    (0x0061, 0x007A),
    (0x1100, 0x115E),
    (0x1161, 0x11FF),
    (0x3041, 0x3096),
    (0x30A1, 0x30FA),
    (0x3131, 0x318E),
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xAC00, 0xBBBA),
    (0xBBBC, 0xD7A3),
    (0xF900, 0xFA6D),
    (0xFA70, 0xFAD9),
    (0xFF10, 0xFF19),
    (0xFF21, 0xFF3A),
    (0xFF41, 0xFF5A),
)


def in_ranges(cp, ranges):
    for lo, hi in ranges:
        if lo <= cp <= hi:
            return True
    return False


def f32(x):
    return struct.unpack('<f', struct.pack('<f', float(x)))[0]


def make_text_record(b0_hi, b1_hi, text_bytes, pad_byte=0x00, crc_xor=0, append_fill=True):
    length = len(text_bytes)
    assert length <= 126
    h0 = (b0_hi & 0xF8) | ((length >> 4) & 0x07)
    h1 = ((b1_hi & 0x0F) << 4) | (length & 0x0F)
    body = bytes([h0, h1]) + text_bytes
    crc = K.crc16(body) ^ crc_xor
    raw = body + struct.pack('>H', crc)
    rem = (-len(raw)) % 16
    rec = raw + bytes([pad_byte]) * rem
    final = bool((h0 >> 5) & 1)
    if append_fill and not final:
        rec += FILL_BLOCK
    return rec


def decode_strict_utf16le(raw):
    try:
        text = raw.decode('utf-16-le')
    except UnicodeDecodeError:
        return None
    for ch in text:
        if 0xD800 <= ord(ch) <= 0xDFFF:
            return None
    return text


def check_text_charset(text, length):
    if length < 2:
        return False
    has_alnum = False
    for ch in text:
        cp = ord(ch)
        if cp > 0xFFFF or not in_ranges(cp, ALLOWED_CHARSET_RANGES):
            return False
        if cp != FILL_UNIT and in_ranges(cp, ALNUM_CHARSET_RANGES):
            has_alnum = True
    return has_alnum


def parse_text_buffer(buf, known=None, no_charset_gate=False):
    n = len(buf)
    if known is not None:
        assert len(known) == n
    out = []
    off = 0
    while off + 16 <= n:
        if known is not None and not all(known[off:off + 16]):
            off += 16
            continue
        b0, b1 = buf[off], buf[off + 1]
        length = ((b0 & 7) << 4) | (b1 & 0x0F)
        if length & 1:
            off += 16
            continue
        final = bool((b0 >> 5) & 1)
        base_size = ((length + 4 + 15) // 16) * 16
        rec_size = base_size if final else base_size + 16
        if off + rec_size > n:
            off += 16
            continue
        if known is not None and not all(known[off:off + rec_size]):
            off += 16
            continue
        if any(b != 0 for b in buf[off + length + 4:off + base_size]):
            off += 16
            continue
        exp_crc = K.crc16(buf[off:off + 2 + length])
        got_crc = struct.unpack_from('>H', buf, off + 2 + length)[0]
        if exp_crc != got_crc:
            off += 16
            continue
        if not final:
            if buf[off + base_size:off + base_size + 16] != FILL_BLOCK:
                off += 16
                continue
        else:
            if off + base_size + 16 <= n:
                if known is None or all(known[off + base_size:off + base_size + 16]):
                    if buf[off + base_size:off + base_size + 16] == FILL_BLOCK:
                        off += 16
                        continue
        text = decode_strict_utf16le(buf[off + 2:off + 2 + length])
        if text is None:
            off += 16
            continue
        if not no_charset_gate and not check_text_charset(text, length):
            off += 16
            continue
        utf8 = text.encode('utf-8')
        assert len(utf8) <= 189
        out.append({
            'offset': off,
            'size': rec_size,
            'block_count': rec_size // 16,
            'header0': b0,
            'header1': b1,
            'header_hex': '%02x%02x' % (b0, b1),
            'item_toggle': (b0 >> 7) & 1,
            'final': final,
            'sequence': (b1 >> 4) & 0x0F,
            'body_length': length,
            'utf8_bytes': len(utf8),
            'charset_gated': not no_charset_gate,
            'text': text,
        })
        off += rec_size
    return out


class TextStreamParser:
    """Reference implementation of L2-FORMAT.md section 7.6 incremental parser."""

    def __init__(self, no_charset_gate=False):
        self.no_charset_gate = no_charset_gate
        self.fifo = []  # list of (counter, phase, block16)
        self.expected_counter = None
        self.emitted = []

    def _drain(self, at_eof):
        while self.fifo:
            buf = b''.join(item[2] for item in self.fifo)
            n = len(buf)
            b0, b1 = buf[0], buf[1]
            length = ((b0 & 7) << 4) | (b1 & 0x0F)
            if length & 1:
                self.fifo.pop(0)
                continue
            final = bool((b0 >> 5) & 1)
            base_blocks = (length + 4 + 15) // 16
            req_blocks = base_blocks if final else base_blocks + 1
            if len(self.fifo) < req_blocks:
                if at_eof:
                    self.fifo.pop(0)
                    continue
                break
            base_size = base_blocks * 16
            if any(b != 0 for b in buf[length + 4:base_size]):
                self.fifo.pop(0)
                continue
            exp_crc = K.crc16(buf[:2 + length])
            got_crc = struct.unpack_from('>H', buf, 2 + length)[0]
            if exp_crc != got_crc:
                self.fifo.pop(0)
                continue
            if not final:
                if buf[base_size:base_size + 16] != FILL_BLOCK:
                    self.fifo.pop(0)
                    continue
            else:
                if len(self.fifo) >= base_blocks + 1:
                    if buf[base_size:base_size + 16] == FILL_BLOCK:
                        self.fifo.pop(0)
                        continue
                elif not at_eof:
                    # Wait for lookahead block or segment break
                    break
            text = decode_strict_utf16le(buf[2:2 + length])
            if text is None or (not self.no_charset_gate and not check_text_charset(text, length)):
                self.fifo.pop(0)
                continue
            c0, p0, _ = self.fifo[0]
            utf8 = text.encode('utf-8')
            self.emitted.append({
                'start_counter': c0,
                'start_phase': p0,
                'block_count': req_blocks,
                'size': req_blocks * 16,
                'header0': b0,
                'header1': b1,
                'item_toggle': (b0 >> 7) & 1,
                'final': final,
                'sequence': (b1 >> 4) & 0x0F,
                'body_length': length,
                'utf8_bytes': len(utf8),
                'charset_gated': not self.no_charset_gate,
                'text': text,
            })
            del self.fifo[:req_blocks]

    def stream_break(self):
        self._drain(at_eof=True)
        self.fifo.clear()
        self.expected_counter = None

    def push_group(self, counter, accepted, is_idle, plain_blocks):
        if not accepted or is_idle:
            self.stream_break()
            return
        if self.expected_counter is not None and counter != self.expected_counter:
            self.stream_break()
        self.expected_counter = (counter + 1) & 0xFFFFFFFF
        for p in range(3):
            self.fifo.append((counter, p, plain_blocks[p]))
        self._drain(at_eof=False)

    def flush(self):
        self.stream_break()


# ---------------------------------------------------------------- text/ vectors

def text_cases():
    out = []

    def add(vid, spec, desc, data, known=None, no_gate=False):
        recs = parse_text_buffer(data, known=known, no_charset_gate=no_gate)
        out.append({
            'license': GPL,
            'id': vid,
            'spec': spec,
            'description': desc,
            'kind': 'buffer',
            'no_charset_gate': no_gate,
            'input_hex': data.hex(),
            'known_hex': known.hex() if known is not None else None,
            'expected': {'records': recs},
        })

    r_hello = make_text_record(0x00, 0x0, '안녕'.encode('utf-16-le'))
    add('T01-single-nonfinal', 'L2-FORMAT.md sections 7.1 to 7.5',
        'leading fill block plus one non-final Korean record with trailing fill block',
        FILL_BLOCK + r_hello)

    r_final_a = make_text_record(0x20, 0x4, '첫째'.encode('utf-16-le'))
    r_next_b = make_text_record(0x80, 0x5, '둘째 항목'.encode('utf-16-le'))
    add('T02-carousel-final-sequence', 'L2-FORMAT.md sections 7.2, 7.3 and 7.5',
        'item-final record followed directly by an item-toggled record with sequence 5',
        FILL_BLOCK + r_final_a + r_next_b)

    r_b0bits = make_text_record(0x58, 0x2, ('가' * 55).encode('utf-16-le'))  # L=110, 8+1=9 blocks
    add('T03-b0-bits-and-long-body', 'L2-FORMAT.md section 7.2',
        'header with bits 3, 4 and 6 set and L = 110 bytes across 9 blocks',
        FILL_BLOCK + r_b0bits)

    r_exact12 = make_text_record(0x00, 0x0, '가나다라마바'.encode('utf-16-le'))
    r_exact28 = make_text_record(0x00, 0x1, ('가나다라마바사' * 2).encode('utf-16-le'))
    add('T04-exact-block-zero-pad', 'L2-FORMAT.md sections 7.2 and 7.3',
        'records of L = 12 and L = 28 where header + body + CRC fit exact 16-byte blocks with 0 padding',
        r_exact12 + r_exact28)

    r_badcrc = make_text_record(0x00, 0x0, '오류'.encode('utf-16-le'), crc_xor=1)
    r_badpad = make_text_record(0x00, 0x0, '패딩'.encode('utf-16-le'), pad_byte=0x01)
    add('T05-bad-crc-and-bad-pad', 'L2-FORMAT.md sections 7.3 and 7.5',
        'invalid CRC and non-zero padding are skipped by 16 bytes so a following valid record still parses',
        r_badcrc + r_badpad + r_hello)

    r_nofill_raw = make_text_record(0x00, 0x0, '안녕'.encode('utf-16-le'), append_fill=False)
    add('T06-missing-fill-after-nonfinal', 'L2-FORMAT.md section 7.3',
        'non-final record without a complete trailing 0xBB fill block is rejected',
        r_nofill_raw + (b'\xbb' * 15 + b'\x00') + r_nofill_raw)

    r_f_with_bb = make_text_record(0x20, 0x0, '끝'.encode('utf-16-le')) + FILL_BLOCK
    add('T07-final-followed-by-fill-rejected', 'L2-FORMAT.md section 7.3',
        'item-final record followed by a known 0xBB fill block is rejected under the base grammar',
        r_f_with_bb)

    r_f_eof = make_text_record(0x20, 0x0, '끝'.encode('utf-16-le'))
    add('T08-final-eof-and-partial-tail', 'L2-FORMAT.md section 7.3',
        'item-final record at end of input and another followed by 15 fill bytes both pass',
        r_f_eof + (b'\xbb' * 15) + r_f_eof[:16])

    kb_stream = r_hello + r_f_with_bb + r_exact12
    km = bytearray(b'\x01' * len(kb_stream))
    km[len(r_hello) - 1] = 0        # unknown byte inside trailing fill of first non-final -> rejected
    km[len(r_hello) + 16] = 0       # unknown byte inside 0xBB fill after final record -> final passes!
    add('T09-known-bytes-map', 'L2-FORMAT.md section 7.3',
        'known-bytes map: unknown byte in non-final fill rejects it, while unknown byte in lookahead allows final',
        kb_stream, known=bytes(km))

    mixed_txt = '서울\t25.3℃·News 01\r\n東亞'
    add('T10-charset-gate-hangul-ascii-hanja-units', 'L2-FORMAT.md section 7.4',
        'mixed Hangul, tab, ASCII digits/letters, U+2103 Celsius, middle dot, CR+LF and Hanja pass charset gate',
        make_text_record(0x00, 0x0, mixed_txt.encode('utf-16-le')))

    bad_gate_parts = b''.join([
        make_text_record(0x00, 0x0, b''),
        make_text_record(0x00, 0x0, '      '.encode('utf-16-le')),
        make_text_record(0x00, 0x0, '\r\n'.encode('utf-16-le')),
        make_text_record(0x00, 0x0, '....'.encode('utf-16-le')),
        make_text_record(0x00, 0x0, '가\u00a0나'.encode('utf-16-le')),
        make_text_record(0x00, 0x0, '가\u321f나'.encode('utf-16-le')),
        make_text_record(0x00, 0x0, '\ubbbb'.encode('utf-16-le')),
        make_text_record(0x00, 0x0, '가\ubbbb'.encode('utf-16-le')),
    ])
    add('T11-charset-gate-rejects-and-ubbbb-pair', 'L2-FORMAT.md section 7.4',
        'charset gate rejects empty, spaces/CR+LF/punctuation-only, U+00A0, U+321F and lone U+BBBB while allowing 가+U+BBBB',
        bad_gate_parts)

    koryo_item_open = make_text_record(0x40, 0xF, ('가' * 46).encode('utf-16-le'))  # L=92 with 0x45 0xFC? Wait 0x45 0xFC: b0=0x45 (L>>4=5 -> 80), b1=0xFC (L&0xF=12 -> L=92)
    assert koryo_item_open[0] == 0x45 and koryo_item_open[1] == 0xFC
    # Use punct/empty invalid meta vs U+3000 + trailing fill after final; note: valid UTF-16LE with U+3000 fails default gate,
    # final+fill fails lookahead, and 0x45 0xFC with bad L/meta/spaces fails without KoryoFront metadata parser -> make 0x45 0xFC with U+3000 indent so it fails default gate cleanly
    koryo_open_stream = make_text_record(0x40, 0xF, ('\u3000' + '가' * 45).encode('utf-16-le'))
    add('T12-koryofront-extended-excluded', 'L2-FORMAT.md sections 1, 7.3 and 7.4',
        'KoryoFront --extended forms (U+3000 indent and final+fill) produce zero records in layer L2',
        make_text_record(0x00, 0x0, '가\u3000나'.encode('utf-16-le')) + r_f_with_bb + koryo_open_stream)

    unpaired_surr = make_text_record(0x00, 0x0, struct.pack('<HH', 0xAC00, 0xD800))
    ng_stream = (make_text_record(0x00, 0x0, b'')
                 + make_text_record(0x00, 0x0, '\ubbbb'.encode('utf-16-le'))
                 + make_text_record(0x00, 0x0, '😀'.encode('utf-16-le'))
                 + unpaired_surr)
    add('T13-no-charset-gate-flag', 'L2-FORMAT.md section 7.4',
        'KCBS_TEXT_NO_CHARSET_GATE admits empty, lone U+BBBB and emoji while rejecting unpaired UTF-16 surrogate',
        ng_stream, no_gate=True)

    r_max_f = make_text_record(0x20, 0x0, ('가' * 63).encode('utf-16-le'))
    r_max_nf = make_text_record(0x00, 0x0, ('가' * 63).encode('utf-16-le'))
    add('T14-max-length-and-utf8', 'L2-FORMAT.md section 7.2 and 7.4',
        'maximum L = 126 produces 189 UTF-8 bytes in 9 blocks (final) and 10 blocks (non-final)',
        r_max_nf + r_max_f)

    inner = make_text_record(0x20, 0x5, '안녕'.encode('utf-16-le'))
    outer = make_text_record(0x00, 0x0, ('가' * 7).encode('utf-16-le') + inner)
    add('T15-nested-record-advance', 'L2-FORMAT.md section 7.5',
        'scanner advances by record_size and does not re-parse a nested header inside an accepted body',
        outer, no_gate=True)

    add('T16-unaligned-trailing-bytes', 'L2-FORMAT.md sections 7.1 and 7.3',
        'unaligned 20-byte tail keeps a leading 16-byte final record and skips trailing partial bytes',
        r_f_eof + b'\x11\x22\x33\x44' + r_nofill_raw + b'\xbb\xbb\xbb\xbb')

    # Craft odd L=3 (invalid) before valid record
    odd_body = b'\x00\x03\x41\x00\x42'
    odd_raw = odd_body + struct.pack('>H', K.crc16(odd_body)) + bytes(9) + FILL_BLOCK
    add('T17-odd-length-rejected', 'L2-FORMAT.md section 7.2',
        'record with odd length L = 3 is rejected even when CRC, zero padding and fill match',
        odd_raw + r_hello)

    # T18: incremental streaming across groups with wrap, gap lookahead release, and idle break
    st_parser = TextStreamParser()
    msg1 = make_text_record(0x00, 0x2, '속보'.encode('utf-16-le'))  # 32 bytes (2 blocks)
    msg2_blocks = make_text_record(0x20, 0x3, '완료'.encode('utf-16-le'))  # 16 bytes (1 block, final=1)
    g_seq = [
        {'counter': 0xFFFFFFFF, 'accepted': True, 'idle': False,
         'plain_blocks': [msg1[0:16].hex(), msg1[16:32].hex(), msg2_blocks[0:16].hex()]},
        {'counter': 0x00000000, 'accepted': True, 'idle': False,
         'plain_blocks': [(b'\x11' * 16).hex(), make_text_record(0x00, 0x0, '계속'.encode('utf-16-le'))[0:16].hex(), FILL_BLOCK.hex()]},
        {'counter': 0x00000001, 'accepted': True, 'idle': False,
         'plain_blocks': [FILL_BLOCK.hex(), make_text_record(0x20, 0x4, '경계'.encode('utf-16-le')).hex(), (b'\x22' * 16).hex()]},
        {'counter': 0x00000001, 'accepted': True, 'idle': False,
         'plain_blocks': [FILL_BLOCK.hex(), make_text_record(0x20, 0x9, '중복무시'.encode('utf-16-le')).hex(), (b'\x33' * 16).hex()]},
        {'counter': 0x00000002, 'accepted': False, 'idle': False,
         'plain_blocks': [bytes(16).hex(), bytes(16).hex(), bytes(16).hex()]},
        {'counter': 0x00000005, 'accepted': True, 'idle': False,
         'plain_blocks': [FILL_BLOCK.hex(), FILL_BLOCK.hex(), make_text_record(0x20, 0x7, '마감'.encode('utf-16-le')).hex()]},
        {'counter': 0x00000006, 'accepted': True, 'idle': True,
         'plain_blocks': [(b'\xff' * 16).hex(), IDLE_PREFIX[:16].hex(), (IDLE_PREFIX[16:] + struct.pack('>H', K.crc16(IDLE_PREFIX)) + b'\x00\x00\x00').hex()]},
    ]
    for entry in g_seq:
        st_parser.push_group(entry['counter'], entry['accepted'], entry['idle'],
                             [bytes.fromhex(x) for x in entry['plain_blocks']])
    st_parser.flush()
    out.append({
        'license': GPL,
        'id': 'T18-streaming-groups',
        'spec': 'L2-FORMAT.md section 7.6; KCBS-KEYS-ABI.md section 4',
        'description': 'incremental sliding parser across 32-bit counter wrap, duplicate group break, unaccepted gap and idle flush',
        'kind': 'stream',
        'no_charset_gate': False,
        'groups': g_seq,
        'expected': {'events': st_parser.emitted},
    })
    return out


# ---------------------------------------------------------------- KMTK & solver

def build_kmtk(lp_unit, lp_unit0, vocab_index, pmi_rows, fill_idx=1, pad_idx=2):
    V = len(pmi_rows)
    assert V >= 3
    assert len(lp_unit) == 65536 and len(lp_unit0) == 65536 and len(vocab_index) == 65536
    assert vocab_index[FILL_UNIT] == fill_idx and vocab_index[0] == pad_idx
    lp_u = [f32(x) for x in lp_unit]
    lp_u0 = [f32(x) for x in lp_unit0]
    row_default = []
    row_ptr = [0]
    col_idx = []
    vals = []
    dense_bytes = bytearray()
    for r in range(V):
        row = [f32(x) for x in pmi_rows[r]]
        assert len(row) == V
        for x in row:
            dense_bytes += struct.pack('<f', x)
        counts = {}
        for x in row:
            counts[x] = counts.get(x, 0) + 1
        d = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
        row_default.append(d)
        for c, x in enumerate(row):
            if x != d:
                col_idx.append(c)
                vals.append(x)
        row_ptr.append(len(col_idx))
    nnz = len(vals)
    pmi_digest = hashlib.sha256(bytes(dense_bytes)).digest()
    hdr_zero = struct.pack(
        '<4sHHHHHHII32sII',
        b'KMTK', 1, 0, V, fill_idx, pad_idx, 0, nnz, 0, pmi_digest, 0, 0
    )
    body = bytearray()
    body += struct.pack('<65536f', *lp_u)
    body += struct.pack('<65536f', *lp_u0)
    body += struct.pack('<65536H', *vocab_index)
    body += struct.pack('<%df' % V, *row_default)
    body += struct.pack('<%dI' % (V + 1), *row_ptr)
    if nnz:
        body += struct.pack('<%dH' % nnz, *col_idx)
        body += struct.pack('<%df' % nnz, *vals)
    crc = zlib.crc32(hdr_zero + body) & 0xFFFFFFFF
    hdr = hdr_zero[:56] + struct.pack('<I', crc) + hdr_zero[60:]
    raw = hdr + body
    assert len(raw) == 655428 + 8 * V + 6 * nnz
    return bytes(raw), {
        'vocab_size': V,
        'fill_idx': fill_idx,
        'pad_idx': pad_idx,
        'nnz': nnz,
        'pmi_sha256': pmi_digest.hex(),
        'kmtk_sha256': hashlib.sha256(raw).hexdigest(),
        'bytes': len(raw),
    }


def make_synthetic_model():
    """Build a small deterministic KMTK v1 model (V = 10) with zero score ties."""
    # Vocab: 0=OOV, 1=FILL(0xBBBB), 2=PAD(0), 3='가', 4='나', 5='다', 6='라', 7=' ', 8=0x0400(hdr), 9=0x1020
    V = 10
    toks = {0xBBBB: 1, 0x0000: 2, 0xAC00: 3, 0xB098: 4, 0xB2E4: 5, 0xB77C: 6, 0x0020: 7, 0x0400: 8, 0x1020: 9}
    vocab_index = [toks.get(u, 0) for u in range(65536)]
    lp_unit = [f32(-14.0 - (((u * 40503 + 12345) & 0xFFFF) / 16384.0)) for u in range(65536)]
    for d in range(240):
        u = 0x5000 + d * 17
        assert u not in toks
        lp_unit[u] = f32(-4.0 - d / 32.0)
    lp_unit[0xBBBB] = f32(-2.1)
    lp_unit[0x0000] = f32(-3.2)
    lp_unit[0xAC00] = f32(-2.3)
    lp_unit[0xB098] = f32(-2.6)
    lp_unit[0xB2E4] = f32(-2.9)
    lp_unit[0xB77C] = f32(-3.4)
    lp_unit[0x0020] = f32(-3.7)
    lp_unit[0x0400] = f32(-8.0)
    lp_unit[0x1020] = f32(-7.5)
    lp_unit0 = list(lp_unit)
    lp_unit0[0x0400] = f32(-1.8)
    lp_unit0[0x1020] = f32(-2.0)

    pmi = [[f32(-0.05) for _ in range(V)] for _ in range(V)]
    for i in range(V):
        pmi[i][0] = f32(0.0)
        pmi[0][i] = f32(0.0)
    for i in range(V):
        pmi[1][i] = f32(-30.0)
        pmi[i][1] = f32(-30.0)
    pmi[1][1] = f32(0.0)
    for i in range(V):
        pmi[2][i] = f32(-30.0)
        pmi[i][2] = f32(0.0)
    pmi[2][2] = f32(0.0)
    # Distinct forward bigram preferences matching '가나 다라...' and header->'가'
    pairs = {
        (8, 3): 4.5, (9, 3): 4.0, (3, 4): 4.8, (4, 7): 4.2, (7, 5): 4.1,
        (5, 6): 4.6, (6, 3): 3.9, (4, 5): 3.5, (5, 7): 3.2, (7, 3): 3.7,
        (3, 7): 2.8,
    }
    for (r, c), v in pairs.items():
        pmi[r][c] = f32(v)
    return lp_unit, lp_unit0, vocab_index, pmi


def solve_group_ref(tails, lp_unit, lp_unit0, vocab_index, pmi_rows, present_mask=7, beam=192, cycle_beam=32,
                    prev_unit=None, next_unit=None, fill_idx=1, pad_idx=2):
    if present_mask == 7:
        k_idle = bytes(tails[0][i] ^ 0xFF for i in range(16))
        msg = bytes(tails[1][i] ^ k_idle[i] for i in range(16)) + bytes(tails[2][i] ^ k_idle[i] for i in range(16))
        n = len(IDLE_PREFIX)
        if msg[:n] == IDLE_PREFIX and K.crc16(msg[:n]) == struct.unpack_from('>H', msg, n)[0]:
            return {
                'ks': k_idle.hex(),
                'provenance': 'idle',
                'score': None,
                'margin5': None,
                'margin8': None,
                'column_margin': [None] * 8,
            }

    def cross_pmi(r, c):
        if r in (fill_idx, pad_idx) or c in (fill_idx, pad_idx):
            return 0.0
        return float(pmi_rows[r][c])

    phases = [p for p in range(3) if (present_mask >> p) & 1]
    assert phases
    tu = [[tails[p][2 * u] | (tails[p][2 * u + 1] << 8) for u in range(8)] for p in range(3)]
    cand = []
    emis = []
    for u in range(8):
        lp = lp_unit0 if u == 0 else lp_unit
        vi_prev = vocab_index[prev_unit] if (u == 0 and prev_unit is not None and (present_mask & 1)) else None
        vi_next = vocab_index[next_unit] if (u == 7 and next_unit is not None and (present_mask & 4)) else None
        scores = []
        for k in range(65536):
            s = 0.0
            for p in phases:
                s = f32(s + lp[k ^ tu[p][u]])
            if vi_prev is not None:
                s = f32(s + f32(cross_pmi(vi_prev, vocab_index[k ^ tu[0][0]])))
            if vi_next is not None:
                s = f32(s + f32(cross_pmi(vocab_index[k ^ tu[2][7]], vi_next)))
            scores.append((s, -k, k))
        scores.sort(reverse=True)
        # Ensure clean separation at top-beam boundary so NumPy argpartition matches identically
        assert scores[beam - 1][0] > scores[beam][0], 'tie at beam boundary col=%d' % u
        top = scores[:beam]
        cand.append([x[2] for x in top])
        emis.append([float(x[0]) for x in top])

    trans = []
    for u in range(1, 8):
        mat = [[0.0] * beam for _ in range(beam)]
        for i in range(beam):
            for j in range(beam):
                acc = 0.0
                for p in phases:
                    r = vocab_index[tu[p][u - 1] ^ cand[u - 1][i]]
                    c = vocab_index[tu[p][u] ^ cand[u][j]]
                    acc += float(pmi_rows[r][c])
                mat[i][j] = acc
        trans.append(mat)

    cross = [[0.0] * beam for _ in range(beam)]
    for p in (0, 1):
        if ((present_mask >> p) & 1) and ((present_mask >> (p + 1)) & 1):
            for i in range(beam):
                r = vocab_index[tu[p][7] ^ cand[7][i]]
                for j in range(beam):
                    c = vocab_index[tu[p + 1][0] ^ cand[0][j]]
                    cross[i][j] += cross_pmi(r, c)

    bwd = [0.0] * beam
    for u in range(7, 0, -1):
        nb = []
        for i in range(beam):
            nb.append(max(trans[u - 1][i][j] + emis[u][j] + bwd[j] for j in range(beam)))
        bwd = nb
    max_cross0 = [max(cross[i][j] for i in range(beam)) for j in range(beam)]
    chain0 = [(emis[0][j] + bwd[j] + max_cross0[j], -j, j) for j in range(beam)]
    chain0.sort(reverse=True)
    starts = [x[2] for x in chain0[:cycle_beam]]

    maxmarg = [[float('-inf')] * beam for _ in range(8)]
    best_total = float('-inf')
    best_idx = None
    for i0 in starts:
        fwd = [[float('-inf')] * beam]
        fwd[0][i0] = emis[0][i0]
        args = []
        for u in range(1, 8):
            row = []
            arow = []
            for j in range(beam):
                best_i = 0
                best_v = fwd[u - 1][0] + trans[u - 1][0][j]
                for i in range(1, beam):
                    v = fwd[u - 1][i] + trans[u - 1][i][j]
                    if v > best_v:
                        best_v = v
                        best_i = i
                row.append(best_v + emis[u][j])
                arow.append(best_i)
            fwd.append(row)
            args.append(arow)
        bw = [None] * 8
        bw[7] = [cross[i][i0] for i in range(beam)]
        for u in range(6, -1, -1):
            bw[u] = [max(trans[u][i][j] + emis[u + 1][j] + bw[u + 1][j] for j in range(beam)) for i in range(beam)]
        for u in range(8):
            for i in range(beam):
                v = fwd[u][i] + bw[u][i]
                if v > maxmarg[u][i]:
                    maxmarg[u][i] = v
        best_end = 0
        best_last = fwd[7][0] + cross[0][i0]
        for i in range(1, beam):
            v = fwd[7][i] + cross[i][i0]
            if v > best_last:
                best_last = v
                best_end = i
        idx = [best_end]
        for u in range(7, 0, -1):
            idx.append(args[u - 1][idx[-1]])
        idx.reverse()
        if best_idx is None or best_last > best_total:
            best_total = best_last
            best_idx = idx

    ks = bytearray(16)
    col_m = []
    for u in range(8):
        bi = best_idx[u]
        k = cand[u][bi]
        ks[2 * u] = k & 0xFF
        ks[2 * u + 1] = k >> 8
        second = max(maxmarg[u][j] for j in range(beam) if j != bi)
        col_m.append(f32(maxmarg[u][bi] - second))
    return {
        'ks': bytes(ks).hex(),
        'provenance': 'text',
        'score': best_total,
        'margin5': min(col_m[:6]),
        'margin8': min(col_m),
        'column_margin': col_m,
    }


def eval_accept_ref(present_mask, prov, margin5, margin8, accept_margin, audit_flags):
    if present_mask != 7:
        return 0, 0, 0  # INCOMPLETE
    if audit_flags < -1:
        return 2, 0, 0  # AUDIT_ERROR
    if audit_flags > 0:
        return 3, 0, 0  # AUDIT_FAILED
    is_idle = (prov == 2)
    m5_ok = is_idle or (margin5 is not None and not math.isnan(margin5) and f32(margin5) >= f32(accept_margin))
    if not m5_ok:
        return 4, 0, 0  # LOW_MARGIN
    if audit_flags == -1:
        return 1, 0, 0  # NO_AUDIT
    m8_ok = is_idle or (margin8 is not None and not math.isnan(margin8) and f32(margin8) >= f32(accept_margin))
    return 5, 1, (1 if m8_ok else 0)  # ACCEPTED


# ---------------------------------------------------------------- l2/ vectors

def l2_cases():
    out = []

    # L201: idle message + CRC
    ks_idle = K.stream('l2/idle-key', 16)
    p0 = b'\xff' * 16
    p12 = IDLE_PREFIX + struct.pack('>H', K.crc16(IDLE_PREFIX)) + b'\x00\x00\x00'
    tails_idle = [bytes(a ^ b for a, b in zip(pt, ks_idle)) for pt in (p0, p12[:16], p12[16:32])]
    tails_bad_crc = list(tails_idle)
    tails_bad_crc[2] = tails_bad_crc[2][:-4] + bytes([tails_bad_crc[2][-4] ^ 1]) + tails_bad_crc[2][-3:]
    out.append({
        'license': GPL,
        'id': 'L201-idle-message',
        'spec': 'L2-FORMAT.md section 3; KCBS-KEYS-ABI.md section 6',
        'description': 'idle message detection recovers the 16-byte key and rejects a corrupted idle CRC',
        'cases': [
            {'name': 'valid_idle', 'tails_hex': [t.hex() for t in tails_idle],
             'expected': {'is_idle': True, 'ks_hex': ks_idle.hex()}},
            {'name': 'bad_idle_crc', 'tails_hex': [t.hex() for t in tails_bad_crc],
             'expected': {'is_idle': False}},
        ],
    })

    # L202: Rule LA and Rule RF truth table
    la_rows = []
    # (name, mask, prov (1=text,2=idle), margin5, margin8, audit_flags)
    matrix = [
        ('incomplete_no_accept', 0b101, 1, 8.0, 8.0, 0),
        ('complete_no_audit', 0b111, 1, 9.0, 9.0, -1),
        ('idle_no_audit', 0b111, 2, None, None, -1),
        ('low_margin_without_audit', 0b111, 1, 2.0, 2.0, -1),
        ('audit_error_code', 0b111, 1, 9.0, 9.0, -5),
        ('audit_failed_low_margin_priority', 0b111, 1, 2.0, 2.0, 3),
        ('idle_audit_failed', 0b111, 2, None, None, 1),
        ('low_margin_4_999999', 0b111, 1, 4.999999, 4.999999, 0),
        ('accepted_m8lo_exact_5', 0b111, 1, 5.0, 4.999999, 0),
        ('accepted_m8hi_exact_5', 0b111, 1, 6.2, 5.0, 0),
        ('accepted_idle', 0b111, 2, None, None, 0),
    ]
    for nm, mask, prov, m5, m8, af in matrix:
        dec, acc, m8u = eval_accept_ref(mask, prov, m5, m8, 5.0, af)
        la_rows.append({
            'name': nm,
            'input': {'present_mask': mask, 'provenance': prov, 'margin5': m5, 'margin8': m8,
                      'accept_margin': 5.0, 'audit_flags': af},
            'expected': {'decision': dec, 'accepted': acc, 'm8_usable': m8u},
        })
    out.append({
        'license': GPL,
        'id': 'L202-rule-la-and-rule-rf',
        'spec': 'L2-FORMAT.md section 5; KCBS-KEYS-ABI.md section 6',
        'description': 'Rule LA key acceptance precedence, float32 5.0 boundary and Rule RF M8-usable gating',
        'cases': la_rows,
    })

    # L203: unmasking role 0 and opt-in role-1 partial j=0..4
    words_in = [bytes([w & 0xFF]) + K.stream('l2/w/%d' % w, 32) for w in range(60)]
    states_in = [2] * 60
    masks_in = [(1 << 33) - 1] * 60
    ks = K.stream('l2/unmask-key', 16)

    audit_slots = []
    audit_bfi = []
    for w in range(60):
        if w % 4 == 0:
            wb = bytearray(words_in[w])
            for j in range(11):
                wb[1 + 3 * j] ^= ks[j]
            audit_slots.append(bytes(wb))
            audit_bfi.append(0)
        else:
            audit_slots.append(bytes(33))
            audit_bfi.append(1)

    words_after_r0 = [bytearray(w) for w in words_in]
    states_after_r0 = list(states_in)
    for w in range(0, 60, 4):
        for j in range(11):
            words_after_r0[w][1 + 3 * j] ^= ks[j]
        states_after_r0[w] = 1
    words_after_r1 = [bytearray(w) for w in words_after_r0]
    for w in range(1, 60, 4):
        for j in range(5):
            words_after_r1[w][1 + 3 * j] ^= ks[11 + j]

    out.append({
        'license': GPL,
        'id': 'L203-unmasking-role0-and-role1-partial',
        'spec': 'L2-FORMAT.md section 6; KCBS-KEYS-ABI.md section 6',
        'description': 'isolated role-0 audit slot layout, role-0 full unmasking and opt-in partial role-1 unmasking',
        'input': {
            'ks_hex': ks.hex(),
            'words_hex': [w.hex() for w in words_in],
            'states': states_in,
            'known_masks': masks_in,
        },
        'expected': {
            'audit_frames_sha256': hashlib.sha256(b''.join(audit_slots)).hexdigest(),
            'audit_bfi': audit_bfi,
            'after_role0': {
                'exact_count': 15,
                'words_sha256': hashlib.sha256(b''.join(bytes(x) for x in words_after_r0)).hexdigest(),
                'states': states_after_r0,
            },
            'after_role1_partial': {
                'partial_words': 15,
                'unmasked_bytes': 75,
                'words_sha256': hashlib.sha256(b''.join(bytes(x) for x in words_after_r1)).hexdigest(),
                'states': states_after_r0,  # role-1 states stay 2 (MASKED_UNKNOWN), never 1
            },
        },
    })

    # L204: KMTK container validation
    lp_u, lp_u0, vi, pmi = make_synthetic_model()
    kmtk_raw, kmtk_meta = build_kmtk(lp_u, lp_u0, vi, pmi)
    bad_magic = b'BAD!' + kmtk_raw[4:]
    bad_ver = kmtk_raw[:4] + struct.pack('<H', 2) + kmtk_raw[6:]
    bad_res = bytearray(kmtk_raw); bad_res[6] = 1
    crc_zero = bad_res  # recompute valid crc for nonzero flags so flags triggers KCBS_E_FORMAT specifically
    crc_flags = zlib.crc32(crc_zero[:56] + b'\x00\x00\x00\x00' + crc_zero[60:]) & 0xFFFFFFFF
    bad_flags = bytes(crc_zero[:56]) + struct.pack('<I', crc_flags) + bytes(crc_zero[60:])
    bad_crc = bytearray(kmtk_raw); bad_crc[56] ^= 0xFF
    # Flip a vocab_index entry at 0xBBBB to wrong fill index and fix CRC so vocab_index check triggers
    bad_fill_arr = bytearray(kmtk_raw)
    vi_base = 64 + 65536 * 4 + 65536 * 4
    struct.pack_into('<H', bad_fill_arr, vi_base + 2 * 0xBBBB, 0)
    struct.pack_into('<I', bad_fill_arr, 56, zlib.crc32(bad_fill_arr[:56] + b'\x00\x00\x00\x00' + bad_fill_arr[60:]) & 0xFFFFFFFF)
    out.append({
        'license': GPL,
        'id': 'L204-kmtk-container-checks',
        'spec': 'L2-FORMAT.md section 4.1; KCBS-KEYS-ABI.md section 2',
        'description': 'valid tiny synthetic KMTK v1 container and malformed variants rejected with KCBS_E_FORMAT (-6)',
        'valid_kmtk_hex': kmtk_raw.hex(),
        'expected_info': kmtk_meta,
        'invalid_cases': [
            {'name': 'truncated', 'hex': kmtk_raw[:64].hex(), 'expected_code': -6},
            {'name': 'bad_magic', 'hex': bad_magic.hex(), 'expected_code': -6},
            {'name': 'bad_version', 'hex': bad_ver.hex(), 'expected_code': -6},
            {'name': 'nonzero_flags', 'hex': bad_flags.hex(), 'expected_code': -6},
            {'name': 'bad_crc32', 'hex': bytes(bad_crc).hex(), 'expected_code': -6},
            {'name': 'wrong_fill_mapping', 'hex': bytes(bad_fill_arr).hex(), 'expected_code': -6},
        ],
    })

    # L205: synthetic solve_group + causal prev_unit (R_complete) against tiny KMTK model
    # Plaintext blocks matching model vocab: hdr=0x0400, text '가나다라 가나다' etc.
    def units_to_bytes(u8):
        return b''.join(struct.pack('<H', u) for u in u8)

    pt_g1 = [
        units_to_bytes([0x0400, 0xAC00, 0xB098, 0x0020, 0xB2E4, 0xB77C, 0xAC00, 0xB098]),
        units_to_bytes([0x0020, 0xB2E4, 0xB77C, 0xAC00, 0xB098, 0x0020, 0xB2E4, 0xB77C]),
        units_to_bytes([0xBBBB, 0xBBBB, 0xBBBB, 0xBBBB, 0xBBBB, 0xBBBB, 0xBBBB, 0xAC00]),
    ]
    pt_g2 = [
        units_to_bytes([0xB098, 0x0020, 0xB2E4, 0xB77C, 0xAC00, 0xB098, 0x0020, 0xB2E4]),
        units_to_bytes([0xB77C, 0xAC00, 0xB098, 0x0020, 0xB2E4, 0xB77C, 0xAC00, 0xB098]),
        units_to_bytes([0x0020, 0xB2E4, 0xB77C, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000]),
    ]
    ks1 = K.stream('l2/solve/k1', 16)
    ks2 = K.stream('l2/solve/k2', 16)
    tails1 = [bytes(a ^ b for a, b in zip(pt_g1[p], ks1)) for p in range(3)]
    tails2 = [bytes(a ^ b for a, b in zip(pt_g2[p], ks2)) for p in range(3)]
    res1_pass1 = solve_group_ref(tails1, lp_u, lp_u0, vi, pmi, present_mask=7, beam=8, cycle_beam=4)
    assert res1_pass1['ks'] == ks1.hex()
    prev_u_from_g1 = 0xAC00  # phase 2 unit 7 of pt_g1 under ks1
    res2_noprev = solve_group_ref(tails2, lp_u, lp_u0, vi, pmi, present_mask=7, beam=192, cycle_beam=32)
    res2_prev = solve_group_ref(tails2, lp_u, lp_u0, vi, pmi, present_mask=7, beam=192, cycle_beam=32,
                                prev_unit=prev_u_from_g1)
    assert res2_noprev['ks'] == ks2.hex() and res2_prev['ks'] == ks2.hex()
    res1_partial = solve_group_ref(tails1, lp_u, lp_u0, vi, pmi, present_mask=0b011, beam=10, cycle_beam=4)
    assert res1_partial['ks'] == ks1.hex()
    assert res1_partial['margin8'] > 0.0
    out.append({
        'license': GPL,
        'id': 'L205-tiny-model-solve-and-prev-unit',
        'spec': 'L2-FORMAT.md sections 4.1 to 4.3; KCBS-KEYS-ABI.md section 6',
        'description': 'single-group Viterbi solve (beam 8 and default beam 192), partial mask 0b011 and causal R_complete prev_unit',
        'kmtk_info': kmtk_meta,
        'cases': [
            {'name': 'g1_beam8_no_ctx', 'present_mask': 7, 'beam': 8, 'cycle_beam': 4,
             'has_prev_unit': False, 'prev_unit': 0, 'has_next_unit': False, 'next_unit': 0,
             'tails_hex': [t.hex() for t in tails1], 'expected': res1_pass1},
            {'name': 'g1_partial_mask3', 'present_mask': 3, 'beam': 10, 'cycle_beam': 4,
             'has_prev_unit': False, 'prev_unit': 0, 'has_next_unit': False, 'next_unit': 0,
             'tails_hex': [t.hex() for t in tails1], 'expected': res1_partial},
            {'name': 'g2_default_beam192_no_ctx', 'present_mask': 7, 'beam': 192, 'cycle_beam': 32,
             'has_prev_unit': False, 'prev_unit': 0, 'has_next_unit': False, 'next_unit': 0,
             'tails_hex': [t.hex() for t in tails2], 'expected': res2_noprev},
            {'name': 'g2_default_beam192_with_prev', 'present_mask': 7, 'beam': 192, 'cycle_beam': 32,
             'has_prev_unit': True, 'prev_unit': prev_u_from_g1, 'has_next_unit': False, 'next_unit': 0,
             'tails_hex': [t.hex() for t in tails2], 'expected': res2_prev},
        ],
    })

    return out


# ---------------------------------------------------------------- io / CLI

def build():
    return {'text': text_cases(), 'l2': l2_cases()}


def check(sets):
    assert K.crc16(IDLE_PREFIX) == 0x9DCE
    assert len(sets['text']) == 18
    assert len(sets['l2']) == 5
    for name, vs in sets.items():
        print('%-7s %d vectors' % (name, len(vs)))


def files_of(name, vs):
    out = {}
    index = []
    for v in vs:
        data = (json.dumps(v, indent=1, ensure_ascii=False) + '\n').encode('utf-8')
        out[v['id'] + '.json'] = data
        index.append({'id': v['id'], 'description': v['description'], 'spec': v['spec'],
                      'sha256': hashlib.sha256(data).hexdigest()})
    out['INDEX.json'] = (json.dumps({'license': GPL, 'generator': 'gen_l2_vectors.py', 'vectors': index}, indent=1,
                                    ensure_ascii=False) + '\n').encode('utf-8')
    return out


def compare(sets):
    bad = 0
    for name, vs in sets.items():
        d = os.path.join(HERE, name)
        built = files_of(name, vs)
        stored = set(f for f in os.listdir(d) if f.endswith('.json')) if os.path.isdir(d) else set()
        differ = 0
        for fname, data in built.items():
            path = os.path.join(d, fname)
            if not os.path.exists(path) or open(path, 'rb').read() != data:
                differ += 1
                print('%s/%s: differs from the built file or is missing' % (name, fname))
        extra = stored - set(built)
        for fname in sorted(extra):
            print('%s/%s: stored but not built' % (name, fname))
        bad += differ + len(extra)
        print('%-7s %d files compared, %d differ or are missing, %d extra' % (name, len(built), differ, len(extra)))
    return bad


def write(sets):
    for name, vs in sets.items():
        d = os.path.join(HERE, name)
        os.makedirs(d, exist_ok=True)
        for fname, data in files_of(name, vs).items():
            with open(os.path.join(d, fname), 'wb') as f:
                f.write(data)
        print('wrote %d vectors to %s' % (len(vs), os.path.relpath(d, HERE)))


def write_inputs(outdir):
    if os.path.exists(outdir):
        raise SystemExit('OUTDIR already exists: %s' % outdir)
    os.makedirs(outdir)
    lp_u, lp_u0, vi, pmi = make_synthetic_model()
    kmtk_raw, kmtk_meta = build_kmtk(lp_u, lp_u0, vi, pmi)
    p = os.path.join(outdir, 'tiny-model.kmtk')
    with open(p, 'wb') as f:
        f.write(kmtk_raw)
    meta_path = os.path.join(outdir, 'meta.json')
    with open(meta_path, 'wb') as f:
        f.write((json.dumps(kmtk_meta, indent=1) + '\n').encode('utf-8'))
    print('wrote tiny-model.kmtk (%d bytes, sha256 %s)' % (len(kmtk_raw), kmtk_meta['kmtk_sha256']))


def run_oracle(workdir):
    if os.path.exists(workdir):
        raise SystemExit('WORKDIR already exists: %s' % workdir)
    os.makedirs(workdir)
    bb = os.path.join(HERE, 'blackbox.sh')
    parser = os.path.join(REPO_ROOT, 'scripts', 'parse_text_records.py')
    sets = build()
    check(sets)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')

    # 1. Differential check of text/ T01..T17 against scripts/parse_text_records.py (NO --extended)
    text_dir = os.path.join(workdir, 'text')
    os.makedirs(text_dir)
    mismatches = 0
    for v in sets['text']:
        if v['kind'] != 'buffer':
            continue
        vd = os.path.join(text_dir, v['id'])
        os.makedirs(vd)
        inp = os.path.join(vd, 'in.bin')
        with open(inp, 'wb') as f:
            f.write(bytes.fromhex(v['input_hex']))
        cmd = [bb, os.path.join(vd, 'log'), '/usr/bin/python3', '-B', parser, inp]
        if v['known_hex'] is not None:
            kp = os.path.join(vd, 'known.bin')
            with open(kp, 'wb') as f:
                f.write(bytes.fromhex(v['known_hex']))
            cmd += ['--known-bytes', kp]
        if v['no_charset_gate']:
            cmd += ['--no-charset-gate']
        p_text = subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=False, capture_output=True, text=True)
        st_text = open(os.path.join(vd, 'log', 'status.txt'), 'r', encoding='utf-8').read().strip()
        exp_st = '0' if v['expected']['records'] else '1'
        if p_text.returncode != 0 or st_text != exp_st:
            print('TEXT ORACLE ERROR %s: rc=%d status=%s exp_st=%s' % (v['id'], p_text.returncode, st_text, exp_st))
            mismatches += 1
            continue
        raw_out = open(os.path.join(vd, 'log', 'stdout.txt'), 'r', encoding='utf-8').read()
        got = [json.loads(line) for line in raw_out.splitlines() if line.strip()]
        exp = v['expected']['records']
        if len(got) != len(exp):
            print('TEXT MISMATCH %s: oracle n=%d != exp n=%d' % (v['id'], len(got), len(exp)))
            mismatches += 1
            continue
        for g, e in zip(got, exp):
            ok = (
                g['offset'] == e['offset']
                and g['size'] == e['size']
                and g['header_hex'] == e['header_hex']
                and g['item_toggle'] == e['item_toggle']
                and g['final'] == e['final']
                and g['sequence'] == e['sequence']
                and g['body_length'] == e['body_length']
                and g['text'] == e['text']
            )
            if not ok:
                print('TEXT MISMATCH %s: got=%s exp=%s' % (v['id'], g, e))
                mismatches += 1

    # 2. Differential check of L201 & L205 against scripts/group_text_keys.py via blackbox.sh
    l2_dir = os.path.join(workdir, 'l2')
    os.makedirs(l2_dir)
    l2_req = {
        'idle_cases': [v for v in sets['l2'] if v['id'] == 'L201-idle-message'][0]['cases'],
        'solve_cases': [v for v in sets['l2'] if v['id'] == 'L205-tiny-model-solve-and-prev-unit'][0]['cases'],
    }
    lp_u, lp_u0, vi, pmi = make_synthetic_model()
    l2_req['model'] = {'lp_unit': lp_u, 'lp_unit0': lp_u0, 'vocab_index': vi, 'pmi': pmi}
    req_path = os.path.join(l2_dir, 'req.json')
    with open(req_path, 'w', encoding='utf-8') as f:
        json.dump(l2_req, f)
    helper = os.path.join(l2_dir, 'run_gt.py')
    with open(helper, 'w', encoding='utf-8') as f:
        f.write(
            'import json, sys, numpy as np\n'
            'sys.path.insert(0, "scripts")\n'
            'import group_text_keys as G\n'
            'req = json.load(open(sys.argv[1]))\n'
            'm = G.TextModel(\n'
            '    np.array(req["model"]["lp_unit"], np.float32),\n'
            '    np.array(req["model"]["lp_unit0"], np.float32),\n'
            '    np.array(req["model"]["pmi"], np.float32),\n'
            '    np.array(req["model"]["vocab_index"], np.int32),\n'
            '    {},\n'
            ')\n'
            'idle_out = []\n'
            'for c in req["idle_cases"]:\n'
            '    tails = np.array([list(bytes.fromhex(h)) for h in c["tails_hex"]], np.uint8)\n'
            '    k = G.idle_key(tails)\n'
            '    idle_out.append(None if k is None else k.tobytes().hex())\n'
            'solve_out = []\n'
            'for c in req["solve_cases"]:\n'
            '    tails = np.array([list(bytes.fromhex(h)) for h in c["tails_hex"]], np.uint8)\n'
            '    pres = np.array([(c["present_mask"] >> p) & 1 for p in range(3)], bool)\n'
            '    r = G.solve_group(tails, m, beam=c["beam"], cycle_beam=c["cycle_beam"], present=pres,\n'
            '                      prev_unit=(c["prev_unit"] if c["has_prev_unit"] else None))\n'
            '    solve_out.append({\n'
            '        "ks": r["ks"].tobytes().hex(),\n'
            '        "provenance": r["provenance"],\n'
            '        "score": r["score"],\n'
            '        "margin5": float(np.float32(min(r["column_margin"][:6]))),\n'
            '        "margin8": float(np.float32(r["margin"])),\n'
            '        "column_margin": [float(np.float32(x)) for x in r["column_margin"]],\n'
            '    })\n'
            'print(json.dumps({"idle_out": idle_out, "solve_out": solve_out}))\n'
        )
    p = subprocess.run([bb, os.path.join(l2_dir, 'gt_log'), '/usr/bin/python3', '-B', helper, req_path],
                       cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    st_l2 = open(os.path.join(l2_dir, 'gt_log', 'status.txt'), 'r', encoding='utf-8').read().strip()
    if p.returncode != 0 or st_l2 != '0':
        print('group_text_keys oracle run failed: rc=%d status=%s out=%s' % (p.returncode, st_l2, p.stdout.strip()))
        return 1
    got_l2 = json.loads(open(os.path.join(l2_dir, 'gt_log', 'stdout.txt'), 'r', encoding='utf-8').read())
    for c, got_k in zip(l2_req['idle_cases'], got_l2['idle_out']):
        exp_idle = c['expected']['is_idle']
        if (got_k is not None) != exp_idle or (exp_idle and got_k != c['expected']['ks_hex']):
            print('IDLE MISMATCH %s: got=%s exp=%s' % (c['name'], got_k, c['expected']))
            mismatches += 1
    for c, got_s in zip(l2_req['solve_cases'], got_l2['solve_out']):
        exp = c['expected']
        ok = (
            got_s['ks'] == exp['ks']
            and got_s['provenance'] == exp['provenance']
            and abs(got_s['score'] - exp['score']) <= 1e-6
            and abs(got_s['margin5'] - exp['margin5']) <= 1e-5
            and abs(got_s['margin8'] - exp['margin8']) <= 1e-5
            and all(abs(a - b) <= 1e-5 for a, b in zip(got_s['column_margin'], exp['column_margin']))
        )
        if not ok:
            print('SOLVE MISMATCH %s:\n  got=%s\n  exp=%s' % (c['name'], got_s, exp))
            mismatches += 1

    print('oracle check finished: %d mismatches' % mismatches)
    return 1 if mismatches else 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == 'check' and len(argv) == 2:
        sets = build()
        check(sets)
        return 1 if compare(sets) else 0
    if cmd == 'write' and len(argv) == 2:
        sets = build()
        check(sets)
        write(sets)
        return 0
    if cmd == 'inputs' and len(argv) == 3:
        write_inputs(argv[2])
        return 0
    if cmd == 'oracle' and len(argv) == 3:
        return run_oracle(argv[2])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
