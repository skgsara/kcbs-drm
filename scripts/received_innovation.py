"""Export directly observable 13.2 kb/s EVS algebraic innovation tracks."""
from pathlib import Path

import numpy as np

from receiver_acelp_layout import LAYOUT_VERSION, core_field_words
from evs_direct_partial_pulses import partial_fixed_codebook_pulses


def export_innovation(projection, output):
    """Save complete tracks and additional signed samples on incomplete tracks."""
    with np.load(projection, allow_pickle=False) as source:
        ticks = source["ticks"]
        words = source["direct_octets"]
        known = source["direct_octet_mask"]
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33) or known.shape != words.shape:
        raise ValueError("inconsistent direct-slot projection dimensions")
    samples, exact = partial_fixed_codebook_pulses(core_field_words(words, known), known)
    # Each of the 32 or 512 public ranks maps to a different track vector.
    # All 16 samples agree only when the complete track has been received.
    track_shape = (*words.shape[:-1], 4, 16, 4)
    tracks = exact.reshape(track_shape).all(axis=-2)
    row, slot = np.nonzero(tracks.any(axis=(-2, -1)))
    selected = tracks[row, slot]
    pulses = np.where(np.tile(selected, (1, 1, 16)), samples[row, slot], np.int8(0))

    extra = (exact.reshape(track_shape) & ~tracks[..., None, :]).reshape(exact.shape)
    extra_row, extra_slot = np.nonzero(extra.any(axis=(-2, -1)))
    extra = extra[extra_row, extra_slot]
    extra_values = samples[extra_row, extra_slot]
    nonzero = np.flatnonzero(extra & (extra_values != 0))
    with Path(output).open("xb") as stream:
        np.savez_compressed(stream, ticks=ticks[row], slots=slot.astype(np.uint8),
                            mode_octets=words[row, slot, 0], pulses=pulses, known_tracks=selected,
                            partial_ticks=ticks[extra_row], partial_slots=extra_slot.astype(np.uint8),
                            partial_mode_octets=words[extra_row, extra_slot, 0],
                            partial_known_samples_packed=np.packbits(extra, axis=-1, bitorder="big"),
                            partial_nonzero_flat_indices=nonzero.astype(np.uint64),
                            partial_nonzero_values=extra_values.ravel()[nonzero])
    return dict(format="kcbs-direct-innovation-v1", core_layout_version=LAYOUT_VERSION,
                coordinates="For row i, divmod(ticks[i], 3) gives (counter, phase). "
                            "divmod(slots[i], 4) gives (cycle, zero-based position).",
                layout="pulses[i,s,t::4] are the 16 signed, unshaped algebraic codebook samples on "
                       "track t of subframe s when known_tracks[i,s,t] is true. Other values are "
                       "zero placeholders. An omitted slot has no directly decoded tracks.",
                slots_with_observed_mode=int(known[..., 0].sum()), slots_with_tracks=len(slot),
                known_tracks=int(selected.sum()),
                fully_observed_subframes=int(selected.all(axis=-1).sum()),
                partial_samples_format="kcbs-direct-partial-innovation-v1",
                partial_samples_layout="partial_ticks and partial_slots address independent rows of extra "
                    "evidence on incomplete tracks. partial_mode_octets retains the original mode. "
                    "Unpack partial_known_samples_packed MSB first on the last axis for a (rows,4,64) "
                    "sample mask. partial_nonzero_flat_indices indexes its C-order layout and pairs "
                    "with partial_nonzero_values. Other marked samples are exact zeros.",
                slots_with_partial_samples=len(extra_slot), partial_exact_samples=int(extra.sum()),
                partial_nonzero_samples=len(nonzero))
