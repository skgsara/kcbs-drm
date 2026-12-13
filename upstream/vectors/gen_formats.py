# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the format vectors: the 60 words of a group (words/), G.192 and MIME output (g192/, mime/), the
detection rule (detect/) and the KCBX wire format (kcbx/).

Every expected value here is computed from the text of upstream/spec/ by this script alone; no tool outside this
folder is run. The vectors are "vectors only" in the sense of upstream/vectors/README.md: no oracle checks them, so
a verifier reproduces them from the spec with code of its own.

Usage (synthetic; runs nothing outside this folder):
  python3 gen_formats.py check     build all vectors, assert the check values, and compare every stored file of the
                                   five folders with the built one byte for byte
  python3 gen_formats.py write     build them and write words/, g192/, mime/, detect/ and kcbx/

The words, G.192, MIME and detection vectors carry the licence of L1-FORMAT.md and KCBS-ABI.md (GPL-2.0-or-later);
the KCBX vectors carry the licence of KCBX.md (MIT). Standard library only."""

import hashlib
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kcbsvec as K  # noqa: E402

GPL = 'SPDX-License-Identifier: GPL-2.0-or-later'
MIT = 'SPDX-License-Identifier: MIT'

LOST, EXACT, MASKED_UNKNOWN, PARTIAL, ESTIMATED = 0, 1, 2, 3, 4
FULL_MASK = (1 << 33) - 1
MAX_FILL = 64


# ---------------------------------------------------------------- words (L1-FORMAT.md section 9)

def coordinate_words(entry):
    """The 20 words, states and known masks of one coordinate. entry is None (nothing), ('unit', du) or
    ('row', ok_mask, bodies) with bodies[k] bytes or None."""
    if entry is None:
        return [bytes(33)] * 20, [LOST] * 20, [0] * 20
    if entry[0] == 'unit':
        du, ok = entry[1], 0xF
    else:
        _, ok, bodies = entry
        du = b''.join(bodies[k] if ok >> k & 1 else bytes(K.BODY_LEN) for k in range(4))
    words = K.unit_words(du)
    states, masks = [], []
    for c in range(5):
        for r in range(4):
            m = K.word_known_mask(c, r, ok)
            masks.append(m)
            states.append(MASKED_UNKNOWN if m == FULL_MASK else (LOST if m == 0 else PARTIAL))
    return words, states, masks


def group_words(entries):
    words, states, masks = [], [], []
    for p in range(3):
        w, s, m = coordinate_words(entries[p])
        words += w
        states += s
        masks += m
    return words, states, masks


def entry_json(entry):
    if entry is None:
        return None
    if entry[0] == 'unit':
        return {'unit': entry[1].hex()}
    _, ok, bodies = entry
    return {'row': {'ok': ok, 'bodies': [b.hex() if ok >> k & 1 else None for k, b in enumerate(bodies)]}}


def row_of(du, ok):
    return ('row', ok, K.packets_of(du))


def word_cases():
    c = 5000
    u = [K.make_unit(p, c, 'w') for p in range(3)]
    cases = [
        ('W01-complete-group', 'three units: every word masked-unknown, every byte known',
         [('unit', u[0]), ('unit', u[1]), ('unit', u[2])]),
        ('W02-row-without-packet-2', 'phase 1 has packets 0, 1 and 3 only: its words are partial, masked-unknown or '
         'lost by where their bytes lie', [('unit', u[0]), row_of(u[1], 0b1011), ('unit', u[2])]),
        ('W03-phase-2-missing', 'phase 2 has nothing: its 20 words are lost', [('unit', u[0]), ('unit', u[1]), None]),
        ('W04-single-packets', 'each phase has one packet only (0, 2, 3)',
         [row_of(u[0], 0b0001), row_of(u[1], 0b0100), row_of(u[2], 0b1000)]),
        ('W05-nothing', 'no coordinate of the group has anything: 60 lost words', [None, None, None]),
    ]
    out = []
    for name, desc, entries in cases:
        words, states, masks = group_words(entries)
        out.append({
            'license': GPL, 'id': name, 'spec': 'L1-FORMAT.md section 9 and 9.1', 'description': desc,
            'input': {'counter': c, 'phases': [entry_json(e) for e in entries]},
            'expected': {'words': [w.hex() for w in words], 'states': states, 'known_masks': masks,
                         'words_sha256': hashlib.sha256(b''.join(words)).hexdigest()},
        })
    return out


# ---------------------------------------------------------------- G.192 and MIME (L1-FORMAT.md section 10)

MIME_HEADER = b'#!EVS_MC1.0\n' + struct.pack('>I', 1)


def frames_of(groups):
    """groups: list of (counter, words, states, new_count) in output order. Returns (frames, good) with gap fill;
    new_count true means the writer was told that a new count starts before this group."""
    frames, good = [], []
    last = None
    for counter, words, states, new_count in groups:
        if last is not None and not new_count:
            d = (counter - last) & 0xFFFFFFFF
            if 1 < d < 2 ** 31 and d - 1 <= MAX_FILL:
                for _ in range(60 * (d - 1)):
                    frames.append(bytes(33))
                    good.append(False)
        for w, s in zip(words, states):
            frames.append(w)
            good.append(s == EXACT)
        last = counter
    return frames, good


def mime_bytes(frames, good):
    out = bytearray(MIME_HEADER)
    for f, ok in zip(frames, good):
        out += bytes([0x04]) + f if ok else bytes([0x0E])
    return bytes(out)


def output_cases():
    def grp(counter, exact=(), variant='o', new_count=False):
        words, states, _ = group_words([('unit', K.make_unit(p, counter, variant)) for p in range(3)])
        states = [EXACT if i in exact else s for i, s in enumerate(states)]
        return counter, words, states, new_count

    cases = [
        ('O01-one-group-masked', 'one complete group from L1 alone: no word is exact, so 60 bad frames', [grp(7000)]),
        ('O02-three-exact-words', 'words 0, 1 and 59 marked exact by a later stage: three good frames',
         [grp(7000, exact=(0, 1, 59))]),
        ('O03-gap-of-two', 'groups 7000 and 7003: groups 7001 and 7002 give 120 bad frames between them',
         [grp(7000, exact=(0,)), grp(7003, exact=(0,))]),
        ('O04-counter-wrap', 'groups 0xFFFFFFFF and 0 are consecutive: no fill',
         [grp(0xFFFFFFFF, exact=(5,)), grp(0, exact=(5,))]),
        ('O05-jump-too-large', 'groups 7000 and 7066: 65 missing groups exceed the fill limit of 64, so no fill',
         [grp(7000), grp(7066)]),
        ('O06-fill-limit', 'groups 7000 and 7065: 64 missing groups are filled (3,840 bad frames)',
         [grp(7000), grp(7065)]),
        ('O07-backward-step', 'groups 7000 and 6990: a step backward inserts nothing', [grp(7000), grp(6990)]),
        ('O08-same-counter', 'groups 7000 and 7000 with different words: a group with the same counter as the last '
         'one inserts nothing, and its own frames are written',
         [grp(7000, exact=(0,)), grp(7000, exact=(1,), variant='p')]),
        ('O09-gap-across-wrap', 'groups 0xFFFFFFFE and 1: groups 0xFFFFFFFF and 0 give 120 bad frames between them',
         [grp(0xFFFFFFFE, exact=(0,)), grp(1, exact=(0,))]),
        ('O10-step-back-then-forward', 'groups 5, 7, 6 and 8: nothing before 5, one bad group before 7, nothing before '
         'the step backward to 6, and one bad group before 8, which is compared with 6',
         [grp(5, exact=(0,)), grp(7, exact=(0,)), grp(6, exact=(0,)), grp(8, exact=(0,))]),
        ('O11-new-count', 'groups 7000, 7002 and 7004, the writer told before 7002 that a new count starts: nothing '
         'before 7002, and one bad group before 7004, which is compared with 7002',
         [grp(7000, exact=(0,)), grp(7002, exact=(0,), new_count=True), grp(7004, exact=(0,))]),
    ]
    g192, mime = [], []
    for name, desc, groups in cases:
        frames, good = frames_of(groups)
        inp = {'groups': [dict({'counter': c, 'words': [w.hex() for w in ws], 'states': st},
                               **({'new_count': True} if nc else {})) for c, ws, st, nc in groups]}
        gb, mb = K.g192_bytes(frames, good), mime_bytes(frames, good)
        common = {'description': desc, 'input': inp}
        g192.append({'license': GPL, 'id': name.replace('O', 'G', 1), 'spec': 'L1-FORMAT.md sections 10.1 and 10.2',
                     **common, 'expected': {'frames': len(frames), 'good_frames': sum(good), 'bytes': len(gb),
                                            'sha256': hashlib.sha256(gb).hexdigest(),
                                            'hex': gb.hex() if len(gb) <= 8192 else None}})
        mime.append({'license': GPL, 'id': name.replace('O', 'M', 1), 'spec': 'L1-FORMAT.md sections 10.1 and 10.3',
                     **common, 'expected': {'frames': len(frames), 'good_frames': sum(good), 'bytes': len(mb),
                                            'sha256': hashlib.sha256(mb).hexdigest(),
                                            'hex': mb.hex() if len(mb) <= 8192 else None}})
    return g192, mime


# ---------------------------------------------------------------- detection (L1-FORMAT.md section 4.2)

OBSERVED = {'service_id': 0xA00002, 'short_id': 0, 'packet_mode': 1, 'data_unit_indicator': 1, 'packet_id': 0,
            'app_domain': 1, 'packet_len': 179, 'stream_len_a': 0, 'stream_len_b': 728, 'app_data': '0000'}


def is_kcbs2(f):
    data = bytes.fromhex(f['app_data'])
    return (f['packet_mode'] == 1 and f['data_unit_indicator'] == 1 and f['packet_len'] == 179
            and f['packet_id'] == 0 and f['app_domain'] == 1 and len(data) >= 2 and data[:2] == b'\x00\x00'
            and f['stream_len_a'] + f['stream_len_b'] == 728)


def detect_cases():
    changes = [
        ('D01-observed', 'the signalling of L1-FORMAT.md section 4.1', {}),
        ('D02-domain-0', 'application domain 0 (DRM) instead of 1 (DAB)', {'app_domain': 0}),
        ('D03-packet-length-180', 'packet length 180', {'packet_len': 180}),
        ('D04-data-unit-indicator-0', 'data unit indicator 0', {'data_unit_indicator': 0}),
        ('D05-stream-mode', 'packet mode 0', {'packet_mode': 0}),
        ('D06-app-data-0001', 'application data 00 01', {'app_data': '0001'}),
        ('D07-app-data-empty', 'no application data', {'app_data': ''}),
        ('D08-app-data-one-byte', 'one byte of application data, 00', {'app_data': '00'}),
        ('D09-app-data-longer', 'application data 00 00 ff: only the first two bytes count', {'app_data': '0000ff'}),
        ('D10-stream-727', 'stream of 727 bytes', {'stream_len_b': 727}),
        ('D11-stream-split', 'part A 100 and part B 628 bytes: the sum is 728', {'stream_len_a': 100,
                                                                                 'stream_len_b': 628}),
        ('D12-other-service-id', 'service identifier 0x123456: not part of the match', {'service_id': 0x123456}),
        ('D13-packet-id-1', 'packet id 1: L1 takes only packet id 0, so no match', {'packet_id': 1}),
        ('D14-short-id-3', 'short id 3: not part of the match', {'short_id': 3}),
    ]
    out = []
    for name, desc, change in changes:
        f = dict(OBSERVED, **change)
        out.append({'license': GPL, 'id': name, 'spec': 'L1-FORMAT.md section 4.2; KCBS-ABI.md section 10',
                    'description': desc, 'input': f, 'expected': {'kcbs2': is_kcbs2(f)}})
    return out


# ---------------------------------------------------------------- KCBX (KCBX.md)

def fnv1a32(data):
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def source_id(name):
    return fnv1a32(name.encode('utf-8')) or 1


def crc32(data):
    return zlib.crc32(data) & 0xFFFFFFFF


def meta_block(meta):
    return struct.pack('<IhBBII', meta['freq_hz'], meta['snr_cdb'], meta['robustness'], 0, meta['flags'], 0)


def kcbx_record(kind, payload, sid, seq, rx_time_us, version=1, header_bytes=32, extra=b'', crc_xor=0):
    head = struct.pack('<4sBBHIIIq', b'KCBX', version, kind, header_bytes, len(payload), sid, seq, rx_time_us)
    zero = head + b'\x00\x00\x00\x00' + extra
    crc = crc32(zero + payload) ^ crc_xor
    return head + struct.pack('<I', crc) + extra + payload


def service_payload(f, label):
    data = bytes.fromhex(f['app_data'])
    return (struct.pack('<IBBBBBBHIIH', f['service_id'], f['short_id'], f['packet_mode'], f['data_unit_indicator'],
                        f['packet_id'], f['app_domain'], 0, f['packet_len'], f['stream_len_a'], f['stream_len_b'],
                        len(data)) + data + label.encode('utf-8'))


def group_payload(counter, flags, words, states, masks):
    out = struct.pack('<II', counter, flags)
    for w, s, m in zip(words, states, masks):
        out += bytes([s]) + w + struct.pack('<Q', m)
    return out


def text_payload(start_counter, start_phase, block_count, h0, h1, flags, seq, body_len, utf8_bytes):
    return struct.pack(
        '<IBBBBBBHHH',
        start_counter, start_phase, block_count, h0, h1, flags, seq, body_len, len(utf8_bytes), 0
    ) + utf8_bytes


def kcbx_cases():
    name = 'file:2026-03-16T19_49_43Z_3205-000__c000.msc.bin'
    sid = source_id(name)
    meta = {'freq_hz': 3205000, 'snr_cdb': 1234, 'robustness': 1, 'flags': 0x3}
    meta_unknown = {'freq_hz': 0, 'snr_cdb': -32768, 'robustness': 255, 'flags': 0x2}
    du = K.make_unit(0, 9000, 'k')
    rec = K.make_record(du, '1101')
    label = '조선중앙제2라지오방송'
    hello = json.dumps({'name': name, 'host': 'kcbs vector generator', 'freq_hz': 3205000, 'clock': 'none'},
                       ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    words, states, masks = group_words([('unit', K.make_unit(p, 9000, 'k')) for p in range(3)])
    text_utf8 = '조선중앙방송입니다'.encode('utf-8')
    l2_states = [EXACT if idx % 4 == 0 else st for idx, st in enumerate(states)]
    l2_words = [
        bytes([word[0]]) + bytes(b ^ ((j + 1) & 0xFF) if j % 3 == 0 else b for j, b in enumerate(word[1:]))
        if idx % 4 == 0 else word
        for idx, word in enumerate(words)
    ]

    records = {
        'K01-msc': ('an MSC record of 728 bytes with its meta block', 1,
                    meta_block(meta) + rec, sid, 0, 1773690583000000),
        'K02-unit': ('a unit whose packet 2 failed its CRC (ok_mask 0b1011)', 2,
                     meta_block(meta_unknown) + bytes([0b1011, 0, 0, 0]) + du, sid, 1, 0),
        'K03-service': ('the KCBS-2 signalling of L1-FORMAT.md section 4.1 with its label', 3,
                        service_payload(OBSERVED, label), sid, 0, 0),
        'K04-hello': ('a HELLO object naming the source', 4, hello, sid, 0, 0),
        'K05-end': ('END with reason 1 (connection lost)', 5, struct.pack('<I', 1), sid, 2, 0),
        'K06-group': ('a GROUP record of a complete group, sent by kcbsd under its own source id', 6,
                      group_payload(9000, 0x3, words, states, masks), source_id('kcbsd'), 0, 0),
        'K07-msc-short': ('an MSC record of 100 bytes: carried unchanged', 1,
                          meta_block(meta) + rec[:100], sid, 3, 0),
        'K08-text': ('a TEXT record (kind 8) carrying a CRC-verified Korean scrolling text record', 8,
                     text_payload(9000, 1, 3, 0x81, 0x12, 0x5, 1, 18, text_utf8),
                     source_id('kcbsd'), 0, 1773690584200000),
        'K09-group-l2': ('a GROUP record with layer-L2 flags (key accepted and M8 usable) and exact role-0 words', 6,
                         group_payload(9000, 0x0F, l2_words, l2_states, masks), source_id('kcbsd'), 1, 0),
    }
    out = []
    encoded = {}
    for rid, (desc, kind, payload, s, seq, t) in records.items():
        b = kcbx_record(kind, payload, s, seq, t)
        encoded[rid] = b
        spec_ref = 'KCBX.md sections 2, 3.7 and 3.8' if rid in ('K08-text', 'K09-group-l2') else 'KCBX.md sections 2 to 5'
        out.append({'license': MIT, 'id': rid, 'spec': spec_ref, 'description': desc,
                    'fields': {'kind': kind, 'source_id': s, 'seq': seq, 'rx_time_us': t,
                               'payload_bytes': len(payload), 'crc32': struct.unpack('<I', b[28:32])[0]},
                    'payload_hex': payload.hex(), 'record_hex': b.hex()})

    # reader cases: a byte stream or one datagram, and what a version-1 reader must do with it
    def res(records, error=None, skipped_unknown=0, dropped_crc=0, dropped_datagrams=0, dropped_layout=0,
            truncated_bytes=0):
        return {'records': records, 'error': error, 'skipped_unknown': skipped_unknown, 'dropped_crc': dropped_crc,
                'dropped_datagrams': dropped_datagrams, 'dropped_layout': dropped_layout,
                'truncated_bytes': truncated_bytes}

    def reader(rid, desc, transport, data, result):
        out.append({'license': MIT, 'id': rid, 'spec': 'KCBX.md sections 1 and 2', 'description': desc,
                    'transport': transport, 'input_hex': data.hex(), 'expected': result})

    ok_stream = encoded['K04-hello'] + encoded['K03-service'] + encoded['K01-msc'] + encoded['K05-end']
    end = encoded['K05-end']
    reader('R01-stream', 'HELLO, SERVICE, MSC and END on one byte stream', 'stream', ok_stream,
           res(['K04-hello', 'K03-service', 'K01-msc', 'K05-end']))
    bad_magic = b'KCBY' + end[4:]
    reader('R02-bad-magic', 'wrong magic on a byte stream: the reader stops', 'stream', bad_magic,
           res([], 'bad_magic'))
    v2 = kcbx_record(5, struct.pack('<I', 0), sid, 0, 0, version=2)
    reader('R03-version-2', 'version 2 on a byte stream: the reader stops', 'stream', v2, res([], 'bad_version'))
    short_head = bytearray(end)
    short_head[6:8] = struct.pack('<H', 16)
    reader('R04-header-too-short', 'header_bytes 16 on a byte stream: the reader stops', 'stream', bytes(short_head),
           res([], 'bad_header_bytes'))
    big = bytearray(end)
    big[8:12] = struct.pack('<I', 1048593)
    reader('R05-payload-too-large', 'payload_bytes 1,048,593 on a byte stream: the reader stops', 'stream', bytes(big),
           res([], 'bad_payload_bytes'))
    bad_crc = kcbx_record(5, struct.pack('<I', 0), sid, 0, 0, crc_xor=1)
    reader('R06-bad-crc-datagram', 'one datagram with a wrong CRC: dropped and counted', 'datagram', bad_crc,
           res([], dropped_crc=1))
    reader('R07-bad-crc-stream', 'a wrong CRC on a byte stream: the reader stops', 'stream', bad_crc + end,
           res([], 'bad_crc', dropped_crc=1))
    unknown = kcbx_record(7, b'\x01\x02\x03', sid, 0, 0)
    reader('R08-unknown-kind', 'kind 7 is skipped and counted, the next record is read', 'stream', unknown + end,
           res(['K05-end'], skipped_unknown=1))
    long_head = kcbx_record(5, struct.pack('<I', 1), sid, 2, 0, header_bytes=40, extra=b'\xAA' * 8)
    reader('R09-longer-header', 'header_bytes 40: the 8 extra header bytes are covered by the CRC and skipped',
           'stream', long_head, res([{'kind': 5, 'source_id': sid, 'seq': 2, 'rx_time_us': 0,
                                      'payload_hex': '01000000'}]))
    reader('R10-stream-ends-in-header', 'a byte stream that ends 10 bytes into a header: the partial record is '
           'dropped and its bytes counted', 'stream', end + end[:10], res(['K05-end'], truncated_bytes=10))
    msc = encoded['K01-msc']
    reader('R11-stream-ends-in-payload', 'a byte stream that ends 100 bytes before the end of a payload', 'stream',
           end + msc[:-100], res(['K05-end'], truncated_bytes=len(msc) - 100))
    reader('R12-datagram-length', 'a datagram with 2 bytes after its payload: dropped and counted', 'datagram',
           end + b'\x00\x00', res([], dropped_datagrams=1))
    reader('R13-datagram-bad-magic', 'a datagram with a wrong magic: dropped and counted; the reader goes on',
           'datagram', bad_magic, res([], dropped_datagrams=1))
    reader('R14-datagram-version-2', 'a datagram of version 2: dropped and counted; the reader goes on', 'datagram',
           v2, res([], dropped_datagrams=1))
    unit_short = kcbx_record(2, meta_block(meta_unknown) + bytes([0b1011, 0, 0, 0]) + du[:715], sid, 1, 0)
    reader('R15-unit-735-bytes', 'a UNIT payload of 735 bytes (the CRC is right): dropped and counted, the next '
           'record is read', 'stream', unit_short + end, res(['K05-end'], dropped_layout=1))
    end3 = kcbx_record(5, b'\x00\x00\x00', sid, 2, 0)
    reader('R16-end-3-bytes', 'an END payload of 3 bytes: dropped and counted', 'stream', end3 + end,
           res(['K05-end'], dropped_layout=1))
    svc = bytearray(service_payload(OBSERVED, ''))
    svc[20:22] = struct.pack('<H', 50)
    reader('R17-service-app-data-overrun', 'a SERVICE whose app_data_len (50) runs past its payload: dropped and '
           'counted', 'stream', kcbx_record(3, bytes(svc), sid, 0, 0) + end, res(['K05-end'], dropped_layout=1))
    msc_empty = kcbx_record(1, meta_block(meta), sid, 0, 0)
    reader('R18-msc-no-record', 'an MSC payload of 16 bytes, a meta block with no record: dropped and counted',
           'stream', msc_empty + end, res(['K05-end'], dropped_layout=1))
    grp_short = kcbx_record(6, group_payload(9000, 0x3, words, states, masks)[:-1], source_id('kcbsd'), 0, 0)
    reader('R19-group-2527-bytes', 'a GROUP payload of 2,527 bytes: dropped and counted', 'stream', grp_short + end,
           res(['K05-end'], dropped_layout=1))
    reader('R20-datagram-short', 'a datagram of 20 bytes, shorter than a header: dropped and counted', 'datagram',
           end[:20], res([], dropped_datagrams=1))
    reader('R21-text-stream', 'TEXT, L2 GROUP and END records on one byte stream', 'stream',
           encoded['K08-text'] + encoded['K09-group-l2'] + end,
           res(['K08-text', 'K09-group-l2', 'K05-end']))
    text_bad_len = kcbx_record(8, text_payload(9000, 1, 3, 0x81, 0x12, 0x5, 1, 18, text_utf8)[:-1],
                               source_id('kcbsd'), 0, 0)
    reader('R22-text-bad-layout', 'a TEXT payload whose length does not equal 16 + utf8_bytes: dropped and counted',
           'stream', text_bad_len + end, res(['K05-end'], dropped_layout=1))

    names = [name, 'kiwi:example.org:8073/3205', 'ubersdr:edo/6140', '', 'file:zero-481232604']
    ids = [{'name': n, 'fnv1a32': fnv1a32(n.encode('utf-8')), 'source_id': source_id(n)} for n in names]
    out.append({'license': MIT, 'id': 'S01-source-ids', 'spec': 'KCBX.md section 4',
                'description': 'source ids of five names; the last name hashes to 0, so its source id is 1',
                'expected': ids})
    out.append({'license': MIT, 'id': 'C01-crc32-check', 'spec': 'KCBX.md section 5',
                'description': 'the CRC-32 of the ASCII bytes 123456789', 'input_hex': b'123456789'.hex(),
                'expected': {'crc32': crc32(b'123456789')}})
    return out


# ---------------------------------------------------------------- main

def build():
    g192, mime = output_cases()
    return {'words': word_cases(), 'g192': g192, 'mime': mime, 'detect': detect_cases(), 'kcbx': kcbx_cases()}


def check(sets):
    assert crc32(b'123456789') == 0xCBF43926
    assert fnv1a32(b'file:zero-481232604') == 0
    assert K.crc16(b'123456789') == 0xD64E
    kmap = {v['id']: v for v in sets['kcbx']}
    assert kmap['K08-text']['fields']['kind'] == 8
    assert kmap['K08-text']['fields']['payload_bytes'] == 43
    assert kmap['K09-group-l2']['fields']['payload_bytes'] == 2528
    o = {v['id']: v for v in sets['g192']}
    assert o['G01-one-group-masked']['expected']['bytes'] == 240
    assert o['G03-gap-of-two']['expected']['frames'] == 240
    assert o['G04-counter-wrap']['expected']['frames'] == 120
    assert o['G05-jump-too-large']['expected']['frames'] == 120
    assert o['G06-fill-limit']['expected']['frames'] == 120 + 64 * 60
    assert o['G07-backward-step']['expected']['frames'] == 120
    assert o['G08-same-counter']['expected']['frames'] == 120
    assert o['G09-gap-across-wrap']['expected']['frames'] == 240
    assert o['G10-step-back-then-forward']['expected']['frames'] == 360
    assert o['G11-new-count']['expected']['frames'] == 240
    for name, vs in sets.items():
        print('%-7s %d vectors' % (name, len(vs)))


def files_of(name, vs):
    """The bytes of every file of one folder: the vectors and INDEX.json, by file name."""
    out = {}
    index = []
    for v in vs:
        data = (json.dumps(v, indent=1, ensure_ascii=False) + '\n').encode('utf-8')
        out[v['id'] + '.json'] = data
        index.append({'id': v['id'], 'description': v['description'], 'spec': v['spec'],
                      'sha256': hashlib.sha256(data).hexdigest()})
    lic = MIT if name == 'kcbx' else GPL
    out['INDEX.json'] = (json.dumps({'license': lic, 'generator': 'gen_formats.py', 'vectors': index}, indent=1,
                                    ensure_ascii=False) + '\n').encode('utf-8')
    return out


def compare(sets):
    """Compare the stored files with the built ones; return the number of files that differ, are missing or extra."""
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


def main(argv):
    if len(argv) != 2 or argv[1] not in ('check', 'write'):
        print(__doc__)
        return 2
    sets = build()
    check(sets)
    if argv[1] == 'write':
        write(sets)
        return 0
    return 1 if compare(sets) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
