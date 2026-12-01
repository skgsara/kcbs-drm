"""Export directly observable 13.2 kb/s EVS algebraic innovation tracks."""
from pathlib import Path

import numpy as np

from receiver_acelp_layout import LAYOUT_VERSION, core_field_words
from evs_direct_pulses import fixed_codebook_pulses


def export_innovation(projection, output):
    """Save one row per 20 ms slot having at least one known innovation track."""
    with np.load(projection, allow_pickle=False) as source:
        ticks = source["ticks"]
        words = source["direct_octets"]
        known = source["direct_octet_mask"]
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33) or known.shape != words.shape:
        raise ValueError("inconsistent direct-slot projection dimensions")
    pulses, tracks = fixed_codebook_pulses(core_field_words(words, known), known)
    row, slot = np.nonzero(tracks.any(axis=(-2, -1)))
    selected = tracks[row, slot]
    with Path(output).open("xb") as stream:
        np.savez_compressed(stream, ticks=ticks[row], slots=slot.astype(np.uint8),
                            mode_octets=words[row, slot, 0], pulses=pulses[row, slot], known_tracks=selected)
    return dict(format="kcbs-direct-innovation-v1", core_layout_version=LAYOUT_VERSION,
                coordinates="For row i, divmod(ticks[i], 3) gives (counter, phase). "
                            "divmod(slots[i], 4) gives (cycle, zero-based position).",
                layout="pulses[i,s,t::4] are the 16 signed, unshaped algebraic codebook samples on "
                       "track t of subframe s when known_tracks[i,s,t] is true. Other values are "
                       "zero placeholders. An omitted slot has no directly decoded tracks.",
                slots_with_observed_mode=int(known[..., 0].sum()), slots_with_tracks=len(slot),
                known_tracks=int(selected.sum()),
                fully_observed_subframes=int(selected.all(axis=-1).sum()))
