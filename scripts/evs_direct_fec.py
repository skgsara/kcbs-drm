"""Directly signalled FEC class in a primary 13.2 kb/s SWB/TBE GENERIC word."""
import numpy as np

from evs_direct_acoustics import _observations

# Classes at return from FEC_pos_dec() on a successfully parsed GENERIC
# frame. Code 2 may be changed to SIN_ONSET after FEC_dec_class() returns.
FEC_CLASS_OPTIONS = (
    ("UNVOICED_CLAS",),
    ("UNVOICED_TRANSITION", "VOICED_TRANSITION"),
    ("VOICED_CLAS", "SIN_ONSET"),
    ("ONSET",),
)


def generic_fec_class(direct_octets, direct_octet_mask):
    """Return the raw two-bit FEC class index, or -1 without the mode and index.

    Zero-based MSB-first bits [48,50) are in word octet 6. For codes
    1 and 2, FEC_CLASS_OPTIONS contains both possible stock classifications
    because the previous good decoder classification is also an input.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    mode = words[..., 0] & 0xfc
    direct = mask[..., 0] & mask[..., 6] & ((mode == 0x50) | (mode == 0x98))
    return np.where(direct, (words[..., 6] >> 6).astype(np.int8), np.int8(-1))


def generic_fec_history(ticks, words, known, indices):
    """Resolve additional GENERIC classes on a timeline of successfully parsed words.

    MODE1 carries the GENERIC class into the next good frame as last_good.
    The supported VOICED profile sets it to VOICED_CLAS from the mode alone.
    A gap, missing observation or unsupported profile starts a new history.
    Only emit a class when all possible histories give the same result and
    the current two-bit index alone would have been ambiguous.
    """
    resolved = np.full(indices.shape, "", dtype=object)
    previous = ()
    last_tick = None
    for row, tick in enumerate(ticks):
        tick = int(tick)
        if last_tick is None or tick != (last_tick + 1) % (3 * 2**32):
            previous = ()
        last_tick = tick
        for slot, index in enumerate(indices[row]):
            if known[row, slot, 0] and (words[row, slot, 0] & 0xfc) == 0x58:
                previous = ("VOICED_CLAS",)
            elif index < 0:
                previous = ()
            else:
                options = FEC_CLASS_OPTIONS[index]
                if len(options) == 2 and previous:
                    if index == 1:
                        low = ("UNVOICED_CLAS", "UNVOICED_TRANSITION")
                        choices = {"UNVOICED_TRANSITION" if name in low else "VOICED_TRANSITION" for name in previous}
                    else:
                        choices = {"SIN_ONSET" if name == "UNVOICED_CLAS" else "VOICED_CLAS" for name in previous}
                    if len(choices) == 1:
                        options = (choices.pop(),)
                        resolved[row, slot] = options[0]
                previous = options
    return resolved
