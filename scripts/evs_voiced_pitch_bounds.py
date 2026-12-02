"""Read VOICED adaptive pitch ranges and exact lag changes from packet-receipted data."""
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_subframe_pitch import _index_bounds, _relative


def voiced_pitch_bounds(direct_octets, direct_octet_mask):
    """Return inclusive low and high lags and exact changes, in 12.8 kHz samples.

    Shapes are (..., 4) for four 5 ms subframes. A missing observation,
    unsupported mode or potentially invalid first index yields NaN. Later
    subframes require an unbroken chain of directly received relative indices.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    shape = (*words.shape[:-1], 4)
    lower, upper, change = (np.full(shape, np.nan) for _ in range(3))
    first, last = _index_bounds(words, mask, 52, 10)
    # The stock double-extended absolute index starts at 17 samples and
    # resets above 231.5. Leave a possibly reset interval unreported.
    present = mask[..., 0] & ((words[..., 0] & 0xfc) == 0x58)
    present &= (mask[..., 6] | mask[..., 7]) & (17 + last / 4 <= 231.5)
    low, high = 17 + first / 4, 17 + last / 4
    lower[..., 0] = np.where(present, low, np.nan)
    upper[..., 0] = np.where(present, high, np.nan)
    fraction_known = mask[..., 7]
    for sub, start in enumerate((97, 145, 185), 1):
        idx, largest = _index_bounds(words, mask, start, 5)
        present = present & (idx == largest)
        next_low = _relative(low, idx, radius=4, minimum=17)
        next_high = _relative(high, idx, radius=4, minimum=17)
        lower[..., sub] = np.where(present, next_low, np.nan)
        upper[..., sub] = np.where(present, next_high, np.nan)
        # With fixed fraction, all previous lags differ by an integer.
        # Clipping the rounded search window makes the change a monotone
        # nonincreasing function of that integer. Equal extremes suffice.
        step = next_low - low
        exact = present & fraction_known & (step == next_high - high)
        change[..., sub] = np.where(exact, step, np.nan)
        low, high = next_low, next_high
        fraction_known = present
    return lower, upper, change


def export_voiced_pitch(projection, output):
    """Save supported VOICED slots on the native timeline with explicit lag and change bounds."""
    with np.load(projection, allow_pickle=False) as src:
        ticks, words, mask = src["ticks"], src["direct_octets"], src["direct_octet_mask"]
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33):
        raise ValueError("expected twenty ordered slots per native tick")
    low, high, change = voiced_pitch_bounds(words, mask)
    row, slot = np.nonzero(np.isfinite(low[..., 0]))
    low, high, change = (a[row, slot].astype(np.float32) for a in (low, high, change))
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[row], slots=slot.astype(np.uint8),
                            mode_octets=words[row, slot, 0], lag_low=low, lag_high=high, exact_change=change)
    return dict(format="evs-voiced-pitch-bounds-v1", frames_with_bounds=len(slot),
                bounded_subframes=int(np.isfinite(low).sum()), exact_changes=int(np.isfinite(change).sum()),
                units="12.8 kHz core samples. Inclusive lag bounds in four consecutive 5 ms subframes. "
                      "Exact change is current lag minus previous lag within the same word. NaN means unavailable.")
