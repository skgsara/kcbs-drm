"""Directly determined signed ACELP innovation samples in 13.2 kb/s SWB/TBE transitions."""
import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_partial_pulses import _CONSENSUS, _UNKNOWN
from evs_direct_pulses import _TRACK_BITS


# (First bit of fixed-codebook index, width) for each of four subframes.
# TS 26.443, 12.8 kHz / 11.6 kb/s core: tc_classif and transition_dec
# advance the adaptive parameters; decod_tran reads innovation then gains.
# IDs are the stock TC_* constants or the first onset's subframe sample.
_LAYOUTS = {
    1:   ((77, 28), (117, 28), (158, 28), (199, 28)),  # TC_0_0
    2:   ((74, 28), (116, 28), (157, 28), (198, 28)),  # TC_0_64
    3:   ((74, 28), (108, 28), (147, 36), (196, 28)),  # TC_0_128
    4:   ((73, 28), (107, 36), (146, 28), (185, 36)),  # TC_0_192
    64:  ((60, 28), (104, 36), (156, 28), (197, 28)),
    128: ((61, 28), (92, 28), (141, 28), (185, 36)),
    192: ((61, 28), (92, 36), (131, 28), (184, 36)),
}
# The physical transport omits octet 1. The class prefix can always be
# represented by this set of layouts without consuming that octet.
_MODE_CLASSES = {0x62: (1,), 0x63: (1,), 0x61: (2, 3, 4), 0x60: (64, 128, 192)}
_DIRECT = np.arange(33) % 3 != 1


def _rank_samples(words, visible, start, offsets):
    """Apply an existing public arithmetic-track consensus to the received bits."""
    digits = np.zeros(len(words), dtype=np.uint16)
    for offset in offsets:
        octet, bit = divmod(start + offset, 8)
        bit_value = (words[:, octet] >> (7 - bit)) & 1
        digits = 3 * digits + np.where(visible[:, octet], bit_value, np.uint8(2))
    return _CONSENSUS[len(offsets)][digits]


def transition_innovation(direct_octets, direct_octet_mask):
    """Return (signed int8 samples, boolean evidence), each (..., 4, 64).

    Values refer to the unshaped fixed-codebook vector on the 12.8 kHz
    core grid. An exact zero is marked true. An unsupported sample has
    a zero placeholder and false mask. Every compatible transition layout
    must give the same value; the class itself is never imputed.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    shape = (*words.shape[:-1], 4, 64)
    mask = mask.reshape(-1, 33) & _DIRECT
    words = np.where(mask, words.reshape(-1, 33), np.uint8(0))
    output = np.full((len(words), 4, 64), np.int8(_UNKNOWN))
    for mode, classes in _MODE_CLASSES.items():
        rows = np.flatnonzero(mask[:, 0] & (words[:, 0] == mode))
        if not len(rows):
            continue
        observed, visible = words[rows], mask[rows]
        for sf in range(4):
            layouts = sorted({_LAYOUTS[tc][sf] for tc in classes})
            for track in range(4):
                shared = None
                for start, width in layouts:
                    values = _rank_samples(observed, visible, start, _TRACK_BITS[width][track])
                    if shared is None:
                        shared = values
                    else:
                        shared = np.where(values == shared, shared, np.int8(_UNKNOWN))
                output[rows, sf, track::4] = shared
    known = output != _UNKNOWN
    return np.where(known, output, np.int8(0)).reshape(shape), known.reshape(shape)
