"""Adaptive-codebook excitation filter selectors in 13.2 kb/s primary EVS."""
import numpy as np

from evs_direct_acoustics import _observations


def adaptive_excitation_filter(direct_octets, direct_octet_mask):
    """Read the transmitted one-bit selector for each 5 ms ACELP subframe.

    Word and evidence inputs have shape (..., 33). Return int8 (..., 4).
    Zero applies the centered [0.18, 0.64, 0.18] FIR to the predicted pitch
    excitation. One leaves that excitation full-band. Minus one means the
    layout or selector is unavailable. The fixed-codebook excitation is
    added later and is outside this filter.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    result = np.full((*words.shape[:-1], 4), -1, np.int8)
    mode = words[..., 0] & 0xfc
    layouts = (
        ((mode == 0x50) | (mode == 0x98), (64, 105, 149, 190)),
        (mode == 0x58, (62, 102, 150, 190)),
    )
    for applicable, positions in layouts:
        for subframe, bit in enumerate(positions):
            column, offset = divmod(bit, 8)
            visible = mask[..., 0] & applicable & mask[..., column]
            selector = (words[..., column] >> (7 - offset)) & 1
            result[..., subframe] = np.where(visible, selector, result[..., subframe])
    return result
