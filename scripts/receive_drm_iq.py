"""Receive a complete stereo IQ container or raw interleaved CS8/CF32 recording."""
import argparse
from contextlib import redirect_stdout
import json
from math import isfinite
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import soundfile as sf

from build_evs_gcc_independent import linux
from clear_service_audio import decode_clear_service, fixture_service
from direct_kcbs_text import kcbs_identity, scan_assembled_text, scan_direct_text
from drm_row_alignment import ROW_BYTES, read_msc, valid_packets
from estimated_voiced_pitch import export_estimated_voiced_pitch
from evs_direct_gain_bounds import export_gain_bounds
from evs_direct_gsc_envelope import export_gsc_envelope
from evs_direct_gsc_inactive import export_gsc_inactive_pulses
from evs_direct_gsc_inactive_band6 import export_gsc_inactive_band6
from evs_gsc_spectral_innovation import export_gsc_spectral_innovation
from evs_direct_hq_switch import export_hq_switch_tracks
from evs_direct_lsf_residual import export_lsf_residual
from evs_lsf_endpoint_bounds import export_endpoint_bounds
from evs_voiced_pitch_bounds import export_voiced_pitch
from evs_generic_pitch import export_generic_pitch
from extract_iq_channel import cf32_frames, extract
from inspect_drm_signalling import inspect_file
from project_evs_group import save_packet_projection
from received_acoustic_fields import export_acoustic_fields
from received_gsc_excitation import export_gsc_excitation
from received_hq_ranked_gains import export_hq_ranked_gains
from received_innovation import export_innovation
from received_transition_glottal import export_transition_glottal
from received_transition_innovation import export_transition_innovation
from received_transition_tbe import export_transition_tbe
from render_continuous import MODE_POSITIONS
from resample_iq import convert_cs8, cs8_frames
from salvage_msc_packets import salvage
from tcx_music_level import export_tcx_music_level

ROOT = Path(__file__).resolve().parents[1]
_DREAM_MARKERS = (b"KCBS_SIGNALLING_BITS", b"KCBS_DUMP_MSC", b"Reached end of input in offline mode.")


def offline_dream(requested):
    """Select a local build that supports complete, finite IQ replay."""
    if requested is not None:
        candidates = [Path(requested).resolve(strict=True)]
    else:
        candidates = [ROOT / path for path in ("build/dream-src/dream", "work/dream-build/dream",
                                               "work/dream-clear-control/dream")]
    for candidate in candidates:
        if candidate.is_file():
            binary = candidate.read_bytes()
            if all(marker in binary for marker in _DREAM_MARKERS):
                return candidate
    raise ValueError("build Dream with build/build.sh for finite IQ input, signalling and MSC output")


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def native_pass(iq, out, dream, profile, iterations, *, window_start=None):
    """Start a fresh receiver and verify the consumed extent on the input sample clock."""
    rf = out / "rf"
    trace = rf / "signalling.bits"
    env = dict(os.environ, KCBS_DREAM=str(dream), KCBS_SIGNALLING_BITS=linux(trace))
    info = sf.info(iq)
    start = 0 if window_start is None else round(window_start * info.samplerate)
    count = info.frames if window_start is None else min(64 * info.samplerate, info.frames - start)
    extent = ["--whole-file"] if window_start is None else ["--start", str(window_start), "--seconds", "64"]
    with (out / "demod.log").open("wb") as log:
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/demod_iq_window.py"),
                        str(iq), str(rf), *extent, "--mlc-iterations", str(iterations),
                        "--reception-profile", profile], env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    manifest = json.loads((rf / "manifest.json").read_bytes())
    frames_48k = (count * 48000 + info.samplerate - 1) // info.samplerate
    if (manifest["returncode"] != 0 or manifest["sample_count"] != count
            or manifest["source_frames"] != info.frames or manifest["dream_input_frames_48k"] != frames_48k
            or manifest["start_sample"] != start
            or b"Reached end of input in offline mode." not in (rf / "dream.log").read_bytes()):
        raise ValueError(f"{profile} receiver did not confirm a complete, single pass")
    signals = inspect_file(trace) if trace.exists() else None
    if signals is not None:
        save(out / "signalling.json", signals)
    msc = rf / "msc.bin"
    rows = read_msc(msc) if msc.exists() else []
    counts = dict(services=signals["fac_services"] if signals else [],
                  service_labels=[e["label"] for e in
                                  (signals["sdc_entities"] if signals else []) if "label" in e],
                  native_rows=len(rows), rows_728_bytes=sum(len(r) == ROW_BYTES for r in rows),
                  crc_valid_packets=sum(len(valid_packets(r)) for r in rows))
    return signals, counts


