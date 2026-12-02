"""Bound dequantized EVS spectral parameters in Hz from their directly carried bits."""
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SRC = ROOT / 'work/ref/evs/src/c-code'
sys.path.insert(0, str(HERE.parent / 'endpoint-acoustics'))
from physical import quotient_bounds


@dataclass
class Tables:
    width: int
    fixed: np.ndarray
    regular: list
    first: np.ndarray
    second: np.ndarray


def tables(tmp):
    src = SRC / 'lib_com'
    exe = tmp / 'tables'
    includes = ['-I' + str(SRC / d) for d in ('lib_com', 'lib_dec', 'lib_enc')]
    subprocess.run(['cc', '-std=gnu99', '-O2', '-ffunction-sections', '-fdata-sections', *includes,
                    HERE/'tables.c', *[src / n for n in ('mslvq_com.c','lsf_tools.c','tools.c','rom_com.c')],
                    '-Wl,--gc-sections', '-lm', '-o', exe], check=True)
    raw = subprocess.check_output([exe])
    offset = 0

    def read(count, dtype):
        nonlocal offset
        obj = np.frombuffer(raw, dtype, count, offset)
        offset += obj.nbytes
        return obj

    result = []
    for layout in range(3):
        tag, width, nfirst, nsecond, levels, levels2 = map(int, read(6, '=u4'))
        if tag != layout:
            raise ValueError('codebook layout out of order')
        fixed = read(16, '=f4')
        regular = [read(16*n, '=f4').reshape(n, 16) for n in (levels, levels2) if n]
        first, second = (read(8*n, '=f4').reshape(n, 8) for n in (nfirst, nsecond))
        result.append(Tables(width, fixed, regular, first, second))
    if offset != len(raw):
        raise ValueError('trailing table data')
    return result


def stabilize(lsf):
    """Apply the stock 70 Hz spacing to an ordered endpoint in each row."""
    result = np.sort(lsf, axis=1)
    gap = 70
    result[:, 0] = np.maximum(result[:, 0], gap)
    for j in range(1, 16):
        result[:, j] = np.maximum(result[:, j], result[:, j-1]+gap)
    result[:, -1] = np.minimum(result[:, -1], 6400-gap)
    for j in range(14, -1, -1):
        result[:, j] = np.minimum(result[:, j], result[:, j+1]-gap)
    return result


def layout_ids(words, mask):
    mode = words[:, 0]
    generic = np.isin(mode & 0xfc, (0x50, 0x98))
    voiced = (mode & 0xfc) == 0x58
    return np.select([mask[:, 0] & generic, mask[:, 0] & voiced],
                     [0, np.where(mode & 2, 1, 2)], default=-1)


def regular_statistics(words, mask, initial, book):
    indices = np.arange(len(book))
    width = int(np.log2(len(book)))
    prefix = np.zeros(len(words), int)
    observed = np.zeros(len(words), int)
    for j in range(width):
        byte, within = divmod(initial+j, 8)
        known = mask[:, byte].astype(int)
        prefix = 2*prefix + known*((words[:, byte] >> (7-within)) & 1)
        observed = 2*observed + known
    stats = np.empty((len(words), 3, 16))
    for a, b in np.unique(np.column_stack([prefix, observed]), axis=0):
        allowed = book[(indices & b) == a]
        stats[(prefix == a) & (observed == b)] = [allowed.min(axis=0), allowed.mean(axis=0, dtype=float),
                                                   allowed.max(axis=0)]
    return stats


def lattice_statistics(book, low, high):
    """Public quotient intervals use at most two edge blocks and a block-range reduction."""
    size = 256
    full = book[:(len(book)//size)*size].reshape(-1, size, 8)
    block_min = full.min(axis=1)
    block_max = full.max(axis=1)
    cumulative = np.vstack([np.zeros(8), np.cumsum(book, dtype=float, axis=0)])
    pairs, inv = np.unique(np.column_stack([low, high]), axis=0, return_inverse=True)
    result = np.empty((len(pairs), 3, 8))
    for i, (a, b) in enumerate(pairs):
        # A bit interval ending beyond the valid codebook is conservatively
        # extended with the stock neutral correction for bit-error detection.
        neutral = b >= len(book)
        if a >= len(book):
            result[i] = 0
            continue
        end = min(b+1, len(book))
        left, right = (a+size-1)//size, end//size
        if left < right:
            edge = np.concatenate([book[a:left*size], book[right*size:end]])
            lo = block_min[left:right].min(axis=0)
            hi = block_max[left:right].max(axis=0)
            if len(edge):
                lo, hi = np.minimum(lo, edge.min(axis=0)), np.maximum(hi, edge.max(axis=0))
        else:
            lo, hi = book[a:end].min(axis=0), book[a:end].max(axis=0)
        result[i] = [np.minimum(lo, 0) if neutral else lo,
                     (cumulative[end]-cumulative[a])/(end-a), np.maximum(hi, 0) if neutral else hi]
    return result[inv]


def observations(words, mask, books):
    """Return additive endpoint residual intervals and absolute intervals on safety-net frames."""
    layouts = layout_ids(words, mask)
    residual = np.full((len(words), 3, 16), np.nan)
    endpoint = np.full_like(residual, np.nan)
    for i, t in enumerate(books):
        at = np.flatnonzero(layouts == i)
        if not len(at):
            continue
        w, m = words[at], mask[at]
        stats = np.zeros((len(at), 3, 16))
        field = 6 if i == 0 else 7
        for book in t.regular:
            stats += regular_statistics(w, m, field, book)
            field += int(np.log2(len(book)))
        low, high = quotient_bounds(w, m, field, t.width, len(t.second))
        stats[:, :, :8] += lattice_statistics(t.first, low, high)
        stats[:, :, 8:] += [t.second.min(axis=0), t.second.mean(axis=0, dtype=float), t.second.max(axis=0)]
        residual[at] = stats
        if i == 1:
            for side in range(3):
                endpoint[at, side] = stabilize(stats[:, side]+t.fixed)
    return layouts, residual, endpoint
