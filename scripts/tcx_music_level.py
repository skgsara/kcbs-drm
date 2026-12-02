"""Estimate 20 ms TCX music levels in dB relative to each complete reception run."""
import csv
from pathlib import Path

import numpy as np

from evs_direct_tcx import tcx_envelope_fields
from project_evs_group import DIRECT_COLUMNS


# Three public music donors, fitted in examples/dec01/direct-acoustics/on-air-level.
COEFFICIENTS_DB = (0.383600285157722, -0.7380273425533421, 0.3550629928753027, -0.7360589462037392)
COLUMNS = ("tick", "slot", "run_first_coordinate", "run_last_coordinate", "predicted_relative_level_db")


def _predict_run(words):
    """Each row is a consecutive, fully projected slot. Other modes keep their time positions."""
    positions = np.flatnonzero(words[:, 0] >= 0xfc)
    if not len(positions):
        return positions, np.empty(0)
    values = np.empty((len(positions), 2))
    for i, pos in enumerate(positions):
        bounds = tcx_envelope_fields(words[pos], DIRECT_COLUMNS)
        low, high = bounds["gain_index_low"], bounds["gain_index_high"]
        values[i] = (low + high) / 2, high - low

    # Average only TCX observations in the centered five-slot window.
    prefix = np.vstack((np.zeros(2), np.cumsum(values, axis=0)))
    first = np.searchsorted(positions, positions - 2)
    end = np.searchsorted(positions, positions + 3)
    local_means = (prefix[end] - prefix[first]) / (end - first)[:, None]
    features = np.column_stack((values, local_means))
    standardized = (features - features.mean(axis=0)) / np.maximum(features.std(axis=0), 1.)
    return positions, standardized @ COEFFICIENTS_DB


def export_tcx_music_level(projection, output):
    """Write estimates only for TCX slots inside runs carrying all 22 universal direct octets."""
    with np.load(projection, allow_pickle=False) as data:
        ticks, words, mask = (data[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    if (ticks.ndim != 1 or ticks.dtype.kind not in "iu" or words.shape != (len(ticks), 20, 33)
            or words.dtype != np.uint8 or mask.dtype != np.bool_ or mask.shape != words.shape):
        raise ValueError("invalid direct-slot projection layout")
    if np.any(ticks < 0) or np.any(ticks > 3 * 0xffffffff + 2) or np.any(ticks[1:] <= ticks[:-1]):
        raise ValueError("invalid or unordered counter/phase coordinates")
    rows, slots = np.nonzero(mask[:, :, DIRECT_COLUMNS].all(axis=2))
    coords = ticks[rows].astype(np.int64) * 20 + slots
    breaks = np.r_[0, np.flatnonzero(np.diff(coords) != 1) + 1, len(coords)]
    output_rows = []
    run_count = 0
    for first, end in zip(breaks[:-1], breaks[1:], strict=True):
        positions, levels = _predict_run(words[rows[first:end], slots[first:end]])
        if len(positions):
            run_count += 1
            for pos, level in zip(first + positions, levels, strict=True):
                output_rows.append((ticks[rows[pos]], slots[pos], coords[first], coords[end - 1], float(level)))
    if output_rows:
        with Path(output).open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(COLUMNS)
            writer.writerows(output_rows)
    return dict(model="tcx-music-relative-level-v1", complete_projection_slots=len(coords),
                runs_with_estimates=run_count, estimated_slots=len(output_rows),
                quantity="Predicted 20 ms music level in dB relative to the mean for TCX slots within the same run.",
                normalization="Each contiguous run of slots with all 22 direct octets is normalized independently. "
                              "Three public music recordings supplied the training levels.",
                coordinates="tick = 3 * counter + phase. The slot is 0..19. Run endpoints are inclusive tick * 20 + slot.",
                validation="examples/dec01/direct-acoustics/on-air-level/receiver-validation.json")