def assemble(dumps, out):
    if not dumps:
        return dict(crc_valid_assigned_units=0, unique_complete_counters=0)
    with (out / "transport.log").open("w") as log, redirect_stdout(log):
        salvage(dumps, out / "transport", transport_only=True, save_packets=True)
    transport = json.loads((out / "transport/report.json").read_bytes())
    return dict(crc_valid_assigned_units=transport["crc_good_data_units"],
                unique_complete_counters=transport["salvaged_complete_groups"])


def broadcast_coverage(transport):
    """A00002 transport-only output, counted once per accepted counter and phase."""
    units = transport["crc_valid_assigned_units"]
    groups = transport["unique_complete_counters"]
    slots_per_unit = len(MODE_POSITIONS)
    other_units = units - 3 * groups
    return dict(
        denominator="All slots in unique CRC-valid data units assigned to a counter and phase. "
                    "Each unit contains 20 slots. Gaps in IQ time and missing phases are excluded.",
        complete_group_slots=3 * groups * slots_per_unit,
        other_accepted_units=other_units,
        other_accepted_unit_slots=other_units * slots_per_unit,
        accepted_transport_slots=units * slots_per_unit,
        supplied_audio_words=0,
        unresolved_audio_slots=units * slots_per_unit,
    )


def add_broadcast_outputs(report, out, transport_dir, services_by_dump):
    report["coverage"] = broadcast_coverage(report)
    snapshot = transport_dir / "packets.npz"
    if snapshot.exists():
        text_path = transport_dir / "assembled-text.json"
        literal = scan_assembled_text(transport_dir, services_by_dump)
        save(text_path, literal)
        report["assembled_text"] = dict(file=str(text_path.relative_to(out)), records=len(literal["records"]),
                                        blocks_checked=literal["blocks_checked"])
        projection = transport_dir / "direct-slots.npz"
        summary = save_packet_projection(snapshot, projection)
        report["direct_slots"] = dict(file=str(projection.relative_to(out)), **summary)
        acoustic_path = transport_dir / "acoustic-fields.csv"
        fields = export_acoustic_fields(projection, acoustic_path)
        report["direct_acoustics"] = dict(file=str(acoustic_path.relative_to(out)), **fields)
        level_path = transport_dir / "estimated-tcx-music-level.csv"
        level = export_tcx_music_level(projection, level_path)
        if level["estimated_slots"]:
            level["file"] = str(level_path.relative_to(out))
        report["estimated_tcx_music_level"] = level
        residual_path = transport_dir / "direct-lsf-residual.npz"
        residual = export_lsf_residual(projection, residual_path)
        report["direct_lsf_residual"] = dict(file=str(residual_path.relative_to(out)), **residual)
        endpoint_path = transport_dir / "direct-lsf-endpoint-bounds.npz"
        endpoint = export_endpoint_bounds(projection, endpoint_path)
        report["direct_lsf_endpoint_bounds"] = dict(file=str(endpoint_path.relative_to(out)), **endpoint)
        pitch_path = transport_dir / "voiced-pitch-bounds.npz"
        pitch = export_voiced_pitch(projection, pitch_path)
        report["direct_voiced_pitch"] = dict(file=str(pitch_path.relative_to(out)), **pitch)
        generic_path = transport_dir / "generic-pitch-pairs.npz"
        generic = export_generic_pitch(projection, generic_path)
        report["direct_generic_pitch"] = dict(file=str(generic_path.relative_to(out)), **generic)
        estimate_path = transport_dir / "estimated-voiced-pitch.npz"
        estimate = export_estimated_voiced_pitch(pitch_path, estimate_path)
        report["estimated_voiced_pitch"] = dict(file=str(estimate_path.relative_to(out)), **estimate)
        envelope_path = transport_dir / "direct-gsc-envelope.npz"
        envelope = export_gsc_envelope(projection, envelope_path)
        report["direct_gsc_envelope"] = dict(file=str(envelope_path.relative_to(out)), **envelope)
        inactive_path = transport_dir / "direct-gsc-inactive-pulses.npz"
        inactive = export_gsc_inactive_pulses(projection, inactive_path)
        report["direct_gsc_inactive_pulses"] = dict(file=str(inactive_path.relative_to(out)), **inactive)
        band6_path = transport_dir / "direct-gsc-inactive-band6.npz"
        band6 = export_gsc_inactive_band6(projection, band6_path)
        report["direct_gsc_inactive_band6"] = dict(file=str(band6_path.relative_to(out)), **band6)
        spectral_path = transport_dir / "direct-gsc-spectral-innovation.npz"
        spectral = export_gsc_spectral_innovation(projection, spectral_path)
        report["direct_gsc_spectral_innovation"] = dict(file=str(spectral_path.relative_to(out)), **spectral)
        excitation_path = transport_dir / "direct-gsc-excitation.npz"
        excitation = export_gsc_excitation(projection, excitation_path)
        report["direct_gsc_excitation"] = dict(file=str(excitation_path.relative_to(out)), **excitation)
        innovation_path = transport_dir / "direct-innovation.npz"
        innovation = export_innovation(projection, innovation_path)
        report["direct_innovation"] = dict(file=str(innovation_path.relative_to(out)), **innovation)
        glottal_path = transport_dir / "direct-transition-glottal.npz"
        glottal = export_transition_glottal(projection, glottal_path)
        report["direct_transition_glottal"] = dict(file=str(glottal_path.relative_to(out)), **glottal)
        transition_path = transport_dir / "direct-transition-innovation.npz"
        transition = export_transition_innovation(projection, transition_path)
        report["direct_transition_innovation"] = dict(file=str(transition_path.relative_to(out)), **transition)
        tbe_path = transport_dir / "direct-transition-tbe.npz"
        tbe = export_transition_tbe(projection, tbe_path)
        report["direct_transition_tbe"] = dict(file=str(tbe_path.relative_to(out)), **tbe)
        gain_bounds_path = transport_dir / "direct-gain-bounds.npz"
        gain_bounds = export_gain_bounds(projection, gain_bounds_path)
        report["direct_gain_bounds"] = dict(file=str(gain_bounds_path.relative_to(out)), **gain_bounds)
        switch_path = transport_dir / "direct-hq-switch.npz"
        switch = export_hq_switch_tracks(projection, switch_path)
        report["direct_hq_switch"] = dict(file=str(switch_path.relative_to(out)), **switch)
        hq_gain_path = transport_dir / "direct-hq-ranked-gains.npz"
        hq_gains = export_hq_ranked_gains(projection, hq_gain_path)
        report["direct_hq_ranked_gains"] = dict(file=str(hq_gain_path.relative_to(out)), **hq_gains)


