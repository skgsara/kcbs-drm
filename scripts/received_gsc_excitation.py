"""Export directly observed excitation fields for noisy SWB AUDIO frames."""
from pathlib import Path

import numpy as np

from evs_gsc_excitation import gsc_excitation


def export_gsc_excitation(projection, output):
    """Write sparse excitation evidence at the original receiver coordinates."""
    with np.load(projection, allow_pickle=False) as source:
        ticks = source["ticks"]
        words = source["direct_octets"]
        mask = source["direct_octet_mask"]
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33) or mask.shape != words.shape:
        raise ValueError("expected twenty 33-octet words and matching masks per native tick")
    if (ticks.dtype.kind not in "iu" or np.any(ticks < 0) or np.any(ticks > 3 * 0xffffffff + 2)
            or np.any(ticks[1:] <= ticks[:-1])):
        raise ValueError("expected increasing native ticks in the unsigned counter and phase range")

    fields = gsc_excitation(words.reshape(-1, 33), mask.reshape(-1, 33))
    row, slot = np.divmod(fields.pop("source_row"), 20)
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[row], slots=slot.astype(np.uint8),
                            mode_octets=words[row, slot, 0], **fields)
    modes = words[..., 0][mask[..., 0]]
    lag_present = np.isfinite(fields["lag_bounds"]).all(axis=-1)
    gains_present = fields["gain_indices"] >= 0
    pulses_present = fields["pulse_positions"] >= 0
    return dict(format="kcbs-direct-gsc-excitation-v1",
                slots_with_observed_mode=int(modes.size),
                slots_with_audio_tbe_mode=int(np.count_nonzero((modes & 0xfc) == 0x68)),
                slots_with_fields=len(slot),
                lag_bounds_by_subframe=lag_present.sum(axis=0).tolist(),
                joint_gains_by_subframe=gains_present.sum(axis=0).tolist(),
                pulses_by_column=pulses_present.sum(axis=0).tolist(),
                core_sample_rate_hz=12800,
                coordinates="ticks = 3*counter + phase. slots = 4*cycle + zero-based position.",
                lag_layout="lag_bounds[row,subframe] holds inclusive lower and upper lag in core "
                           "samples for subframes 0 through 3. NaN endpoints mark unavailable bounds.",
                gain_layout="gain_indices, pitch_gains and innovation_factors share columns for "
                            "subframes 0, 1 and 2. An absent joint gain has index -1 and NaN factors.",
                pulse_layout="pulse_positions and pulse_signs share columns for the subframe 2 odd "
                             "pulse and subframe 3 tracks 2 and 3. Positions are zero-based core "
                             "samples within a 64-sample subframe and signs are -1 or +1. An absent "
                             "pulse has position -1 and sign 0.")
