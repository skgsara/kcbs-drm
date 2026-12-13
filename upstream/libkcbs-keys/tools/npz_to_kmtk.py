# SPDX-License-Identifier: GPL-2.0-or-later
"""Convert a KCBS-2 text-key model from NumPy .npz to portable KMTK v1 binary.

Uses the Python 3 standard library only (no NumPy dependency).
"""

import argparse
import ast
import collections
import hashlib
import math
import struct
import sys
import zipfile
import zlib

KMTK_MAGIC = b'KMTK'
KMTK_VERSION = 1
FILL_UNIT = 0xBBBB

_INT_DESCRS = {
    '|i1': ('b', 1),
    '<i1': ('b', 1),
    '>i1': ('b', 1),
    '|u1': ('B', 1),
    '<u1': ('B', 1),
    '>u1': ('B', 1),
    '<i2': ('<h', 2),
    '>i2': ('>h', 2),
    '<u2': ('<H', 2),
    '>u2': ('>H', 2),
    '<i4': ('<i', 4),
    '>i4': ('>i', 4),
    '<u4': ('<I', 4),
    '>u4': ('>I', 4),
    '<i8': ('<q', 8),
    '>i8': ('>q', 8),
    '<u8': ('<Q', 8),
    '>u8': ('>Q', 8),
}


def _read_npy(raw, name):
    if len(raw) < 10 or raw[:6] != b'\x93NUMPY':
        raise ValueError('%s: invalid NPY magic' % name)
    major, minor = raw[6], raw[7]
    if major == 1 and minor == 0:
        hdr_len = struct.unpack_from('<H', raw, 8)[0]
        off = 10
        encoding = 'latin1'
    elif major in (2, 3) and minor == 0:
        if len(raw) < 12:
            raise ValueError('%s: truncated NPY v%d header' % (name, major))
        hdr_len = struct.unpack_from('<I', raw, 8)[0]
        off = 12
        encoding = 'latin1' if major == 2 else 'utf-8'
    else:
        raise ValueError('%s: unsupported NPY version %d.%d' % (name, major, minor))
    if off + hdr_len > len(raw):
        raise ValueError('%s: truncated NPY header' % name)
    try:
        hdr = ast.literal_eval(raw[off:off + hdr_len].decode(encoding))
    except (UnicodeDecodeError, SyntaxError, ValueError) as exc:
        raise ValueError('%s: malformed NPY header: %s' % (name, exc))
    if not isinstance(hdr, dict):
        raise ValueError('%s: NPY header is not a dict' % name)
    for key in ('descr', 'fortran_order', 'shape'):
        if key not in hdr:
            raise ValueError('%s: NPY header missing %s' % (name, key))
    if hdr['fortran_order'] is not False:
        raise ValueError('%s: array must be C-order (fortran_order=False)' % name)
    shape = hdr['shape']
    if not isinstance(shape, tuple) or not all(isinstance(d, int) and d >= 0 for d in shape):
        raise ValueError('%s: invalid shape %r' % (name, shape))
    descr = hdr['descr']
    if not isinstance(descr, str):
        raise ValueError('%s: invalid descr %r' % (name, descr))
    return descr, shape, raw[off + hdr_len:]


def _check_f32_payload(payload, expected_count, name):
    if len(payload) != expected_count * 4:
        raise ValueError('%s: expected %d bytes, got %d' % (name, expected_count * 4, len(payload)))
    vals = struct.unpack('<%df' % expected_count, payload)
    for idx, x in enumerate(vals):
        if not math.isfinite(x):
            raise ValueError('%s: non-finite float at index %d' % (name, idx))
    return vals