def acquisition_windows(frames, rate):
    """Start 64 s windows with 8 s overlap, plus verified short-recording offsets."""
    if frames > 64 * rate:
        start = 0
        while True:
            yield start
            if (start + 64) * rate >= frames:
                break
            start += 56
    if 20 * rate <= frames <= 72 * rate:
        for start in (1.25, 3.5, 6, 18, 30, 42, 54):
            if round(start * rate) + 12 * rate <= frames:
                yield start


def reacquire_windows(iq, out, dream, frames, rate):
    windows = []
    for profile, iterations in (("wiener", 1), ("linear-time", 2)):
        for start in acquisition_windows(frames, rate):
            seconds, point, fraction = str(start).partition(".")
            dest = out / "diversity" / f"window-{profile}-{seconds.zfill(6)}{point}{fraction}"
            dest.mkdir()
            _, counts = native_pass(iq, dest, dream, profile, iterations, window_start=start)
            first_sample = round(start * rate)
            windows.append(dict(profile=profile, mlc_iterations=iterations, directory=str(dest.relative_to(out)),
                                source_sample_range=[first_sample, min(first_sample + 64 * rate, frames)],
                                identity_accepted=kcbs_identity(counts["services"]), **counts))
    return windows


def corrected_passes(iq, out, dream, prefix):
    """Only accept rows from independently identified KCBS data services."""
    reports, dumps = [], {}
    for profile, iterations in (("wiener", 1), ("linear-time", 2)):
        dest = out / "diversity" / (prefix + profile)
        dest.mkdir()
        _, counts = native_pass(iq, dest, dream, profile, iterations)
        accepted = kcbs_identity(counts["services"])
        reports.append(dict(profile=profile, mlc_iterations=iterations, identity_accepted=accepted,
                            directory=str(dest.relative_to(out)), **counts))
        if accepted and counts["native_rows"]:
            dumps[dest / "rf/msc.bin"] = counts["services"]
    return reports, dumps


