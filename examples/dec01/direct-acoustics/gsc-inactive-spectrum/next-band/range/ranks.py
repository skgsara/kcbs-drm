"""All second-band EVS PVQ ranks compatible with a received INACTIVE word mask."""
from functools import lru_cache

import numpy as np


_FIRST_STEP = 268435455
# Stock 32-bit rc_help after the first 16-way update, second index size, raw suffix bits.
_GEOMETRY = {74: (1560671, 2736, 4), 98: (1048575, 256, 0)}


def _masked_ceiling(lower, mask, pattern):
    """Smallest unsigned code >= lower having every fixed bit in pattern, or 2**32."""
    differing = (lower ^ pattern) & mask
    # Copy the common prefix; increase the lowest permitted zero at or above
    # the highest forced difference, and set the suffix to its smallest value.
    exponent = np.frexp(differing)[1].astype(np.int64)
    first_difference = 1 << np.maximum(exponent - 1, 0)
    increases = ((~lower & (~mask | pattern)) & -first_difference) | (1 << 32)
    increase = increases & -increases
    smallest = (lower & -(increase << 1)) | increase | (pattern & (increase - 1))
    return np.where(differing == 0, lower, np.minimum(smallest, 1 << 32))


@lru_cache(maxsize=512)
def _expand(size, raw_bits, high_bitmap, raw_mask, raw_pattern, first_overflow):
    highs = np.flatnonzero(np.frombuffer(high_bitmap, np.bool_))
    suffixes = np.arange(1 << raw_bits)
    suffixes = suffixes[(suffixes & raw_mask) == raw_pattern]
    index = ((highs[:, None] << raw_bits) | suffixes).ravel()
    # pvq_decode sets an out-of-range rank to zero; a previous bad rank
    # leaves the persistent per-frame ber_occured_in_pvq flag set.
    index = np.where(index < size, index, 0)
    if first_overflow:
        index = np.append(index, 0)
    unique = np.unique(index).astype(np.int16)
    unique.setflags(write=False)
    return unique


def candidates(words, known, start):
    """List of read-only, sorted rank arrays, one per word with a common forward start.

    Inputs are N x 33 uint8 words and matching boolean octet receipts. Data in any
    unreceived octet is ignored. The caller establishes the INACTIVE layout.
    """
    words, known = np.asarray(words), np.asarray(known)
    if (words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8
            or known.shape != words.shape or known.dtype != np.bool_):
        raise ValueError("expected byte-valued 33-octet words and matching boolean receipt mask")
    if start not in _GEOMETRY:
        raise ValueError("second-band reader requires common forward start 74 or 98")
    step, size, raw_bits = _GEOMETRY[start]
    # The first uniform update preserves a range above 2**24. The second
    # symbol is decided from the original 32 bits, before its renormalization.
    offsets = start + np.arange(32)
    weights = 1 << np.arange(31, -1, -1, dtype=np.int64)
    obs = known[:, offsets // 8]
    mask = obs @ weights
    pattern = (((words[:, offsets // 8] >> (7 - offsets % 8)) & 1) & obs) @ weights
    # rc_offset before the two leading signs is 233. If raw_bits=4, the
    # four-bit get_indice begins at 227 and ends at 230, with stream MSB first.
    raw_mask = np.where(known[:, 28], (1 << raw_bits) - 1, 0)
    raw_pattern = (words[:, 28] >> 1) & raw_mask
    highest = pattern | (~mask & 0xffffffff)
    first_min = pattern // _FIRST_STEP
    first_max = highest // _FIRST_STEP

    max_high = (_FIRST_STEP - 1) // step
    delta_low = np.arange(max_high + 1, dtype=np.int64) * step
    delta_high = np.minimum(delta_low + step - 1, _FIRST_STEP - 1)
    result = []
    for i in range(0, len(words), 256):
        sl = slice(i, i + 256)
        accepted = np.zeros((len(mask[sl]), max_high + 1), np.bool_)
        for first in range(int(np.min(first_min[sl])), min(15, int(np.max(first_max[sl]))) + 1):
            rows = np.flatnonzero((first_min[sl] <= first) & (first <= first_max[sl]))
            if not len(rows):
                continue
            begin = first * _FIRST_STEP
            ceiling = _masked_ceiling(begin + delta_low, mask[sl][rows, None], pattern[sl][rows, None])
            accepted[rows] |= ceiling <= begin + delta_high
        for j, high_flags in enumerate(accepted):
            result.append(_expand(size, raw_bits, high_flags.tobytes(), int(raw_mask[i+j]),
                                  int(raw_pattern[i+j]), bool(first_max[i+j] >= 16)))
    return result
