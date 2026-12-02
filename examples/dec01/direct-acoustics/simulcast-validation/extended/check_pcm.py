"""Offline eSTOI of one frozen 32 kHz receiver slice against the 12 kHz AM reference."""
from numbers import Integral

import numpy as np


def waveform_quality(samples, am, start_slot, origin_slot, delay):
    """Score an already sliced native-slot interval using the fixed AM timing.

    start_slot and origin_slot are absolute native EVS slot coordinates. delay
    is the signed fine delay in 12.8 kHz samples, in addition to −5.26 seconds.
    The caller supplies a gap-free receiver interval and the full AM file.
    """
    from pystoi import stoi

    if not all(isinstance(x, Integral) for x in (start_slot, origin_slot, delay)):
        raise ValueError("slots and delay must be integer native coordinates")
    samples = np.asarray(samples)
    if samples.ndim != 1 or not len(samples) or len(samples) % 640:
        raise ValueError("expected a mono receiver slice spanning whole 20 ms frames")
    if samples.dtype.kind == "i" and samples.dtype.itemsize == 2:
        estimate = samples.astype(np.float64) / 32768.
    elif samples.dtype.kind == "f":
        estimate = samples.astype(np.float64, copy=False)
    else:
        raise ValueError("expected float or signed 16-bit receiver audio")
    am = np.asarray(am)
    if am.ndim != 1 or am.dtype.kind != "f" or not np.isfinite(estimate).all():
        raise ValueError("expected finite receiver samples and a mono floating-point AM reference")

    # In AM sample units the grid is exactly at multiples of 1/16 sample.
    # One native word = 240 AM samples, −5.26 s = −63,120 AM samples,
    # one fine-delay sample = 15/16 AM sample, one receiver sample = 3/8.
    first = (int(start_slot) - int(origin_slot)) * 240 - 63120 + int(delay) * 15 / 16
    grid = first + np.arange(len(estimate), dtype=np.float64) * (3 / 8)
    begin, end = int(np.floor(grid[0])), int(np.ceil(grid[-1])) + 1
    if begin < 0 or end > len(am):
        raise ValueError("AM reference does not cover the complete interval")
    source = am[begin:end]
    if not np.isfinite(source).all():
        raise ValueError("AM reference contains nonfinite samples in the scored interval")
    reference = np.interp(grid, np.arange(begin, end), source)

    # pystoi dithers X and Y inside the extended score. Reproduce the published
    # seed for each score, while keeping the caller's random stream intact.
    prior_state = np.random.get_state()
    try:
        np.random.seed(20261202)
        fixed = float(stoi(reference, estimate, 32000, extended=True))
        np.random.seed(20261202)
        shifted = float(stoi(np.roll(reference, 5 * 32000), estimate, 32000, extended=True))
    finally:
        np.random.set_state(prior_state)
    return dict(fixed=fixed, shifted=shifted, frames=len(estimate) // 640, seconds=len(estimate) / 32000)
