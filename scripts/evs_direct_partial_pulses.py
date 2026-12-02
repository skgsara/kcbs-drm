"""Exact samples of primary EVS GENERIC/VOICED fixed-codebook tracks."""
import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_pulses import _LAYOUTS, _TRACK_BITS, _VECTORS


# All possible amplitudes of the public one- and two-pulse tracks are -2..2.
_UNKNOWN = -128


def _consensus_table(width):
    """Tabulate each output sample shared across both sides of a missing bit."""
    table = _VECTORS[width].reshape((2,) * width + (16,))
    for axis in range(width):
        zero, one = np.take(table, 0, axis), np.take(table, 1, axis)
        shared = np.where(zero == one, zero, np.int8(_UNKNOWN))
        table = np.concatenate((table, np.expand_dims(shared, axis)), axis=axis)
    return table.reshape(3**width, 16)


# MSB-first ternary digits 0 / 1 / 2 select a received zero / one / missing
# bit. The tables are fixed by TS 26.443 before any input is examined.
_CONSENSUS = {width: _consensus_table(width) for width in _VECTORS}


def partial_fixed_codebook_pulses(direct_octets, direct_octet_mask):
    """Return signed pre-shaping samples and their individual evidence mask.

    Inputs are uint8 33-octet primary 13.2 kb/s SWB/TBE words and matching
    boolean receipt masks, with arbitrary leading dimensions. The result
    shapes are (..., 4, 64), on the 12.8 kHz excitation grid. An exact zero
    has its evidence mask set. Unresolved samples contain zero placeholders.
    Includes the complete tracks returned by fixed_codebook_pulses().
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    shape = (*words.shape[:-1], 4, 64)
    words, mask = words.reshape(-1, 33), mask.reshape(-1, 33)
    samples = np.zeros((len(words), 4, 64), np.int8)
    known = np.zeros(samples.shape, bool)
    for mode, subframes in _LAYOUTS:
        eligible = mask[:, 0] & ((words[:, 0] & 0xfc) == mode)
        if not eligible.any():
            continue
        # Erase placeholders before extracting any track bits.
        visible = mask[eligible]
        observed = np.where(visible, words[eligible], np.uint8(0))
        for sub, (start, width) in enumerate(subframes):
            for track, offsets in enumerate(_TRACK_BITS[width]):
                index = np.zeros(len(observed), np.uint16)
                for offset in offsets:
                    octet, bit = divmod(start + offset, 8)
                    value = (observed[:, octet] >> (7 - bit)) & 1
                    index = index * 3 + np.where(visible[:, octet], value, np.uint8(2))
                row = _CONSENSUS[len(offsets)][index]
                exact = row != _UNKNOWN
                samples[eligible, sub, track::4] = np.where(exact, row, np.int8(0))
                known[eligible, sub, track::4] = exact
    return samples.reshape(shape), known.reshape(shape)
