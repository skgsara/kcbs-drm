"""Direct SWB time-domain bandwidth-extension parameters in 13.2 kb/s EVS."""
import numpy as np

from evs_direct_acoustics import _observations


# TS 26.443 rom_com.c, SHBCB_SubGain5bit. Each row represents four 5 ms
# amplitude factors in log10 units. The reference converts float32 table
# values to double for pow(10, x), then rounds to float32.
_SUBGAIN_LOG = np.array([
    [-0.1457681, -0.4764620, -0.4013963, -0.3677013],
    [-0.4313035, -0.3313996, -0.3050383, -0.2133066],
    [-1.0206577, -0.9364462, -0.0586007, -0.4846374],
    [-1.6047017, -0.3614168, -0.3000874, -0.2672006],
    [-0.0931186, -0.4041055, -0.5172903, -0.5874190],
    [-0.4911704, -0.2494092, -0.5456603, -0.1857298],
    [-0.2215641, -0.3130259, -0.3029806, -0.4504822],
    [-0.0164831, -1.1390385, -1.4790464, -1.5514144],
    [-0.5643114, -0.4608741, -0.3408080, -0.1252954],
    [-0.1276388, -0.2821012, -0.5614353, -0.8928169],
    [-0.2834879, -0.1340739, -0.6259241, -0.5918277],
    [-0.1487753, -0.5728573, -0.7163700, -0.2789117],
    [-0.8768165, -0.6980218, -0.5036601, -0.0499640],
    [-0.9883066, -0.9968036, -1.0402167, -0.0137106],
    [-0.3300310, -0.5241924, -0.4624851, -0.1401303],
    [-1.6058040, -1.3385040, -0.4591369, -0.1534372],
    [-0.1989556, -0.2591312, -0.4850197, -0.4037134],
    [-0.1111035, -0.3369072, -0.9321365, -1.2062822],
    [-0.2261946, -0.2280687, -0.3570638, -0.6421078],
    [-0.6153073, -0.2471987, -0.2481002, -0.3052209],
    [-0.2385272, -0.6048125, -0.1758713, -0.5861754],
    [-0.0317327, -0.6809157, -0.7702834, -0.7792925],
    [-0.2770282, -0.3142404, -0.3788958, -0.2723185],
    [-0.2970077, -0.4682712, -0.2584636, -0.2690060],
    [-0.5592654, -0.8185204, -0.1815633, -0.2389702],
    [-0.7487352, -0.4618911, -0.2345186, -0.1725288],
    [-0.4382800, -0.2999320, -0.1591911, -0.5732270],
    [-0.3830038, -0.1750423, -0.3638722, -0.3974119],
    [-0.7911282, -0.0631017, -0.5198654, -0.6708761],
    [-0.5033713, -0.4643340, -0.1527029, -0.3067638],
    [-0.3547296, -0.3050630, -0.2355810, -0.3526833],
    [-1.0319320, -0.3646283, -0.2706210, -0.1999401],
], dtype=np.float32)
_SUBGAIN = (10.0 ** _SUBGAIN_LOG.astype(np.float64)).astype(np.float32)
_FRAME_LOG = np.arange(32, dtype=np.float32) * np.float32(.15) - np.float32(1)
_FRAME_GAIN = (10.0 ** _FRAME_LOG.astype(np.float64)).astype(np.float32)

# First entry of the five lower prototype LSF indices, before mirroring,
# reversal and minimum-spacing adjustment in dequantizeSHBparams().
_FIRST_LSF = np.array([
    0.01798018, 0.02359377, 0.02790103, 0.03181538,
    0.03579450, 0.03974377, 0.04364637, 0.04754591,
    0.05181858, 0.05624165, 0.06022101, 0.06419064,
    0.06889389, 0.07539274, 0.08504436, 0.10014875,
], dtype=np.float32)


# TS 26.443, lsf_q_cb_3b and mirror_point_q_cb, in normalized cycles per sample.
_FIFTH_INCREMENT = np.array([0.02070812, 0.02978384, 0.03800822, 0.04548685,
                             0.05307309, 0.06137543, 0.07216742, 0.09013262], dtype=np.float32)
_MIRROR_OFFSET = np.array([0.01436178, 0.02111641, 0.02735687, 0.03712105], dtype=np.float32)


