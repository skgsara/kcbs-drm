"""Export acoustic pitch estimates on the native coordinates of complete VOICED words."""
from pathlib import Path

import numpy as np

from evs_pitch_trajectory import estimate_trajectory


def export_estimated_voiced_pitch(bounds, output):
    """Use only finite four-subframe intervals from the received VOICED pitch archive."""
    with np.load(bounds, allow_pickle=False) as observed:
        ticks, slots = observed["ticks"], observed["slots"]
        modes, low, high = observed["mode_octets"], observed["lag_low"], observed["lag_high"]
    if (ticks.ndim != 1 or slots.shape != ticks.shape or modes.shape != ticks.shape
            or ticks.dtype.kind not in "ui" or slots.dtype.kind not in "ui" or modes.dtype != np.uint8
            or low.shape != (len(ticks), 4) or high.shape != low.shape
            or low.dtype.kind != "f" or high.dtype.kind != "f"):
        raise ValueError("invalid VOICED pitch archive dimensions or dtype")
    if (np.any(ticks < 0) or np.any(ticks > 3 * 0xffffffff + 2) or np.any(slots < 0) or np.any(slots >= 20)
            or np.any((modes & 0xfc) != 0x58)):
        raise ValueError("unexpected VOICED mode or counter/phase/slot coordinate")
    coords = ticks.astype(np.int64) * 20 + slots.astype(np.int64)
    if np.any(np.diff(coords) <= 0):
        raise ValueError("VOICED pitch rows must have unique, ascending coordinates")
    known = np.isfinite(low)
    if (not np.array_equal(known, np.isfinite(high)) or np.any(np.isinf(low)) or np.any(np.isinf(high))
            or np.any(low[known] <= 0) or np.any(high[known] < low[known])):
        raise ValueError("invalid observed pitch interval")
    complete = known.all(axis=1)
    coords = coords[complete]
    lag = estimate_trajectory(coords, low[complete].astype(np.float64), high[complete].astype(np.float64))
    starts = np.r_[True, np.diff(coords) != 1][:len(coords)]
    ends = np.r_[np.diff(coords) != 1, True][:len(coords)]
    run_lengths = coords[ends] - coords[starts] + 1
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[complete], slots=slots[complete], mode_octets=modes[complete],
                            estimated_lag_samples=lag, estimated_pitch_hz=12800. / lag,
                            run_first_coordinate=np.repeat(coords[starts], run_lengths),
                            run_last_coordinate=np.repeat(coords[ends], run_lengths))
    return dict(format="kcbs-estimated-voiced-pitch-v1", estimated_frames=len(lag), estimated_subframes=lag.size,
                runs=len(run_lengths), singleton_runs=int((run_lengths == 1).sum()),
                longest_run_frames=int(run_lengths.max(initial=0)),
                quantity="Estimated lag in 12.8 kHz samples and estimated pitch in Hz for four 5 ms subframes per word.",
                method="The fit uses past and future bounds within each consecutive run of complete VOICED words. "
                       "A shared period shift preserves measured within-word changes. The boundary prior is 1.5 semitones. "
                       "An isolated word retains its arithmetic midpoint.",
                coordinates="Run endpoints are inclusive tick * 20 + slot coordinates. Tick equals 3 * counter + phase.",
                validation="examples/dec01/direct-acoustics/voiced-pitch/trajectory/result.json")
