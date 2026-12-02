"""Conservative first-subframe glottal facts independent of unreceived syntax."""
import numpy as np

from evs_direct_acoustics import _observations
from evs_transition_glottal import transition_glottal


def first_subframe(direct_octets, direct_octet_mask):
    """Return uncertainty for 0x61 and guaranteed post-adaptation samples for TC_0_0.

    For 0x61 all possible first-onset centers are in center_mask. Unknown
    sign/gain use -1. For 0x62/63 only proto['prototype'][post_exact]
    is also certified as the adaptive excitation after pred_lt4_tc().
    All arrays have a source-row map; positions are at 12.8 kHz.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    if words.ndim != 2:
        raise ValueError("expected frame-major observations")
    rows = np.flatnonzero((words[:, 0] == 0x61) & mask[:, [0, 8, 9]].all(axis=1))
    b8, b9 = words[rows, 8], words[rows, 9]
    # Three-bit TC_0_192 prefix: position at [63,69); first bit is missing.
    # Four-bit TC_0_64/TC_0_128 prefix: position at [64,70), fully observed.
    p5, p6 = b8 >> 3, b8 >> 2
    centers = np.arange(64)
    center_mask = (
        (centers == p5[:, None]) | (centers == (p5 + 32)[:, None]) | (centers == p6[:, None]))
    short_sign, long_sign = (b8 >> 2) & 1, (b8 >> 1) & 1
    short_gain, long_gain = ((b8 & 3) << 1) | (b9 >> 7), ((b8 & 1) << 2) | (b9 >> 6)
    def common(a, b):
        return np.where(a == b, a.astype(np.int8), np.int8(-1))

    proto = transition_glottal(words, mask)
    # TC_0_0 lag is 64 or PIT_MIN-1 + floor(index/2), where index >= 1.
    # The adding loop begins at the integer lag. The whole addition is
    # skipped if lag + position - L_IMPULSE2 >= 64.
    exact = (centers < 33) | (proto["position"][:, None] >= 39)
    return dict(source_row_61=rows, center_mask=center_mask,
                sign_bit=common(short_sign, long_sign), gain_index=common(short_gain, long_gain),
                source_row_00=proto["source_row"], prototype=proto["prototype"], post_exact=exact)