def _tbe_mode(words, mask):
    # GENERIC/VOICED SWB/TBE with sharpening, plus unsharpened GENERIC.
    # TRANSITION has a variable bit offset even at the same core bitrate.
    return mask[..., 0] & np.isin(words[..., 0] & 0xfc, (0x50, 0x58, 0x98))


def superhighband_gains(direct_octets, direct_octet_mask):
    """Return shape index, frame index, four linear subgains and one linear frame gain.

    For projected words of shape (..., 33), the subgains have shape (..., 4)
    and the other arrays have shape (...). Indices are -1 and gains NaN
    where the field is unavailable. These are dequantized extension controls
    before history-dependent smoothing; neither is a PCM level.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    eligible = _tbe_mode(words, mask)
    shape_ok = eligible & mask[..., 29]
    frame_ok = shape_ok & mask[..., 30]
    shape_index = np.full(eligible.shape, -1, np.int8)
    frame_index = np.full_like(shape_index, -1)
    subgains = np.full((*eligible.shape, 4), np.nan, np.float32)
    frame_gain = np.full(eligible.shape, np.nan, np.float32)

    # MSB-first word bits [233,238) and [238,243).
    shape_index[shape_ok] = (words[..., 29][shape_ok] >> 2) & 31
    frame_index[frame_ok] = ((words[..., 29][frame_ok] & 3) << 3) | (words[..., 30][frame_ok] >> 5)
    subgains[shape_ok] = _SUBGAIN[shape_index[shape_ok]]
    frame_gain[frame_ok] = _FRAME_GAIN[frame_index[frame_ok]]
    return shape_index, frame_index, subgains, frame_gain


def superhighband_first_lsf(direct_octets, direct_octet_mask):
    """Return first lower prototype LSF (index, normalized cycles/sample).

    This transmitted quantizer at [243,247) precedes reconstructing the rest
    of the superhigh-band envelope. Missing output is (-1, NaN).
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    direct = _tbe_mode(words, mask) & mask[..., 30]
    index = np.full(direct.shape, -1, np.int8)
    lsf = np.full(direct.shape, np.nan, np.float32)
    index[direct] = (words[..., 30][direct] >> 1) & 15
    lsf[direct] = _FIRST_LSF[index[direct]]
    return index, lsf

def superhighband_tenth_lsf(direct_octets, direct_octet_mask):
    """Exact tenth post-spacing SHB LSF, or NaN when the direct condition is absent.

    If the second prototype index begins with one, every compatible lower-LSF
    codebook and mapping grid leaves the highest flipped LSF fixed. The smallest
    first prototype hits the stock upper spacing guard (SPC_plus).
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    packed = words[..., 30]
    valid = _tbe_mode(words, mask) & mask[..., 30] & ((packed & 1) != 0)
    first = (packed >> 1) & 15
    spacing_limit = np.float32(.5) - np.float32(.0234952) * np.float32(1.001)
    fixed = np.minimum(np.float32(.5) - _FIRST_LSF[first], spacing_limit)
    return np.where(valid, fixed, np.float32(np.nan))


def superhighband_spectral_tail(direct_octets, direct_octet_mask):
    """Read TBE prototype spacing and upper-grid controls from the last octet.

    Field indices use -1 for absent data. The fourth spacing index supplies only
    its low bit. The fifth spacing and mirror offset are pre-reordering additive
    codebook terms in normalized cycles/sample, not absolute filter frequencies.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    valid = _tbe_mode(words, mask) & mask[..., 32]
    # int16, so that np.where can pair each field with -1; NumPy 2 keeps uint8 and rejects -1.
    tail = words[..., 32].astype(np.int16)
    # Fifth LSF follows four preceding indices of widths 4, 4, 3 and 3.
    # Its 3 bits and both 2-bit mapping indices immediately follow bit 256.
    low_bit = np.where(valid, tail >> 7, -1).astype(np.int8)
    fifth = np.where(valid, (tail >> 4) & 7, -1).astype(np.int8)
    mirror = np.where(valid, (tail >> 2) & 3, -1).astype(np.int8)
    grid = np.where(valid, tail & 3, -1).astype(np.int8)
    increment = np.where(valid, _FIFTH_INCREMENT[fifth], np.float32(np.nan))
    offset = np.where(valid, _MIRROR_OFFSET[mirror], np.float32(np.nan))
    return low_bit, fifth, increment, mirror, offset, grid