def fade_passes(iq, out, dream, *, recover_narrow_lines=False):
    """Demodulate pilot-centered IQ, optionally testing separately qualified narrow lines."""
    from hashlib import file_digest
    from track_drm_pilots import pilot_offsets, derotate

    offset_hz, tracking = pilot_offsets(iq)
    report = dict(status="insufficient_pilots", tracking=tracking, passes=[])
    if recover_narrow_lines:
        narrow = dict(status="insufficient_pilots", passes=[])
        report["narrow_lines"] = narrow
    if offset_hz is None:
        return report, {}
    with TemporaryDirectory(dir=out) as scratch:
        corrected = Path(scratch) / "pilot-centered.wav"
        report["subtracted_carrier_offset_hz"] = offset_hz
        report["clipped_components"] = derotate(iq, corrected, offset_hz)
        with corrected.open("rb") as stream:
            report["centered_iq_sha256"] = file_digest(stream, "sha256").hexdigest()
        report["passes"], additional = corrected_passes(corrected, out, dream, "fade-")
        report["status"] = "qualified_passes" if additional else "no_matching_msc"
        if recover_narrow_lines and tracking["sample_rate"] < 9000:
            narrow.update(status="insufficient_channel_bandwidth", windows=0, lines=[])
        elif recover_narrow_lines:
            from drm_narrow_lines import survey, subtract
            narrow.update(survey(corrected, Path(scratch)), status="no_qualifying_lines")
            if narrow["lines"]:
                filtered = Path(scratch) / "line-filtered.wav"
                narrow.update(subtract(corrected, filtered, narrow["lines"]))
                narrow["passes"], accepted = corrected_passes(filtered, out, dream, "line-")
                narrow["status"] = "qualified_passes" if accepted else "no_matching_msc"
                additional.update(accepted)
    return report, additional


def assemble_fade_union(directory, baseline, additional, recovery):
    """Keep the nominal transport if additional observations contradict any accepted unit."""
    if additional:
        combined = {**baseline, **additional}
        with TemporaryDirectory(dir=directory) as scratch:
            stage = Path(scratch)
            receipt = assemble(list(combined), stage)
            check = json.loads((stage / "transport/report.json").read_bytes())
            if not check["conflicting_data_units"] and not check["reassembly_crc_failures"]:
                (stage / "transport").rename(directory / "transport")
                (stage / "transport.log").rename(directory / "transport.log")
                recovery["status"] = "combined"
                return receipt, combined
            recovery.update(status="quarantined", conflicting_data_units=check["conflicting_data_units"],
                            reassembly_crc_failures=check["reassembly_crc_failures"])
    return assemble(list(baseline), directory), baseline


