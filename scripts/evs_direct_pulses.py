"""Signed, unshaped fixed-codebook pulses from directly observed primary EVS bits."""
from math import isqrt

import numpy as np

from evs_direct_acoustics import _observations


# TS 26.443 dec_gen_voic.c, lp_exc_d.c and inov_dec.c. Each start is
# immediately after the subframe pitch index and the one-bit LP selector.
_LAYOUTS = (
    (0x50, ((65, 28), (106, 28), (150, 28), (191, 36))),
    (0x58, ((63, 28), (103, 36), (151, 28), (191, 36))),
)

# fcb_pulse_track_joint_decode() unpacks little-endian 16-bit chunks, each
# transmitted MSB first. Within each list, the track index MSB comes first.
_TRACK_BITS = {
    28: (tuple(range(16, 25)), (*range(25, 28), *range(6)),
         tuple(range(6, 11)), tuple(range(11, 16))),
    36: tuple((32 + t, *range(8*t, 8*t + 8)) for t in range(4)),
}


def _track_vectors(pulses):
    """Inverse TS 26.443 D_ACELP_decode_arithtrack for one or two pulses."""
    count = 32 if pulses == 1 else 512
    vectors = np.zeros((count, 16), dtype=np.int8)
    for rank in range(count):
        # pulsestostates[k] is 2*k for one pulse, 2*k*k for two.
        last = rank // 2 if pulses == 1 else isqrt(rank // 2)
        sign = 1 if rank % 2 == 0 else -1
        vectors[rank, last] = sign
        if pulses == 2:
            remainder = (rank - 2 * last * last) // 2
            if remainder >= 2 * last:
                vectors[rank, last] += sign  # coincident pulses share sign
            else:
                vectors[rank, remainder // 2] = 1 if remainder % 2 == 0 else -1
    return vectors


_VECTORS = {5: _track_vectors(1), 9: _track_vectors(2)}


def fixed_codebook_pulses(direct_octets, direct_octet_mask):
    """Return signed pulses (..., 4, 64) and known tracks (..., 4, 4).

    Inputs have shape (..., 33), with a uint8 word and a boolean mask. For
    each known subframe/track, all 16 samples at positions track::4 are
    exact pre-shaping codebook values. The other tracks contain placeholders
    of zero. Applies to 13.2 kb/s SWB/TBE GENERIC and VOICED words only.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    samples = np.zeros((*words.shape[:-1], 4, 64), dtype=np.int8)
    known = np.zeros((*words.shape[:-1], 4, 4), dtype=bool)
    for mode, subframes in _LAYOUTS:
        eligible = mask[..., 0] & ((words[..., 0] & 0xfc) == mode)
        for sub, (start, width) in enumerate(subframes):
            for track, offsets in enumerate(_TRACK_BITS[width]):
                positions = start + np.asarray(offsets)
                octets = positions // 8
                present = eligible & mask[..., np.unique(octets)].all(axis=-1)
                known[..., sub, track] |= present
                # The other mode can have different visible tracks in this
                # subframe. Preserve any tracks it supplied on previous rows.
                if not present.any():
                    continue
                rank = np.zeros(np.count_nonzero(present), dtype=np.uint16)
                for bit, octet in zip(positions, octets):
                    rank = (rank << 1) | ((words[..., octet][present] >> int(7 - bit%8)) & 1)
                samples[..., sub, track::4][present] = _VECTORS[len(offsets)][rank]
    return samples, known
