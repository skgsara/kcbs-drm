"""Direct late-subframe pitch alternatives in 13.2 kb/s GENERIC SWB/TBE EVS."""
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_subframe_pitch import _index_bounds, _mid_generic, _relative


def generic_pitch_pairs(direct_octets, direct_octet_mask):
    """Return (..., branch, subframe) lags in samples at the 12.8 kHz core rate.

    Axis -2 gives the extended and restrained alternatives, respectively.
    Axis -1 gives subframes 2 and 3 (zero-based). Each branch uses a single
    quantizer selection for both subframes. NaN marks an unavailable value.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    result = np.full((*words.shape[:-1], 2, 2), np.nan, dtype=np.float32)
    generic = mask[..., 0] & np.isin(words[..., 0] & 0xfc, (0x50, 0x98))
    late = generic & mask[..., 17] & mask[..., 18]
    if not np.any(late):
        return result

    first_min, first_max = _index_bounds(words, mask, 54, 10)
    lo0, hi0 = 20 + first_min / 4, 20 + first_max / 4
    # Absolute indices exceeding 231.5 reset to 64. For a straddling
    # interval 231.5 is a conservative upper bound; both 64 and 231.5
    # force the same restrained branch even at the smallest relative index.
    illegal = lo0 > 231.5
    reset = hi0 > 231.5
    lo0 = np.where(illegal, 64, np.where(reset, np.minimum(lo0, 64), lo0))
    hi0 = np.where(illegal, 64, np.minimum(hi0, 231.5))
    second_min, second_max = _index_bounds(words, mask, 99, 6)
    lo1 = _relative(lo0, second_min, radius=8, minimum=18)
    hi1 = _relative(hi0, second_max, radius=8, minimum=18)

    mid = ((words[..., 17].astype(np.uint16) & 15) << 5) | (words[..., 18] >> 3)
    final = words[..., 23] >> 2
    for branch, allowed in enumerate((lo1 < 50, hi1 >= 50)):
        visible = late & allowed
        lag = _mid_generic(mid.astype(np.int16), restrained=bool(branch))
        last = _relative(lag, final, radius=8, minimum=34 if branch else 18)
        result[..., branch, 0] = np.where(visible, lag, np.nan)
        result[..., branch, 1] = np.where(visible & mask[..., 23], last, np.nan)
    return result


def exact_pair_change(pairs):
    """Return the signed sf3−sf2 period change if every possible branch agrees."""
    delta = pairs[..., 1] - pairs[..., 0]
    extended, restrained = delta[..., 0], delta[..., 1]
    agree = np.isnan(extended) | np.isnan(restrained) | (extended == restrained)
    return np.where(agree, np.fmax(extended, restrained), np.nan)


def export_generic_pitch(projection, output):
    with np.load(projection, allow_pickle=False) as src:
        ticks, words, mask = src['ticks'], src['direct_octets'], src['direct_octet_mask']
    if (ticks.ndim != 1 or ticks.dtype.kind not in 'iu' or np.any(ticks < 0)
            or np.any(ticks[1:] <= ticks[:-1]) or words.shape != (len(ticks), 20, 33)):
        raise ValueError('expected twenty slots per ordered native tick')
    grid = generic_pitch_pairs(words, mask)
    row, slot = np.nonzero(np.isfinite(grid[..., 0]).any(axis=-1))
    pairs = grid[row, slot]
    delta = exact_pair_change(pairs)
    available = np.isfinite(pairs).any(axis=1)
    distinct = np.isfinite(pairs).all(axis=1) & (pairs[:, 0] != pairs[:, 1])
    with Path(output).open('xb') as target:
        np.savez_compressed(target, ticks=ticks[row], slots=slot.astype(np.uint8),
                            mode_octets=words[row, slot, 0], lag_samples=pairs, exact_change_samples=delta)
    return dict(format='evs-generic-pitch-pairs-v1', frames=len(slot), subframes=int(available.sum()),
                subframes_with_two_periods=int(distinct.sum()), exact_lag_changes=int(np.isfinite(delta).sum()),
                exact_changes_with_two_periods=int((np.isfinite(delta) & distinct.any(axis=1)).sum()),
                layout='lag_samples[row,branch,subframe] in 12.8 kHz samples. Branch 0 is extended and 1 is '
                       'restrained. Subframes are the third and fourth in the word. Read a whole row of a '
                       'branch together. NaN means unavailable. Changes are fourth minus third.')
