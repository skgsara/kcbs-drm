"""Export stock 13.2 kbps EVS acoustic fields wholly contained in directly received octets."""
from collections import Counter
import csv
from pathlib import Path

import numpy as np

from evs_direct_gains import joint_gains
from evs_direct_subframe_pitch import subframe_pitch
from evs_hq_switch_gain import hq_switch_fields
from evs_direct_acoustics import ENERGY_DB_4BIT, scaled_innovation_energy


def gsc_parameters(word, known):
    """Interpret the stock SWB INACTIVE/BWE and noisy AUDIO/TBE branches."""
    if not (known[0] and known[5]):
        return {}
    mode, p4 = int(word[0]), int(word[5])
    if 0x74 <= mode <= 0x77:
        branch = "swb_inactive_bwe"
        band = p4 & 15
    elif 0x68 <= mode <= 0x6b and p4 & 128:
        branch = "swb_noisy_audio_tbe"
        band = (p4 >> 3) & 15
    else:
        return {}
    if band > 10:
        return {}  # gs_dec.c flags a bit error for these indices.
    fields = dict(branch=branch, pitch_band_index=band)
    if band:
        # mfreq_loc[BAND1k2 + band], before applying the transition band.
        fields["pitch_band_edge_hz"] = 1175 + 400 * band
    if known[6]:
        if branch == "swb_inactive_bwe" and band == 0:
            fields["mean_gain_index"] = int(word[6]) >> 2
        elif branch == "swb_noisy_audio_tbe" and band:
            index = ((p4 & 7) << 1) | (int(word[6]) >> 7)
            fields.update(energy_index=index, scaled_innovation_energy_db=float(ENERGY_DB_4BIT[index]))
    return fields


def export_acoustic_fields(projection, output):
    """Read an IQ-derived projection and write one row per slot with a supported acoustic field."""
    with np.load(projection, allow_pickle=False) as archive:
        ticks = archive["ticks"]
        words = archive["direct_octets"]
        known = archive["direct_octet_mask"]
    if words.shape != (len(ticks), 20, 33) or known.shape != words.shape:
        raise ValueError("inconsistent direct-slot projection dimensions")
    indices, energy = scaled_innovation_energy(words, known)
    pitch_indices, lags, frequencies = subframe_pitch(words, known)
    gain_indices, pitch_gains, innovation_factors = joint_gains(words, known)
    gain_columns = [(f"joint_gain_index_sf{s}", f"pitch_gain_sf{s}", f"innovation_factor_sf{s}")
                    for s in range(4)]
    # GENERIC subframe 2 retains its original midframe_* column names.
    # VOICED uses a relative index in that same subframe.
    pitch_columns = [("absolute_pitch_index_sf0" if s == 0 else f"relative_pitch_index_sf{s}",
                      f"pitch_lag_samples_sf{s}", f"pitch_hz_sf{s}") for s in range(4)]
    midframe_columns = ("midframe_pitch_index", "midframe_lag_samples", "midframe_pitch_hz")
    columns = ("counter", "phase", "cycle", "position", "mode_hex", "branch", "energy_index",
               "scaled_innovation_energy_db", "pitch_band_index", "pitch_band_edge_hz", "mean_gain_index",
               *midframe_columns,
               "switch_bwe_gain_index", "switch_bwe_gain", "switch_excitation_filter", "tcx_coder_type", "tcx_vad",
               "hq_class_high_bit") + tuple(name for names in gain_columns + pitch_columns for name in names)
    by_branch, by_field = Counter(), Counter()
    with Path(output).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        for row, tick in enumerate(ticks):
            counter, phase = divmod(int(tick), 3)
            for slot, (word, mask) in enumerate(zip(words[row], known[row], strict=True)):
                if not mask[0]:
                    continue
                mode = int(word[0])
                index = int(indices[row, slot])
                if index >= 0:
                    fields = dict(branch="swb_generic_tbe" if mode >> 3 == 10 else "swb_voiced_tbe",
                                  energy_index=index, scaled_innovation_energy_db=float(energy[row, slot]))
                elif 0xfc <= mode <= 0xff:
                    # For a MODE1-to-TCX switch, dec_prm.c reads the two coder-type
                    # bits at [6,8) and derives its VAD flag from this same field.
                    coder_type = mode & 3
                    fields = dict(branch="swb_tcx20",
                                  tcx_coder_type=("inactive", "unvoiced", "voiced", "generic")[coder_type],
                                  tcx_vad=int(coder_type != 0))
                elif mode == 0xf8:
                    # The HQ class starts at bit 7. Its low bit is in the next octet.
                    fields = dict(branch="swb_hq", hq_class_high_bit=mode & 1)
                elif mode == 0xfa:
                    fields = hq_switch_fields(word, mask)
                    if fields:
                        fields["branch"] = "swb_hq_switch"
                else:
                    fields = gsc_parameters(word, mask)
                for subframe, names in enumerate(pitch_columns):
                    pitch_index = int(pitch_indices[row, slot, subframe])
                    if pitch_index < 0:
                        continue
                    generic = mode >> 3 == 10
                    fields["branch"] = "swb_generic_tbe" if generic else "swb_voiced_tbe"
                    index_name, lag_name, hz_name = midframe_columns if generic and subframe == 2 else names
                    fields[index_name] = pitch_index
                    if np.isfinite(lags[row, slot, subframe]):
                        fields[lag_name] = float(lags[row, slot, subframe])
                        fields[hz_name] = float(frequencies[row, slot, subframe])
                for subframe, names in enumerate(gain_columns):
                    gain_index = int(gain_indices[row, slot, subframe])
                    if gain_index >= 0:
                        fields["branch"] = "swb_generic_tbe" if mode >> 3 == 10 else "swb_voiced_tbe"
                        index_name, pitch_name, factor_name = names
                        fields[index_name] = gain_index
                        fields[pitch_name] = float(pitch_gains[row, slot, subframe])
                        fields[factor_name] = float(innovation_factors[row, slot, subframe])
                if not fields:
                    continue
                by_branch[fields["branch"]] += 1
                by_field.update(k for k in fields if k != "branch")
                cycle, role = divmod(slot, 4)
                writer.writerow(dict(counter=counter, phase=phase, cycle=cycle, position=role + 1,
                                     mode_hex=f"{mode:02X}", **fields))
    return dict(slots_with_observed_mode=int(known[:, :, 0].sum()), slots_with_fields=sum(by_branch.values()),
                by_branch=dict(sorted(by_branch.items())), by_field=dict(sorted(by_field.items())))
