"""Verify acoustic exports in one IQ receiver report and print a compact receipt."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from evs_pitch_trajectory import estimate_trajectory
from evs_voiced_pitch_bounds import voiced_pitch_bounds
from receiver_acelp_layout import core_field_words


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def group_modes(directory, assembly):
    projection = directory / assembly["direct_slots"]["file"]
    with np.load(projection.with_name("groups.npz"), allow_pickle=False) as assembled:
        counters = assembled["counters"].astype(np.int64)
    with np.load(projection, allow_pickle=False) as archive:
        ticks = archive["ticks"]
        requested = counters[:, None] * 3 + np.arange(3)
        indices = np.searchsorted(ticks, requested)
        if (len(counters) != assembly["unique_complete_counters"] or np.any(indices >= len(ticks))
                or not np.array_equal(ticks[indices], requested)
                or not archive["direct_octet_mask"][indices, :, 0].all()):
            raise ValueError("complete group coordinates or mode receipts disagree")
        modes = archive["direct_octets"][indices, :, 0].reshape(len(counters), 60)
    tcx = (modes >= 0xfc).all(axis=1)
    hq = ((modes >= 0xf8) & (modes <= 0xfb)).all(axis=1)
    transform = (modes >= 0xf8).all(axis=1)
    return dict(all_tcx20=int(tcx.sum()), all_hq=int(hq.sum()),
                tcx20_and_hq_only=int((transform & ~tcx & ~hq).sum()),
                contains_another_mode=int((~transform).sum()))


def check_gsc(directory, fields):
    archive = directory / fields["file"]
    with np.load(archive, allow_pickle=False) as saved:
        positions = 20 * saved["ticks"].astype(np.int64) + saved["slots"]
        edges = saved["band_edges_hz"]
        relative, absolute = saved["relative_mask"], saved["absolute_mask"]
        if (edges.shape != (17,) or not np.all(np.diff(edges) > 0) or (edges[0], edges[8], edges[-1]) != (0, 2800, 6400)
                or relative.shape != (len(positions), 16) or absolute.shape != relative.shape
                or not np.array_equal(relative, np.isfinite(saved["relative_log10"]))
                or not np.array_equal(absolute, np.isfinite(saved["absolute_log10"]))
                or np.any(absolute & ~relative) or np.any(np.diff(positions) <= 0)):
            raise ValueError(f"inconsistent GSC bands or slot coordinates in {archive}")
    if (len(positions) != fields["slots_with_shape"] or relative.sum(axis=0).tolist() != fields["relative_values_by_band"]
            or absolute.sum(axis=0).tolist() != fields["absolute_values_by_band"]):
        raise ValueError(f"GSC counts disagree in {archive}")
    visible = positions[relative[:, :8].all(axis=1)]
    breaks = np.flatnonzero(np.diff(visible) != 1) + 1
    lengths = np.diff(np.r_[0, breaks, len(visible)])
    return dict(sha256=sha256(archive), slots_with_shape=len(positions),
                low_band_relative_slots=len(visible), low_band_absolute_slots=int(absolute[:, :8].all(axis=1).sum()),
                upper_band_absolute_slots=int(absolute[:, 8:].all(axis=1).sum()), longest_low_shape_run_slots=int(lengths.max()))


def check_hq_switch(directory, assembly):
    summary = assembly["direct_hq_switch"]
    path = directory / summary["file"]
    with np.load(directory / assembly["direct_slots"]["file"], allow_pickle=False) as raw:
        ticks, words, known = (raw[key] for key in ("ticks", "direct_octets", "direct_octet_mask"))
    switching = known[..., 0] & (words[..., 0] == 0xfa)
    track0 = switching & known[..., 26] & known[..., 27] & known[..., 30]
    track3 = switching & known[..., 29] & known[..., 30]
    row, slot = np.nonzero(track0 | track3)
    expected_tracks = np.zeros((len(slot), 4), bool)
    expected_tracks[:, 0], expected_tracks[:, 3] = track0[row, slot], track3[row, slot]
    with np.load(path, allow_pickle=False) as data:
        samples, tracks = data["pulses"], data["known_tracks"]
        if (not np.array_equal(data["ticks"], ticks[row]) or not np.array_equal(data["slots"], slot)
                or tracks.dtype != bool or not np.array_equal(tracks, expected_tracks)
                or samples.shape != (len(slot), 64) or samples.dtype != np.int8
                or np.any(samples.reshape(len(slot), 16, 4) * ~tracks[:, None, :])):
            raise ValueError(f"HQ transition samples or coordinates disagree in {path}")
    counts = dict(fa_slots=int(switching.sum()), slots_with_tracks=len(slot), tracks_by_number=tracks.sum(0).tolist(),
                  known_samples=int(16 * tracks.sum()), occupied_samples=int(np.count_nonzero(samples)),
                  signed_unit_pulses=int(np.abs(samples).sum()))
    if any(summary[k] != v for k, v in counts.items()):
        raise ValueError(f"HQ transition counts disagree in {path}")
    return dict(sha256=sha256(path), **counts)


def check_music_level(directory, assembly):
    info = assembly["estimated_tcx_music_level"]
    with np.load(directory / assembly["direct_slots"]["file"], allow_pickle=False) as projection:
        visible = np.arange(33) % 3 != 1
        rows, slots = np.nonzero(projection["direct_octet_mask"][:, :, visible].all(axis=2))
        coords = projection["ticks"][rows].astype(np.int64) * 20 + slots
        tcx = projection["direct_octets"][rows, slots, 0] >= 0xfc
    if len(coords) != info["complete_projection_slots"] or int(tcx.sum()) != info["estimated_slots"]:
        raise ValueError("estimated TCX music coverage differs from eligible receiver slots")
    if not tcx.any():
        if info["runs_with_estimates"] or "file" in info:
            raise ValueError("unexpected TCX music estimate without eligible slots")
        return info
    path = directory / info["file"]
    with path.open(encoding="utf-8", newline="") as stream:
        records = list(csv.DictReader(stream))
    if (len(records) != tcx.sum() or
            [(int(row["tick"]), int(row["slot"])) for row in records] != [divmod(int(c), 20) for c in coords[tcx]]):
        raise ValueError(f"estimated TCX music coordinates disagree in {path}")
    runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    offset = run_count = 0
    for run in runs:
        count = int(tcx[run].sum())
        if not count:
            continue
        group = records[offset:offset + count]
        expected = (int(coords[run[0]]), int(coords[run[-1]]))
        levels = np.array([float(row["predicted_relative_level_db"]) for row in group])
        if (any((int(row["run_first_coordinate"]), int(row["run_last_coordinate"])) != expected for row in group)
                or not np.isfinite(levels).all() or abs(levels.mean()) > 1e-9):
            raise ValueError(f"invalid run or relative levels in {path}")
        offset += count
        run_count += 1
    if run_count != info["runs_with_estimates"]:
        raise ValueError("estimated TCX music run count differs")
    return dict(sha256=sha256(path), **info)


def check_array(saved, name, expected):
    if name not in saved:
        raise ValueError(f"missing archive field {name}")
    value = saved[name]
    if value.dtype != expected.dtype or not np.array_equal(value, expected, equal_nan=True):
        raise ValueError(f"{name} differs from the directly received observations")


def check_positions(saved, prefix, ticks, words, rows, slots):
    check_array(saved, prefix + "ticks", ticks[rows])
    check_array(saved, prefix + "slots", slots.astype(np.uint8))
    check_array(saved, prefix + "mode_octets", words[rows, slots, 0])


def check_partial_innovation(saved, summary, projection):
    if summary.get("partial_samples_format") != "kcbs-direct-partial-innovation-v1":
        raise ValueError("missing or unsupported partial innovation format")
    with np.load(projection, allow_pickle=False) as direct:
        ticks, words, known = (direct[key] for key in ("ticks", "direct_octets", "direct_octet_mask"))
    samples, exact = partial_fixed_codebook_pulses(core_field_words(words, known), known)
    complete = exact.reshape(*words.shape[:2], 4, 16, 4).all(axis=-2)
    complete_samples = np.tile(complete, (1, 1, 1, 16))
    rows, slots = np.nonzero(complete.any(axis=(-2, -1)))
    check_positions(saved, "", ticks, words, rows, slots)
    check_array(saved, "known_tracks", complete[rows, slots])
    check_array(saved, "pulses", np.where(complete_samples[rows, slots], samples[rows, slots], np.int8(0)))

    # Partial rows have independent coordinates. Some slots have no complete track.
    additional = exact & ~complete_samples
    rows, slots = np.nonzero(additional.any(axis=(-2, -1)))
    check_positions(saved, "partial_", ticks, words, rows, slots)
    mask = additional[rows, slots]
    check_array(saved, "partial_known_samples_packed", np.packbits(mask, axis=-1, bitorder="big"))
    signed = samples[rows, slots]
    indices = np.flatnonzero(mask & (signed != 0))
    values = signed.ravel()[indices]
    check_array(saved, "partial_nonzero_flat_indices", indices.astype(np.uint64))
    check_array(saved, "partial_nonzero_values", values)
    counts = dict(slots_with_partial_samples=len(rows), partial_exact_samples=int(mask.sum()),
                  partial_nonzero_samples=len(values))
    if any(summary.get(key) != count for key, count in counts.items()):
        raise ValueError("partial innovation totals disagree with the direct projection")
    return dict(**counts, exact_zero_samples=int(mask.sum()) - len(values),
                positive_samples=int(np.count_nonzero(values > 0)), negative_samples=int(np.count_nonzero(values < 0)))


def check_voiced_pitch(directory, assembly):
    summary = assembly["direct_voiced_pitch"]
    if summary.get("format") != "evs-voiced-pitch-bounds-v1":
        raise ValueError("missing or unsupported VOICED pitch bounds format")
    with np.load(directory / assembly["direct_slots"]["file"], allow_pickle=False) as direct:
        ticks, words, known = (direct[key] for key in ("ticks", "direct_octets", "direct_octet_mask"))
    low, high, change = voiced_pitch_bounds(words, known)
    rows, slots = np.nonzero(np.isfinite(low[..., 0]))
    path = directory / summary["file"]
    with np.load(path, allow_pickle=False) as saved:
        check_positions(saved, "", ticks, words, rows, slots)
        for key, expected in (("lag_low", low), ("lag_high", high), ("exact_change", change)):
            check_array(saved, key, expected[rows, slots].astype(np.float32))
    bounded, changes = np.isfinite(low[rows, slots]), np.isfinite(change[rows, slots])
    counts = dict(frames_with_bounds=len(rows), bounded_subframes=int(bounded.sum()), exact_changes=int(changes.sum()))
    if any(summary.get(key) != count for key, count in counts.items()):
        raise ValueError(f"VOICED pitch counts disagree in {path}")
    return dict(sha256=sha256(path), **counts, bounded_by_subframe=bounded.sum(axis=0).tolist(),
                exact_changes_by_subframe=changes.sum(axis=0).tolist())


def check_estimated_pitch(directory, assembly):
    summary = assembly["estimated_voiced_pitch"]
    if summary.get("format") != "kcbs-estimated-voiced-pitch-v1":
        raise ValueError("unknown estimated VOICED pitch format")
    with np.load(directory / assembly["direct_voiced_pitch"]["file"], allow_pickle=False) as direct:
        low, high, changes = (direct[k].astype(np.float64) for k in ("lag_low", "lag_high", "exact_change"))
        complete = np.isfinite(low).all(axis=1) & np.isfinite(high).all(axis=1)
        ticks, slots, modes = (direct[k][complete] for k in ("ticks", "slots", "mode_octets"))
    coords = ticks.astype(np.int64) * 20 + slots
    low, high, changes = low[complete], high[complete], changes[complete, 1:]
    runs = [run for run in np.split(coords, np.flatnonzero(np.diff(coords) != 1) + 1) if len(run)]
    lengths = [len(run) for run in runs]
    starts = np.array([run[0] for run in runs], np.int64)
    ends = np.array([run[-1] for run in runs], np.int64)
    periods = estimate_trajectory(coords, low, high)
    path = directory / summary["file"]
    with np.load(path, allow_pickle=False) as saved:
        for key, data in (("ticks", ticks), ("slots", slots), ("mode_octets", modes),
                          ("estimated_lag_samples", periods), ("estimated_pitch_hz", 12800. / periods),
                          ("run_first_coordinate", np.repeat(starts, lengths)),
                          ("run_last_coordinate", np.repeat(ends, lengths))):
            check_array(saved, key, data)
    known = np.isfinite(changes)
    if (np.any(periods < low - 1e-10) or np.any(periods > high + 1e-10) or
            not np.allclose(np.diff(periods, axis=1)[known], changes[known], rtol=0, atol=1e-10)):
        raise ValueError("estimated VOICED periods violate received bounds or changes")
    counts = dict(estimated_frames=len(ticks), estimated_subframes=periods.size,
                  runs=len(runs), singleton_runs=lengths.count(1), longest_run_frames=max(lengths, default=0))
    if any(summary.get(key) != value for key, value in counts.items()):
        raise ValueError("estimated VOICED pitch coverage mismatch")
    return dict(sha256=sha256(path), **counts, directly_known_changes_preserved=int(known.sum()))


def check(directory, assembly):
    fields = assembly["direct_acoustics"]
    table = directory / fields["file"]
    with table.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    metadata = {"counter", "phase", "cycle", "position", "mode_hex", "branch"}
    counts = Counter(key for row in rows for key, val in row.items() if key not in metadata and val != "")
    if (counts != fields["by_field"] or Counter(row["branch"] for row in rows) != fields["by_branch"]
            or len(rows) != fields["slots_with_fields"]):
        raise ValueError(f"field totals disagree in {table}")
    if "slots_with_direct_shb_parameters" in fields:
        controls = ("shb_shape_index", "shb_frame_gain_index", "shb_first_prototype_lsf_index")
        covered = sum(any(row[key] != "" for key in controls) for row in rows)
        if covered != fields["slots_with_direct_shb_parameters"]:
            raise ValueError(f"high-band slot total disagrees in {table}")
    cells = {(int(r["counter"]), int(r["phase"]), int(r["cycle"]), int(r["position"])) for r in rows}
    if len(cells) != len(rows):
        raise ValueError(f"duplicate slot in {table}")
    periods = [("midframe_lag_samples", "midframe_pitch_hz")]
    periods.extend((f"pitch_lag_samples_sf{s}", f"pitch_hz_sf{s}") for s in range(4))
    for row in rows:
        for lag_field, hz_field in periods:
            lag, hz = row.get(lag_field, ""), row.get(hz_field, "")
            if lag == "" and hz == "":
                continue
            if (not lag or not hz or float(lag) * 4 != round(float(lag) * 4)
                    or not np.isclose(float(lag) * float(hz), 12800)):
                raise ValueError(f"inconsistent {lag_field} in {row}")
    innovation = assembly["direct_innovation"]
    archive = directory / innovation["file"]
    partial = None
    with np.load(archive, allow_pickle=False) as saved:
        tracks, pulses = saved["known_tracks"], saved["pulses"]
        coords = list(zip(saved["ticks"].tolist(), saved["slots"].tolist(), strict=True))
        if "mode_octets" in saved.files:
            with np.load(directory / assembly["direct_slots"]["file"], allow_pickle=False) as projected:
                ticks = projected["ticks"]
                word_rows = np.searchsorted(ticks, saved["ticks"])
                slots = saved["slots"]
                if (np.any(word_rows >= len(ticks)) or not np.array_equal(ticks[word_rows], saved["ticks"])
                        or not np.all(projected["direct_octet_mask"][word_rows, slots, 0])
                        or not np.array_equal(saved["mode_octets"], projected["direct_octets"][word_rows, slots, 0])):
                    raise ValueError(f"innovation modes differ from received octets in {archive}")
        if ("slots_with_partial_samples" in innovation or any(key.startswith("partial_") for key in innovation)
                or any(key.startswith("partial_") for key in saved.files)):
            partial = check_partial_innovation(saved, innovation, directory / assembly["direct_slots"]["file"])
    n = len(coords)
    if (len(set(coords)) != n or tracks.shape != (n, 4, 4) or pulses.shape != (n, 4, 64)
            or tracks.dtype != np.bool_ or pulses.dtype != np.int8):
        raise ValueError(f"invalid slot or sample layout in {archive}")
    if (n != innovation["slots_with_tracks"] or not tracks.any(axis=(-2, -1)).all()
            or int(tracks.sum()) != innovation["known_tracks"]
            or int(tracks.all(axis=-1).sum()) != innovation["fully_observed_subframes"]
            or np.any(pulses.reshape(n, 4, 16, 4) * ~tracks[:, :, None, :])):
        raise ValueError(f"innovation track receipts disagree in {archive}")
    result = dict(complete_groups=assembly["unique_complete_counters"], complete_group_modes=group_modes(directory, assembly),
                fields=fields,
                csv_sha256=sha256(table), slots_with_tracks=n, known_tracks=int(tracks.sum()),
                signed_unit_pulses=int(np.abs(pulses).sum()), fully_observed_subframes=innovation["fully_observed_subframes"],
                innovation_sha256=sha256(archive), verified_words=assembly["coverage"]["supplied_audio_words"])
    if "direct_gsc_envelope" in assembly:
        result["gsc"] = check_gsc(directory, assembly["direct_gsc_envelope"])
    if "direct_hq_switch" in assembly:
        result["hq_switch"] = check_hq_switch(directory, assembly)
    if "direct_lsf_residual" in assembly:
        observed = assembly["direct_lsf_residual"]
        path = directory / observed["file"]
        with np.load(path, allow_pickle=False) as residual:
            mask = residual["coordinate_sign_mask"]
            if (mask.dtype != bool or not np.array_equal(mask, residual["coordinate_sign"] != 0)
                    or mask.shape != (observed["slots_with_fields"], 8)
                    or mask.sum(0).tolist() != observed["by_coordinate_sign"]
                    or int(mask.sum()) != observed["coordinate_signs"]):
                raise ValueError(f"residual sign masks disagree in {path}")
            for key in ("scale", "squared_norm", "leader"):
                if residual[key + "_mask"].sum() != observed["slots_with_" + key]:
                    raise ValueError(f"residual {key} count disagrees in {path}")
        result["lsf_residual"] = dict(sha256=sha256(path), **observed)
    if "assembled_text" in assembly:
        summary = assembly["assembled_text"]
        path = directory / summary["file"]
        text = json.loads(path.read_bytes())
        if (len(text["records"]) != summary["records"] or text["blocks_checked"] != assembly["crc_valid_assigned_units"]
                or text["blocks_checked"] != summary["blocks_checked"]):
            raise ValueError(f"assembled text totals disagree in {path}")
        result["assembled_text"] = dict(sha256=sha256(path), **summary)
    if "estimated_tcx_music_level" in assembly:
        result["estimated_tcx_music_level"] = check_music_level(directory, assembly)
    if partial is not None:
        result["partial_innovation"] = partial
    if "direct_voiced_pitch" in assembly:
        result["voiced_pitch"] = check_voiced_pitch(directory, assembly)
    if "estimated_voiced_pitch" in assembly:
        result["estimated_voiced_pitch"] = check_estimated_pitch(directory, assembly)
    return result


def receipt(directory, default_run=None):
    report_file = directory / "report.json"
    report = json.loads(report_file.read_bytes())
    iq = Path(report["source"])
    result = dict(iq_name=iq.name, iq_sha256=sha256(iq), report_sha256=sha256(report_file),
                  primary=check(directory, report), diversity=check(directory, report["diversity"]))
    if default_run is not None:
        default_report = json.loads((default_run / "report.json").read_bytes())
        primary = {key: val for key, val in report.items() if key != "diversity"}
        if report["diversity"].get("assembled_text", {}).get("records"):
            if report["status"] != "received_text":
                raise ValueError("receiver status omits the text recovered by diversity")
            if not (report["text"]["records"] or report.get("assembled_text", {}).get("records")):
                primary["status"] = "transport_only" if primary["native_rows"] else "signalling_only"
        if default_report != primary:
            raise ValueError("the two-argument receiver's primary report differs from the diversity run")
        files = ["rf/msc.bin", "rf/signalling.bits"]
        files.extend(default_report[key]["file"] for key in ("direct_slots", "direct_acoustics", "direct_innovation"))
        files.extend(default_report[key]["file"] for key in ("direct_gsc_envelope", "direct_hq_switch", "direct_lsf_residual")
                     if key in default_report)
        level = default_report.get("estimated_tcx_music_level", {})
        if "file" in level:
            files.append(level["file"])
        if "direct_voiced_pitch" in default_report:
            files.append(default_report["direct_voiced_pitch"]["file"])
        if "estimated_voiced_pitch" in default_report:
            files.append(default_report["estimated_voiced_pitch"]["file"])
        digests = {file: sha256(default_run / file) for file in files}
        if any(sha256(directory / file) != digest for file, digest in digests.items()):
            raise ValueError("the two-argument receiver has a different primary output")
        result["default_command"] = dict(report_sha256=sha256(default_run / "report.json"),
                                         consumed_sample_pairs=default_report["consumed_sample_pairs"],
                                         status=default_report["status"], pcm_samples=default_report["audio"]["pcm_samples"],
                                         matching_primary_files=digests)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receptions", type=Path, nargs="+", help="directories produced by receive_drm_iq.py --diversity")
    parser.add_argument("--default-runs", type=Path, nargs="+", help="matching directories from the two-argument command")
    args = parser.parse_args()
    if args.default_runs is not None and len(args.receptions) != len(args.default_runs):
        parser.error("supply one default run per diversity reception, in the same order")
    defaults = args.default_runs or [None] * len(args.receptions)
    print(json.dumps([receipt(path, default) for path, default in zip(args.receptions, defaults, strict=True)],
                     indent=2, ensure_ascii=False))
