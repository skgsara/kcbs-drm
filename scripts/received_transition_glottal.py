"""Export directly received ACELP transition glottal prototypes at native coordinates."""
from pathlib import Path

import numpy as np

from evs_transition_glottal import transition_glottal


def export_transition_glottal(projection, output):
    """Write one row for each directly decoded transition glottal prototype."""
    with np.load(projection, allow_pickle=False) as source:
        ticks = source["ticks"]
        words = source["direct_octets"]
        mask = source["direct_octet_mask"]
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33) or mask.shape != words.shape:
        raise ValueError("expected twenty 33-octet words and matching masks per native tick")
    if (ticks.dtype.kind not in "iu" or np.any(ticks < 0) or np.any(ticks > 3 * 0xffffffff + 2)
            or np.any(ticks[1:] <= ticks[:-1])):
        raise ValueError("expected increasing native ticks in the unsigned counter and phase range")

    fields = transition_glottal(words.reshape(-1, 33), mask.reshape(-1, 33))
    row, slot = np.divmod(fields.pop("source_row"), 20)
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[row], slots=slot.astype(np.uint8),
                            mode_octets=words[row, slot, 0], **fields)
    observed = words[..., 0][mask[..., 0]]
    return dict(format="kcbs-direct-transition-glottal-v1",
                slots_with_observed_mode=int(observed.size),
                slots_with_transition_tbe_mode=int(np.count_nonzero((observed & 0xfc) == 0x60)),
                slots_with_supported_onset_mode=int(np.count_nonzero((observed & 0xfe) == 0x62)),
                slots_with_prototype=len(slot),
                prototype_samples=int(fields["prototype"].size),
                core_sample_rate_hz=12800,
                subframe=0,
                coordinates="ticks = 3*counter + phase. slots = 4*cycle + zero-based position.",
                layout="One first-subframe onset per row. shape_index and gain_index select stock "
                       "codebook entries. position is the zero-based impulse center within the "
                       "64-sample subframe. sign_bit 0 selects negative gain and 1 positive.",
                quantity="prototype contains 64 samples in stock excitation units, after prototype "
                         "placement and signed gain and before adaptive pitch prediction.")