def assemble_clock_union(directory, stage, receipt, dumps, clock_dumps, clock):
    """Admit native clock profiles one at a time without losing previous signed evidence."""
    from drm_sample_clock import transport_retained

    current = stage
    accepted = 0
    for arm in clock["arms"]:
        included = 0
        for entry in arm["passes"]:
            wire = directory.parent / entry["directory"] / "rf/msc.bin"
            if wire not in clock_dumps:
                entry["transport_status"] = "no_matching_msc"
                continue
            attempt = stage / Path(entry["directory"]).name
            attempt.mkdir()
            proposed = {**dumps, wire: clock_dumps[wire]}
            counts = assemble(list(proposed), attempt)
            new = json.loads((attempt / "transport/report.json").read_bytes())
            previous = current / "transport"
            old = json.loads((previous / "report.json").read_bytes()) if previous.is_dir() else {}
            prior_conflicts = {tuple(v) for v in old.get("conflicting_data_units", [])}
            conflicts = [v for v in new["conflicting_data_units"] if tuple(v) not in prior_conflicts]
            if (conflicts or new["reassembly_crc_failures"] > old.get("reassembly_crc_failures", 0)
                    or (previous.is_dir() and not transport_retained(previous, attempt / "transport"))):
                entry["transport_status"] = "quarantined"
                entry["new_conflicting_data_units"] = conflicts
                continue
            entry["transport_status"] = "combined"
            current, receipt, dumps = attempt, counts, proposed
            included += 1
        if arm["status"] == "eligible":
            arm["status"] = "combined" if included else "quarantined"
        accepted += included
    clock["status"] = "combined" if accepted else "quarantined"
    (current / "transport").rename(directory / "transport")
    (current / "transport.log").rename(directory / "transport.log")
    return receipt, dumps