def convert_npz_bytes_to_kmtk(zf):
    names = set(zf.namelist())
    for req in ('lp_unit.npy', 'lp_unit0.npy', 'vocab_index.npy', 'pmi.npy'):
        if req not in names:
            raise ValueError('archive missing %s' % req)

    descr, shape, lp_unit_pay = _read_npy(zf.read('lp_unit.npy'), 'lp_unit')
    if descr != '<f4' or shape != (65536,):
        raise ValueError('lp_unit must have descr <f4 and shape (65536,), got (%r, %r)' % (descr, shape))
    _check_f32_payload(lp_unit_pay, 65536, 'lp_unit')

    descr, shape, lp_unit0_pay = _read_npy(zf.read('lp_unit0.npy'), 'lp_unit0')
    if descr != '<f4' or shape != (65536,):
        raise ValueError('lp_unit0 must have descr <f4 and shape (65536,), got (%r, %r)' % (descr, shape))
    _check_f32_payload(lp_unit0_pay, 65536, 'lp_unit0')

    descr, shape, pmi_pay = _read_npy(zf.read('pmi.npy'), 'pmi')
    if descr != '<f4' or len(shape) != 2 or shape[0] != shape[1] or not (3 <= shape[0] <= 65535):
        raise ValueError('pmi must have descr <f4 and square shape (V, V) with 3 <= V <= 65535, got (%r, %r)' % (descr, shape))
    vocab_size = shape[0]
    if len(pmi_pay) != vocab_size * vocab_size * 4:
        raise ValueError('pmi payload length mismatch')

    descr, shape, vi_pay = _read_npy(zf.read('vocab_index.npy'), 'vocab_index')
    if descr not in _INT_DESCRS or shape != (65536,):
        raise ValueError('vocab_index must be integer dtype of shape (65536,), got (%r, %r)' % (descr, shape))
    vi_fmt, vi_itemsize = _INT_DESCRS[descr]
    if len(vi_pay) != 65536 * vi_itemsize:
        raise ValueError('vocab_index payload length mismatch')
    if len(vi_fmt) == 1:
        vocab_index = struct.unpack('%d%s' % (65536, vi_fmt), vi_pay)
    else:
        vocab_index = struct.unpack('%s%d%s' % (vi_fmt[0], 65536, vi_fmt[1]), vi_pay)
    for u, v in enumerate(vocab_index):
        if v < 0 or v >= vocab_size:
            raise ValueError('vocab_index[%d] = %d out of range [0, %d)' % (u, v, vocab_size))

    fill_idx = vocab_index[FILL_UNIT]
    pad_idx = vocab_index[0]
    if not (1 <= fill_idx < vocab_size):
        raise ValueError('fill_idx %d out of range [1, %d)' % (fill_idx, vocab_size))
    if not (1 <= pad_idx < vocab_size) or pad_idx == fill_idx:
        raise ValueError('pad_idx %d invalid (fill_idx=%d, V=%d)' % (pad_idx, fill_idx, vocab_size))

    row_default = []
    row_ptr = [0]
    col_idx = []
    vals = []
    row_fmt = '<%df' % vocab_size
    row_stride = vocab_size * 4

    for r in range(vocab_size):
        row = struct.unpack_from(row_fmt, pmi_pay, r * row_stride)
        for c, x in enumerate(row):
            if not math.isfinite(x):
                raise ValueError('pmi[%d, %d] is not finite' % (r, c))
        counts = collections.Counter(row)
        d = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
        row_default.append(d)
        for c, x in enumerate(row):
            if x != d:
                col_idx.append(c)
                vals.append(x)
        row_ptr.append(len(col_idx))

    nnz = len(vals)
    if nnz > vocab_size * vocab_size:
        raise ValueError('nnz overflow')

    pmi_digest = hashlib.sha256(pmi_pay).digest()
    hdr_zero = struct.pack(
        '<4sHHHHHHII32sII',
        KMTK_MAGIC, KMTK_VERSION, 0,
        vocab_size, fill_idx, pad_idx, 0,
        nnz, 0, pmi_digest, 0, 0
    )

    body = bytearray()
    body += lp_unit_pay
    body += lp_unit0_pay
    body += struct.pack('<65536H', *vocab_index)
    body += struct.pack('<%df' % vocab_size, *row_default)
    body += struct.pack('<%dI' % (vocab_size + 1), *row_ptr)
    if nnz:
        body += struct.pack('<%dH' % nnz, *col_idx)
        body += struct.pack('<%df' % nnz, *vals)

    crc = zlib.crc32(hdr_zero + body) & 0xFFFFFFFF
    raw = hdr_zero[:56] + struct.pack('<I', crc) + hdr_zero[60:] + bytes(body)
    expected_len = 655428 + 8 * vocab_size + 6 * nnz
    if len(raw) != expected_len:
        raise ValueError('internal size mismatch: %d != %d' % (len(raw), expected_len))

    return raw, {
        'vocab_size': vocab_size,
        'fill_idx': fill_idx,
        'pad_idx': pad_idx,
        'nnz': nnz,
        'pmi_sha256': pmi_digest.hex(),
        'kmtk_sha256': hashlib.sha256(raw).hexdigest(),
        'bytes': len(raw),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description='Convert a KCBS-2 text-key .npz model to KMTK v1 binary')
    ap.add_argument('input_npz', help='input .npz model path')
    ap.add_argument('output_kmtk', help='output .kmtk binary path')
    args = ap.parse_args(argv)

    try:
        with zipfile.ZipFile(args.input_npz, 'r') as zf:
            raw, info = convert_npz_bytes_to_kmtk(zf)
        with open(args.output_kmtk, 'wb') as f:
            f.write(raw)
    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 1

    print('wrote %s (V=%d, fill=%d, pad=%d, nnz=%d, bytes=%d, kmtk_sha256=%s)' % (
        args.output_kmtk,
        info['vocab_size'],
        info['fill_idx'],
        info['pad_idx'],
        info['nnz'],
        info['bytes'],
        info['kmtk_sha256'],
    ))
    return 0


if __name__ == '__main__':
    sys.exit(main())
