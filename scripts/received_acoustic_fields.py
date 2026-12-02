"""Export stock 13.2 kbps EVS acoustic fields wholly contained in directly received octets."""
from collections import Counter
import csv
from pathlib import Path

import numpy as np

from evs_direct_adaptive_filter import adaptive_excitation_filter
from evs_direct_fd_bwe import BWE_CLASS, fd_bwe_fields
from evs_direct_hq_harmonic import hq_harmonic_suffix
from evs_direct_fec import FEC_CLASS_OPTIONS, generic_fec_class, generic_fec_history
from evs_direct_gains import joint_gains
from evs_direct_lsf import midpoint_lsf_weights
from evs_direct_subframe_pitch import subframe_pitch
from receiver_acelp_layout import LAYOUT_VERSION, core_field_words
from evs_direct_tbe import (superhighband_first_lsf, superhighband_gains, superhighband_spectral_tail,
                            superhighband_tenth_lsf)
from evs_direct_tcx import tcx_envelope_fields
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields
from evs_hq_switch_gain import hq_switch_fields
from evs_direct_acoustics import ENERGY_DB_4BIT, scaled_innovation_energy


_TBE_BRANCHES = {
    0x50: "swb_generic_tbe",
    0x58: "swb_voiced_tbe",
    0x98: "swb_generic_tbe_unsharpened",
}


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
    core_words = core_field_words(words, known)
    indices, energy = scaled_innovation_energy(core_words, known)
    fd_bwe = fd_bwe_fields(words, known)
    fd_bands = ("fd_bwe_level_6150_6550_hz", "fd_bwe_level_7150_7550_hz", "fd_bwe_level_8150_8550_hz")
    fd_time = tuple(f"fd_bwe_transient_gain_sf{s}" for s in range(3))
    fec_classes = generic_fec_class(words, known)
    fec_history = generic_fec_history(ticks, words, known, fec_classes)
    pitch_indices, lags, frequencies = subframe_pitch(core_words, known)
    gain_indices, pitch_gains, innovation_factors = joint_gains(core_words, known)
    excitation_filters = adaptive_excitation_filter(words, known)
    midpoint_indices, midpoint_weights = midpoint_lsf_weights(words, known)
    shape_idx, frame_idx, subgains, frame_gain = superhighband_gains(words, known)
    lsf_idx, first_lsf = superhighband_first_lsf(words, known)
    tail = superhighband_spectral_tail(words, known)
    tenth_lsf = superhighband_tenth_lsf(words, known)
    tail_columns = ("shb_fourth_spacing_index_low_bit", "shb_fifth_spacing_index",
                    "shb_fifth_spacing_cycles_per_sample", "shb_mirror_offset_index",
                    "shb_mirror_offset_cycles_per_sample", "shb_grid_index")
    tbe_slots = (shape_idx >= 0) | (lsf_idx >= 0) | (tail[0] >= 0)
    subgain_columns = tuple(f"shb_subgain_sf{s}" for s in range(4))
    gain_columns = [(f"joint_gain_index_sf{s}", f"pitch_gain_sf{s}", f"innovation_factor_sf{s}")
                    for s in range(4)]
    # GENERIC subframe 2 retains its original midframe_* column names.
    # VOICED uses a relative index in that same subframe.
    pitch_columns = [("absolute_pitch_index_sf0" if s == 0 else f"relative_pitch_index_sf{s}",
                      f"pitch_lag_samples_sf{s}", f"pitch_hz_sf{s}") for s in range(4)]
    midframe_columns = ("midframe_pitch_index", "midframe_lag_samples", "midframe_pitch_hz")
    filter_columns = tuple(f"adaptive_excitation_full_band_sf{s}" for s in range(4))
    weight_columns = tuple(f"midpoint_lsf_weight_{i}" for i in range(16))
    tcx_columns = ("gain_index_low", "gain_index_high", "gain_index_known_mask", "gain_index_known_value",
                   "gain_index", "noise_index_low", "noise_index_high", "noise_index_known_mask",
                   "noise_index_known_value", "noise_index", "noise_filling_factor", "ltp_enabled")
    tcx_pitch_ranges = tuple(f"{layout}_{quantity}" for layout in ("short", "long")
                             for quantity in ("index", "lag_samples", "hz"))
    tcx_pitch_columns = tuple(f"tcx_ltp_pitch_{name}_{edge}" for name in tcx_pitch_ranges
                              for edge in ("low", "high"))
    columns = ("counter", "phase", "cycle", "position", "mode_hex", "branch", "energy_index",
               "scaled_innovation_energy_db", "pitch_band_index", "pitch_band_edge_hz", "mean_gain_index",
               *midframe_columns,
               "switch_bwe_gain_index", "switch_bwe_gain", "switch_excitation_filter", "tcx_coder_type", "tcx_vad",
               "hq_class_high_bit") + tuple(name for names in gain_columns + pitch_columns for name in names) + (
               "shb_shape_index", *subgain_columns, "shb_frame_gain_index", "shb_frame_gain",
               "shb_first_prototype_lsf_index", "shb_first_prototype_lsf_cycles_per_sample",
               *filter_columns, "midpoint_lsf_weight_index", *weight_columns, *("tcx_" + k for k in tcx_columns),
               "fec_class_index", "fec_class", "fec_class_from_history", *tcx_pitch_columns,
               "tcx_ltp_pitch_span_semitones", "tcx_ltp_scientific_pitch_octave", *tail_columns,
               "shb_tenth_quantized_lsf_cycles_per_sample", "fd_bwe_class", *fd_bands, *fd_time,
               "hq_harmonic_lag_0", "hq_harmonic_lag_1", "hq_harmonic_gain_index", "hq_harmonic_noise_amplitude_gain")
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
                    fields = dict(branch=_TBE_BRANCHES[mode & 0xfc],
                                  energy_index=index, scaled_innovation_energy_db=float(energy[row, slot]))
                elif 0xfc <= mode <= 0xff:
                    # For a MODE1-to-TCX switch, dec_prm.c reads the two coder-type
                    # bits at [6,8) and derives its VAD flag from this same field.
                    coder_type = mode & 3
                    fields = dict(branch="swb_tcx20",
                                  tcx_coder_type=("inactive", "unvoiced", "voiced", "generic")[coder_type],
                                  tcx_vad=int(coder_type != 0))
                    fields.update(("tcx_" + key, value) for key, value in tcx_envelope_fields(word, mask).items())
                    pitch = tcx_ltp_pitch_fields(word, mask)
                    if pitch:
                        for name in tcx_pitch_ranges:
                            low, high = pitch[name]
                            fields[f"tcx_ltp_pitch_{name}_low"] = low
                            fields[f"tcx_ltp_pitch_{name}_high"] = high
                        fields["tcx_ltp_pitch_span_semitones"] = pitch["span_semitones"]
                        if "scientific_pitch_octave" in pitch:
                            fields["tcx_ltp_scientific_pitch_octave"] = pitch["scientific_pitch_octave"]
                elif mode in (0xf8, 0xf9):
                    # The HQ class starts at bit 7. Its low bit is in the next octet.
                    fields = dict(branch="swb_hq", hq_class_high_bit=mode & 1)
                    if mode == 0xf9:
                        suffix = hq_harmonic_suffix(word, mask)
                        if suffix:
                            fields.update(("hq_harmonic_" + key, value) for key, value in suffix.items())
                elif mode == 0xfa:
                    fields = hq_switch_fields(word, mask)
                    if fields:
                        fields["branch"] = "swb_hq_switch"
                else:
                    fields = gsc_parameters(word, mask)
                fd_class = int(fd_bwe["bwe_class"][row, slot])
                if fd_class >= 0:
                    fields["branch"] = "swb_inactive_bwe" if mode >> 3 == 14 else "swb_audio_bwe"
                    fields["fd_bwe_class"] = BWE_CLASS[fd_class]
                    for label, level in zip(fd_bands, fd_bwe["spectral_levels_q1"][row, slot], strict=True):
                        if level >= 0:
                            fields[label] = int(level) * 0.5
                    for label, gain_index in zip(fd_time, fd_bwe["time_indices"][row, slot], strict=True):
                        if gain_index >= 0:
                            fields[label] = 1 << int(gain_index)
                fec = int(fec_classes[row, slot])
                if fec >= 0:
                    fields["fec_class_index"] = fec
                    options = FEC_CLASS_OPTIONS[fec]
                    if len(options) == 1:
                        fields["fec_class"] = options[0]
                    elif fec_history[row, slot]:
                        fields["fec_class_from_history"] = fec_history[row, slot]
                for subframe, names in enumerate(pitch_columns):
                    pitch_index = int(pitch_indices[row, slot, subframe])
                    if pitch_index < 0:
                        continue
                    generic = (mode & 0xfc) in (0x50, 0x98)
                    fields["branch"] = _TBE_BRANCHES[mode & 0xfc]
                    index_name, lag_name, hz_name = midframe_columns if generic and subframe == 2 else names
                    fields[index_name] = pitch_index
                    if np.isfinite(lags[row, slot, subframe]):
                        fields[lag_name] = float(lags[row, slot, subframe])
                        fields[hz_name] = float(frequencies[row, slot, subframe])
                for subframe, names in enumerate(gain_columns):
                    gain_index = int(gain_indices[row, slot, subframe])
                    if gain_index >= 0:
                        fields["branch"] = _TBE_BRANCHES[mode & 0xfc]
                        index_name, pitch_name, factor_name = names
                        fields[index_name] = gain_index
                        fields[pitch_name] = float(pitch_gains[row, slot, subframe])
                        fields[factor_name] = float(innovation_factors[row, slot, subframe])
                if tbe_slots[row, slot]:
                    fields["branch"] = _TBE_BRANCHES[mode & 0xfc]
                    if np.isfinite(tenth_lsf[row, slot]):
                        fields["shb_tenth_quantized_lsf_cycles_per_sample"] = float(tenth_lsf[row, slot])
                    if tail[0][row, slot] >= 0:
                        fields.update((name, values[row, slot].item())
                                      for name, values in zip(tail_columns, tail, strict=True))
                    if shape_idx[row, slot] >= 0:
                        fields["shb_shape_index"] = int(shape_idx[row, slot])
                        fields.update(zip(subgain_columns, map(float, subgains[row, slot]), strict=True))
                    if frame_idx[row, slot] >= 0:
                        fields["shb_frame_gain_index"] = int(frame_idx[row, slot])
                        fields["shb_frame_gain"] = float(frame_gain[row, slot])
                    if lsf_idx[row, slot] >= 0:
                        fields["shb_first_prototype_lsf_index"] = int(lsf_idx[row, slot])
                        fields["shb_first_prototype_lsf_cycles_per_sample"] = float(first_lsf[row, slot])
                if (mode & 0xfc) in _TBE_BRANCHES:
                    for column, selector in zip(filter_columns, excitation_filters[row, slot], strict=True):
                        if selector >= 0:
                            fields["branch"] = _TBE_BRANCHES[mode & 0xfc]
                            fields[column] = int(selector)
                    if midpoint_indices[row, slot] >= 0:
                        fields["branch"] = _TBE_BRANCHES[mode & 0xfc]
                        fields["midpoint_lsf_weight_index"] = int(midpoint_indices[row, slot])
                        # The stock tables specify four decimal places for every weight.
                        weights = (f"{value:.4f}" for value in midpoint_weights[row, slot])
                        fields.update(zip(weight_columns, weights, strict=True))
                if not fields:
                    continue
                by_branch[fields["branch"]] += 1
                by_field.update(k for k in fields if k != "branch")
                cycle, role = divmod(slot, 4)
                writer.writerow(dict(counter=counter, phase=phase, cycle=cycle, position=role + 1,
                                     mode_hex=f"{mode:02X}", **fields))
    return dict(core_layout_version=LAYOUT_VERSION, slots_with_observed_mode=int(known[:, :, 0].sum()), slots_with_fields=sum(by_branch.values()),
                slots_with_direct_shb_parameters=int(tbe_slots.sum()),
                subframes_with_direct_adaptive_excitation_filter=int((excitation_filters >= 0).sum()),
                slots_with_direct_midpoint_lsf=int((midpoint_indices >= 0).sum()),
                fec_class_options_by_index={str(i): list(names) for i, names in enumerate(FEC_CLASS_OPTIONS)},
                field_definitions={
                    "fd_bwe_class": "Frequency-domain SWB extension class in 13.2 kb/s GSC AUDIO or INACTIVE.",
                    "fd_bwe_level_*_hz": (
                        "Linear frequency-envelope amplitude on the 12.8 kHz core's extension, after native Q1 "
                        "dequantization and before synthesis or history-dependent modification. Band edges are Hz."
                    ),
                    "fd_bwe_transient_gain_sf0..2": (
                        "Linear time-envelope gain for successive 5 ms intervals before bandwidth-switch attenuation."
                    ),
                    "hq_harmonic_lag_0, hq_harmonic_lag_1": (
                        "Binary low-band search selectors in SWB HQ harmonic bandwidth extension."
                    ),
                    "hq_harmonic_gain_index, hq_harmonic_noise_amplitude_gain": (
                        "Two-bit index and its linear gain on the provisional nontonal high-band spectrum."
                    ),
                    "fec_class_from_history": (
                        "Additional GENERIC class determined by all possible previous classes on a continuous "
                        "run of received GENERIC and VOICED fields, assuming successfully parsed EVS frames."
                    ),
                    "fec_class": (
                        "EVS frame-erasure concealment class for a successfully parsed GENERIC word. "
                        "The final class is blank where the transmitted index also depends on decoder history."
                    ),
                    "tcx_gain_index, tcx_noise_index": (
                        "The low and high columns give the two possible values read at the EVS overlap-dependent "
                        "offsets. The unqualified index is present only when the two readings agree. A known_mask "
                        "selects invariant index bits in known_value. The initial gain multiplier is 10^(index/28) "
                        "before normalization and refinement. The noise filling factor is 0.75*index/8."
                    ),
                    "tcx_ltp_enabled": "Long-term predictor enable bit, when both layouts agree.",
                    "tcx_ltp_pitch_short_*, tcx_ltp_pitch_long_*": (
                        "Inclusive bounds on the nine-bit LTP pitch index, 12.8 kHz core lag in samples, "
                        "and frequency in Hz for the short and long overlap layouts. Either layout can "
                        "apply. Both observed enable bits must be on."
                    ),
                    "tcx_ltp_pitch_span_semitones, tcx_ltp_scientific_pitch_octave": (
                        "Overall width in semitones across both frequency ranges. The octave is reported "
                        "only when both ranges fit wholly in one scientific pitch octave (C4 = middle C)."
                    ),
                    "adaptive_excitation_full_band_sf0..3": (
                        "5 ms subframe selector. 0 applies centered [0.18, 0.64, 0.18] to the "
                        "adaptive excitation at 12.8 kHz. 1 passes the excitation through unchanged."
                    ),
                    "shb_fourth_spacing_index_low_bit": "Low bit of the fourth three-bit SHB spacing index.",
                    "shb_fifth_spacing_cycles_per_sample": "Nominal fifth lower LSF increment before reordering.",
                    "shb_mirror_offset_cycles_per_sample": "Additive offset from fifth lower LSF to mirror point.",
                    "shb_tenth_quantized_lsf_cycles_per_sample": (
                        "Highest quantized SHB line spectral frequency after the stock spacing adjustment. "
                        "Normalized to the internal 16 kHz synthesis rate."
                    ),
                    "shb_grid_index": "Index of the five-point upper SHB smoothing grid in TS 26.443.",
                    "midpoint_lsf_weight_index": (
                        "Index in the GENERIC 5-bit or VOICED 4-bit stock midpoint LSF table, by branch."
                    ),
                    "midpoint_lsf_weight_0..15": (
                        "Dimensionless nominal weights in core LSF order. Each weights the current "
                        "endpoint, with 1 minus that weight on the previous endpoint. Loss handling "
                        "can override this interpolation."
                    ),
                },
                by_branch=dict(sorted(by_branch.items())), by_field=dict(sorted(by_field.items())))
