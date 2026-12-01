"""Direct adaptive-codebook pitch indices and unambiguous lags at 13.2 kb/s."""
import numpy as np

from evs_direct_acoustics import _observations


# Word bits are MSB first. These SWB/TBE 11.6 kb/s core layouts differ.
_LAYOUTS = {
    0x50: ((54, 10), (99, 6), (140, 9), (184, 6)),  # GENERIC
    0x58: ((52, 10), (97, 5), (145, 5), (185, 5)),   # VOICED
}


def _index_bounds(words, mask, start, width):
    """Extrema from transmitted bits; crossing an unavailable octet widens the interval."""
    low = np.zeros(words.shape[:-1], np.int16)
    high = np.zeros_like(low)
    for bit in range(start, start + width):
        column, offset = divmod(bit, 8)
        value = (words[..., column] >> (7-offset)) & 1
        visible = mask[..., column]
        low = (low << 1) | np.where(visible, value, 0)
        high = (high << 1) | np.where(visible, value, 1)
    return low, high


def _first_lag_bounds(low, high, base):
    """pit_Q_dec uses 10-bit absolute quarter samples, and resets invalid pitch to 64."""
    lo = base + low / 4
    hi = base + high / 4
    # A range straddling the last legal value also admits the stock error
    # path. An entirely illegal field provides no pitch evidence.
    may_reset = hi > 231.5
    illegal = lo > 231.5
    lo = np.where(illegal, base, np.where(may_reset, np.minimum(lo, 64), lo))
    hi = np.where(may_reset, 231.5, hi)
    return lo, hi


def _relative(previous, index, radius, minimum):
    """limit_T0() followed by delta_pit_dec(4) for these subframes."""
    origin = np.clip(np.floor(previous + 0.5) - radius, minimum, 231 - (2*radius-1))
    return origin + index / 4


def _mid_generic(index, restrained):
    """abs_pit_dec() 9-bit absolute pitch, piecewise quarter/half/integer samples."""
    minimum, half, whole = (34, 128, 160) if restrained else (20, 116, 128)
    a = 4 * (half - minimum)
    b = a + 2 * (whole - half)
    return np.where(index < a, minimum + index / 4,
                    np.where(index < b, half + (index-a) / 2, whole + (index-b)))


def subframe_pitch(direct_octets, direct_octet_mask):
    """Return (raw index, lag in 12.8 kHz samples, Hz), each shaped (..., 4).

    For GENERIC (0x50..0x53), subframes 0 and 2 have absolute-coded indices,
    and 1 and 3 are differential. For VOICED (0x58..0x5b), only 0 is absolute-
    coded. A directly received differential index remains reportable even
    when the previous pitch window is unknown. Report lag/Hz only if the
    complete current index is present and the possible lags coincide.
    Unknown entries are -1 (index) or NaN (lag/Hz). No inter-frame state.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    index = np.full((*words.shape[:-1], 4), -1, np.int16)
    lag = np.full(index.shape, np.nan)
    for mode, fields in _LAYOUTS.items():
        eligible = mask[..., 0] & ((words[..., 0] & 0xfc) == mode)
        if not eligible.any():
            continue
        bounds = [_index_bounds(words, mask, start, width) for start, width in fields]
        generic = mode == 0x50
        radius = 8 if generic else 4
        # Extended relative lower limit includes L_INTERPOL = 17.
        minimum = 18 if generic else 17
        lo0, hi0 = _first_lag_bounds(*bounds[0], 20 if generic else 17)
        lo1 = _relative(lo0, bounds[1][0], radius, minimum)
        hi1 = _relative(hi0, bounds[1][1], radius, minimum)
        possible = [(lo0, hi0), (lo1, hi1)]
        if generic:
            # pit_decode tests the previous *integer* lag > 49. Preserve the
            # branch through subframe 3, including its different lower clamp.
            can_restrain = np.floor(hi1) > 49
            can_extend = np.floor(lo1) <= 49
            lower, upper = [], []
            lower_next, upper_next = [], []
            for restrained, allowed in ((True, can_restrain), (False, can_extend)):
                lo2 = _mid_generic(bounds[2][0], restrained)
                hi2 = _mid_generic(bounds[2][1], restrained)
                lower.append(np.where(allowed, lo2, np.inf))
                upper.append(np.where(allowed, hi2, -np.inf))
                floor = 34 if restrained else 18
                lower_next.append(np.where(allowed, _relative(lo2, bounds[3][0], 8, floor), np.inf))
                upper_next.append(np.where(allowed, _relative(hi2, bounds[3][1], 8, floor), -np.inf))
            possible.extend(((np.minimum(*lower), np.maximum(*upper)),
                             (np.minimum(*lower_next), np.maximum(*upper_next))))
        else:
            lo, hi = lo1, hi1
            for low, high in bounds[2:]:
                lo = _relative(lo, low, radius, minimum)
                hi = _relative(hi, high, radius, minimum)
                possible.append((lo, hi))
        for sub, ((low, high), (first, last)) in enumerate(zip(bounds, possible)):
            direct = eligible & (low == high)
            known = direct & (first == last)
            index[..., sub][direct] = low[direct]
            lag[..., sub][known] = first[known]
    return index, lag, 12800.0 / lag
