"""Signed stock GSC INACTIVE spectral pulses from physically carried EF0201 octets."""
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_gsc_envelope import gsc_envelope


def gsc_inactive_pulses(words, known):
    """Read both recognized layouts and mark every uncertified rank, band or pulse."""
    words, known = _observations(words, known)
    if words.ndim != 2 or known[:, 1::3].any():
        raise ValueError("expected a frame-major directly received EF0201 projection")
    pitch = words[:, 5] & 15
    eligible = (known[:, 0] & known[:, 5] & ((words[:, 0] & 252) == 0x74) &
                ((pitch == 0) | ((pitch <= 10) & ((words[:, 5] & 16) == 0))))
    row = np.flatnonzero(eligible)
    words, known, pitch = words[row], known[row], pitch[row]
    start = np.where(pitch == 0, 74, 98)
    # The first range rank has alphabet 16 and initial stock range 0xffffffff.
    # Use both bounds of the observed 32-bit forward state (zero-based, MSB first).
    positions = start[:, None] + np.arange(32)
    value = np.take_along_axis(np.unpackbits(words, axis=1), positions, axis=1)
    available = np.take_along_axis(np.repeat(known, 8, axis=1), positions, axis=1)
    place = 1 << np.arange(31, -1, -1, dtype=np.int64)
    unit = (1 << 28) - 1
    low = ((value & available) @ place) // unit
    high = np.minimum(((value | ~available) @ place) // unit, 15)
    rank = np.where(low == high, low, -1).astype(np.int8)

    _, absolute = gsc_envelope(words, known)
    # Seven already-assigned physical bands are tied at -10. The stock first-maximum
    # selection picks band zero on that tie. Its remaining candidates are 7..8 or 7..10.
    n = len(row)
    wide = (words[:, 5] >> 5) <= 1
    consider = np.arange(4) < np.where(wide, 4, 2)[:, None]
    high_bands = absolute[:, 8:12]
    mapped = (~consider | np.isfinite(high_bands)).all(axis=1)
    values = np.full((n, 5), -np.inf)
    values[:, 0] = -10
    values[:, 1:] = np.where(consider, np.trunc(high_bands * 4096 + .5), -np.inf)
    group = np.array([0, 7, 8, 9, 10], dtype=np.int8)[values.argmax(axis=1)]
    group = np.where(mapped, group, -1).astype(np.int8)
    signed = (rank >= 0) & mapped & known[:, 29]
    physical_bin = np.where(signed, group.astype(np.int16) * 16 + rank, -1).astype(np.int16)
    pulse = np.where(signed, np.where(words[:, 29] >> 7, -1, 1), 0).astype(np.int8)

    # The occupied pair bypasses noise fill. Bound the energy of the other 14 bins.
    # Use the absolute target for this physical group and round outwards.
    bounded = signed & (group >= 7)
    target = absolute[np.arange(n), group.astype(int) + 1].astype(np.float64)
    amplitude = 10 ** target[bounded]
    noise = np.where(group[bounded] == 7, .35, .35 * 1.15)
    lower = amplitude / np.sqrt(1.01 + 14 * noise**2) * (1 - 2**-15)
    upper = amplitude / np.sqrt(1.01) * (1 + 2**-15)
    bounds = np.full((n, 2), np.nan, np.float32)
    signed_limits = pulse[bounded, None] * np.column_stack((lower, upper))
    bounds[bounded] = np.sort(signed_limits, axis=1)
    # For positive pitch, mfreq_loc[pitch+3]/25 gives 47+16*pitch.
    # Its 80-bin taper ends immediately before the next zeroed coefficient.
    after_taper = physical_bin >= (127 + 16 * pitch.astype(np.int16))
    core_mask = bounded & ((pitch == 0) | after_taper)
    return dict(row=row, rank=rank, group=group, physical_bin=physical_bin, pulse=pulse,
                difference_bounds=bounds, difference_bound_mask=bounded, final_core_bound_mask=core_mask)


def export_gsc_inactive_pulses(projection, output):
    with np.load(projection, allow_pickle=False) as source:
        ticks, words, known = (source[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    if words.shape != (len(ticks), 20, 33) or known.shape != words.shape:
        raise ValueError("inconsistent direct-slot dimensions")
    fields = gsc_inactive_pulses(words.reshape(-1, 33), known.reshape(-1, 33))
    rows = fields.pop("row")
    keep = fields["pulse"] != 0
    tick_row, slots = divmod(rows[keep], 20)
    group = fields["group"][keep]
    bounds_units = "EVS floating-point core excitation DCT-IV coefficient, stock 16-bit sample scale"
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, bounds_units=bounds_units, ticks=ticks[tick_row], slots=slots.astype(np.uint8),
                            center_hz=(fields["physical_bin"][keep] + .5) * 25,
                            **{k: v[keep] for k, v in fields.items()})
    return dict(format="kcbs-direct-gsc-inactive-pulses-v1", layout_slots=len(rows), signed_pulses=int(keep.sum()),
                pulses_by_group=np.bincount(group, minlength=11).tolist(),
                slots_with_difference_bounds=int(fields["difference_bound_mask"].sum()),
                slots_with_final_core_bounds=int(fields["final_core_bound_mask"].sum()),
                bounds_units=bounds_units,
                quantity="Single signed pulse in unit GSC shape coordinates before downscaling and mixing. "
                         "Physical DCT-IV bin k is centered at (k+0.5)*25 Hz. difference_bounds encloses "
                         "the signed gain-scaled difference excitation at this bin, ordered lower then upper, where difference_bound_mask "
                         "is true. Where final_core_bound_mask is true the adaptive term is zero, making "
                         "the same interval valid for the mixed core excitation before inverse transform.")
