"""Receiver-only dispatch of directly observed words to equivalent EVS field layouts."""
import numpy as np

from evs_direct_acoustics import _observations


LAYOUT_VERSION = "kcbs-receiver-acelp-layout/2"


def core_field_words(direct_octets, direct_octet_mask):
    """Supply the GENERIC reader's selector for unsharpened GENERIC words.

    At 13.2 kb/s both 0x50..53 and 0x98..9b signal GENERIC/SWB/TBE with
    an 11.6 kb/s ACELP core. Only the formant sharpening flag differs in
    the signalling table. It is consumed by cb_shape(), after the signed
    pulse vector has been decoded. This view is for reading fields only.
    Use the original octets for exports, mode names, and codec synthesis.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    mode = words[..., 0]
    equivalent = mask[..., 0] & ((mode & 0xfc) == 0x98)
    if not np.any(equivalent):
        return words
    view = words.copy()
    view[..., 0][equivalent] = 0x50 | (mode[equivalent] & 3)
    return view