def combine_profiles(iq, out, dream, primary, initial_stat, additional_profiles=(), reacquire_extent=None,
                     recover_fades=False, recover_narrow_lines=False, recover_sample_clock=False, clock_survey_input=None):
    result = dict(status="skipped", passes=[])
    if not kcbs_identity(primary["services"]):
        result["reason"] = "primary pass lacks an unambiguous A00002 data service"
        return result
    directory = out / "diversity"
    directory.mkdir()
    passes = [dict(profile="wiener", mlc_iterations=1, directory=".", **primary)]
    for profile in ("linear-time", "linear-time-modmetric", *additional_profiles):
        dest = directory / profile
        dest.mkdir()
        _, counts = native_pass(iq, dest, dream, profile, 2)
        passes.append(dict(profile=profile, mlc_iterations=2, directory=str(dest.relative_to(out)), **counts))
    result["passes"] = passes
    identified = all(kcbs_identity(p["services"]) for p in passes)
    dumps = {out / p["directory"] / "rf/msc.bin": p["services"] for p in passes if p["native_rows"]}
    if identified and reacquire_extent is not None:
        windows = reacquire_windows(iq, out, dream, *reacquire_extent)
        result["reacquisition_windows"] = windows
        dumps.update({out / p["directory"] / "rf/msc.bin": p["services"] for p in windows
                      if p["identity_accepted"] and p["native_rows"]})
    extra = {}
    narrow = {}
    if identified and (recover_fades or recover_narrow_lines):
        recovery, extra = fade_passes(iq, out, dream, recover_narrow_lines=recover_narrow_lines)
        result["fade_recovery"] = recovery
        for entry in recovery.get("narrow_lines", {}).get("passes", []):
            wire = out / entry["directory"] / "rf/msc.bin"
            if wire in extra:
                narrow[wire] = extra.pop(wire)
    clock_dumps = {}
    if identified and recover_sample_clock:
        from drm_sample_clock import clock_passes
        with TemporaryDirectory(dir=out) as scratch:
            survey_source = iq if clock_survey_input is None else clock_survey_input
            clock, clock_dumps = clock_passes(iq, survey_source, out, dream, Path(scratch), corrected_passes)
            clock["survey_input"] = "original_container" if clock_survey_input is not None else "selected_channel"
            result["sample_clock_recovery"] = clock
    final_stat = iq.stat()
    if any(getattr(initial_stat, key) != getattr(final_stat, key)
           for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
        raise ValueError("IQ input changed during diversity demodulation")
    if not identified:
        result["reason"] = "at least one pass did not independently identify the A00002 data service"
        return result
    with TemporaryDirectory(dir=directory) as staging:
        nominal = Path(staging) if clock_dumps else directory
        if narrow:
            # Establish which ordinary fade evidence is safe before trying the filtered
            # traces. A contradictory filtered packet cannot discard an accepted fade.
            with TemporaryDirectory(dir=directory) as scratch:
                _, dumps = assemble_fade_union(Path(scratch), dumps, extra, result["fade_recovery"])
            receipt, dumps = assemble_fade_union(nominal, dumps, narrow, result["fade_recovery"]["narrow_lines"])
        elif recover_fades or recover_narrow_lines:
            receipt, dumps = assemble_fade_union(nominal, dumps, extra, result["fade_recovery"])
        else:
            receipt = assemble(list(dumps), nominal)
        if clock_dumps:
            receipt, dumps = assemble_clock_union(directory, nominal, receipt, dumps, clock_dumps, clock)
    result.update(status="combined", **receipt)
    add_broadcast_outputs(result, out, directory / "transport", dumps)
    if dumps:
        result["transport_directory"] = "diversity/transport"
    return result


def receive(source, out, dream, decoder, *, diversity=False, sample_rate=None, offset_hz=0.0,
            additional_profiles=(), reacquire=False, estimate_speech=False, glottal_onsets=False, waveform_speech=False,
            estimate_music=False, refine_music=False, music_repeat_rate=False, recover_fades=False,
            recover_narrow_lines=False, recover_sample_clock=False):
    recover_narrow_lines = recover_narrow_lines or recover_sample_clock
    recover_fades = recover_fades or recover_narrow_lines
    source = source.resolve(strict=True)
    out = out.resolve()
    dream = offline_dream(dream)
    source_stat = source.stat()
    suffix = source.suffix.lower()
    if suffix in (".cs8", ".cf32"):
        source_format = suffix[1:].upper()
        if type(sample_rate) is not int or sample_rate <= 0:
            raise ValueError(f"raw {source_format} requires a positive integer --sample-rate in complex pairs per second")
        if not isfinite(offset_hz) or abs(offset_hz) + 5000 > sample_rate / 2:
            raise ValueError(f"{source_format} offset must be finite and the 10 kHz channel must fit inside the input bandwidth")
        rate = sample_rate
        pairs = cs8_frames(source) if suffix == ".cs8" else cf32_frames(source)
    else:
        if sample_rate is not None or offset_hz != 0:
            raise ValueError("--sample-rate and nonzero --offset-hz apply to raw .cs8 and .cf32 recordings")
        info = sf.info(source)
        if info.channels != 2 or info.frames <= 0:
            raise ValueError("supply a nonempty stereo IQ recording")
        rate, pairs, source_format = info.samplerate, info.frames, info.format
    out.mkdir(parents=True, exist_ok=False)
    report = dict(status="receiving", source=str(source), source_format=source_format,
                  source_bytes=source_stat.st_size, sample_pairs=pairs, sample_rate_hz=rate,
                  channel_offset_hz=offset_hz, dream=str(dream))
    receipt = out / "report.json"
    save(receipt, report)
    try:
        with TemporaryDirectory(dir=out) as tmp:
            iq = source
            if suffix == ".cs8":
                iq = Path(tmp) / "channel.wav"
                frames = convert_cs8(source, iq, rate, 48000, offset_hz, 0, pairs)
                if frames != (pairs * 48000 + rate - 1) // rate:
                    raise ValueError("CS8 conversion produced an incomplete 48 kHz input")
                channel = dict(source=str(source), source_format="CS8", source_subtype="signed int8",
                               channels=["I", "Q"], source_sample_rate_hz=rate, source_frames=pairs,
                               source_sample_range=[0, pairs], offset_hz=offset_hz,
                               offset_convention="selected channel frequency minus source center frequency",
                               output_sample_zero_source_frame=0, output_sample_rate_hz=48000,
                               output_frames=frames, output_subtype="PCM_16")
                save(out / "channel.json", channel)
            elif suffix == ".cf32" or (abs(rate - 12000) > 3 and rate != 48000):
                iq = Path(tmp) / "channel.wav"
                channel = extract(source, iq, offset_hz, cf32_rate=rate if suffix == ".cf32" else None)
                if channel["source_frames"] != pairs:
                    raise ValueError("channel preparation consumed a different source length")
                channel.pop("output")  # intermediate exists only during demodulation
                save(out / "channel.json", channel)
            initial_stat = iq.stat()
            signals, counts = native_pass(iq, out, dream, "wiener", 1)
            report.update(counts)
            if diversity or reacquire or recover_fades:
                extent = (pairs, rate) if reacquire or recover_fades else None
                report["diversity"] = combine_profiles(iq, out, dream, counts, initial_stat, additional_profiles,
                                                       extent, recover_fades=recover_fades,
                                                       recover_narrow_lines=recover_narrow_lines,
                                                       recover_sample_clock=recover_sample_clock,
                                                       clock_survey_input=source if suffix not in (".cs8", ".cf32") else None)
        final_stat = source.stat()
        if any(getattr(source_stat, key) != getattr(final_stat, key)
               for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise ValueError("source IQ recording changed during reception")
        report["consumed_sample_pairs"] = pairs
        msc = out / "rf/msc.bin"
        has_rows = bool(report["native_rows"])
        services = report["services"]
        report.update(assemble([msc] if has_rows else [], out))
        is_kcbs = kcbs_identity(services)
        if is_kcbs:
            add_broadcast_outputs(report, out, out / "transport", {msc: services} if has_rows else {})
        report["audio"] = dict(supplied_words=0, pcm_samples=0, runs=[])
        report["text"] = dict(status="unavailable", records=0)
        if not has_rows:
            status = "signalling_only" if services else "no_msc_output"
        elif not services:
            status = "msc_without_service_identity"
        elif is_kcbs:
            literal = scan_direct_text(msc, signals)
            save(out / "native-text.json", literal)
            report["text"] = dict(status="literal_scan_complete", records=len(literal["records"]),
                                  blocks_checked=literal["blocks_checked"], report_file="native-text.json")
            records_found = literal["records"] or report.get("assembled_text", {}).get("records")
            status = "received_text" if records_found else "transport_only"
            report["audio"]["reason"] = "KCBS application payload has no verified complete EVS words in this receiver."
        else:
            try:
                fixture_service(signals)
            except ValueError as error:
                status = "transport_only"
                report["audio"]["reason"] = str(error)
            else:
                report["audio"] = decode_clear_service(msc, signals, decoder, out / "audio")
                report["text"] = dict(status="clear_service_scan_complete", records=report["audio"]["text_records"],
                                      records_file="audio/" + report["audio"]["records_file"])
                status = "clear_audio" if report["audio"]["supplied_words"] else "no_clear_groups"
        if report.get("diversity", {}).get("assembled_text", {}).get("records"):
            status = "received_text"
        estimators = []
        if estimate_speech or glottal_onsets or waveform_speech:
            options = []
            if glottal_onsets:
                options.append("--glottal-onsets")
            if waveform_speech:
                options.append("--waveform-speech")
            estimators.append(("speech", options))
        if estimate_music or refine_music:
            estimators.append(("music", ["--refine-music"] if refine_music else []))
        if music_repeat_rate:
            estimators.append(("repeat_rate", []))
        for kind, options in estimators:
            key = "estimated_" + kind
            folder = out / ("estimated-" + kind.replace("_", "-"))
            projection = report.get("diversity", {}).get("direct_slots") or report.get("direct_slots")
            if not is_kcbs or not projection:
                report[key] = dict(status="no_kcbs_projection", estimated_samples=0, files=[])
                continue
            command = [sys.executable, "-B", str(ROOT / f"scripts/estimate_kcbs_{kind}.py"),
                       str(out / projection["file"]), str(folder), *options]
            subprocess.run(command, check=True)
            estimates = json.loads((folder / "report.json").read_bytes())
            report[key] = dict(status=estimates["status"], report_file=f"{folder.name}/report.json",
                               estimated_samples=estimates["estimated_samples"],
                               silence_samples=estimates["silence_samples"],
                               files=[f"{folder.name}/{entry['file']}" for entry in estimates["files"]])
            if kind == "speech" and glottal_onsets:
                report[key]["glottal_onset_slots"] = estimates["glottal_onset_slots"]
            if kind == "speech" and waveform_speech:
                report[key]["waveform_profile_sha256"] = estimates["waveform_profile_sha256"]
            if kind == "repeat_rate":
                report[key].update(model_sha256=estimates["model_sha256"],
                                   track_file=f"{folder.name}/{estimates['track_file']}",
                                   track_sha256=estimates["track_sha256"],
                                   received_words=estimates["received_words"],
                                   tcx_supported_words=estimates["tcx_supported_words"])
            if kind == "music":
                report[key]["model_sha256"] = estimates["model_sha256"]
                if refine_music:
                    report[key]["refinement_sha256"] = estimates["refinement_sha256"]
        report["status"] = status
    except Exception as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        save(receipt, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path, help="stereo I/Q WAV, 12/48 kHz I/Q FLAC, or raw interleaved .cs8/.cf32 (I then Q)")
    parser.add_argument("out", type=Path, help="new output directory")
    parser.add_argument("--dream", type=Path, default=os.getenv("KCBS_DREAM"),
                        help="finite-input Dream binary (default: KCBS_DREAM or a compatible local build)")
    parser.add_argument("--decoder", type=Path, default=ROOT / "work/evs_gcc_independent/EVS_dec")
    parser.add_argument("--sample-rate", type=int, help="required for raw .cs8 or little-endian float32 .cf32, in complex pairs per second")
    parser.add_argument("--offset-hz", type=float, default=0.,
                        help="raw IQ channel frequency minus recording center in Hz (default 0)")
    parser.add_argument("--diversity", action="store_true",
                        help="combine CRC-checked A00002 transport from three native estimators of the same IQ")
    parser.add_argument("--reacquire", action="store_true",
                        help="add overlapping 64 s windows and extra acquisition starts for 20–72 s recordings "
                             "to the three whole-file diversity passes")
    parser.add_argument("--recover-fades", action="store_true",
                        help="include reacquisition and two additional finite passes when DRM pilots support frequency correction")
    parser.add_argument("--recover-narrow-lines", action="store_true",
                        help="include fade recovery and try subtracting persistent off-grid lines before two extra passes")
    parser.add_argument("--recover-sample-clock", action="store_true",
                        help="include narrow-line recovery and try both signs of a measured clock offset for additional checked native packets")
    parser.add_argument("--estimate-speech", action="store_true",
                        help="also render a speech-trained waveform estimate from received KCBS fields")
    parser.add_argument("--glottal-onsets", action="store_true",
                        help="render estimated speech using the received EVS glottal impulses at transition onsets")
    parser.add_argument("--waveform-speech", action="store_true",
                        help="render speech using the low-frequency estimator trained on the reconstructed waveform")
    parser.add_argument("--estimate-music", action="store_true",
                        help="render a music-trained spectral estimate from directly received A00002 fields")
    parser.add_argument("--refine-music", action="store_true",
                        help="render the experimental seven-donor coarse-spectrum music estimate")
    parser.add_argument("--music-repeat-rate", action="store_true",
                        help="write a repeat-rate tone and per-word frequencies from received KCBS music fields")
    args = parser.parse_args()
    try:
        report = receive(args.iq, args.out, args.dream, args.decoder, diversity=args.diversity,
                         sample_rate=args.sample_rate, offset_hz=args.offset_hz, reacquire=args.reacquire,
                         estimate_speech=args.estimate_speech, glottal_onsets=args.glottal_onsets,
                         waveform_speech=args.waveform_speech, estimate_music=args.estimate_music,
                         refine_music=args.refine_music, music_repeat_rate=args.music_repeat_rate, recover_fades=args.recover_fades,
                         recover_narrow_lines=args.recover_narrow_lines, recover_sample_clock=args.recover_sample_clock)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
