"""Verify acoustic exports in one IQ receiver report and print a compact receipt."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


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
    return result


def receipt(directory):
    report_file = directory / "report.json"
    report = json.loads(report_file.read_bytes())
    iq = Path(report["source"])
    return dict(iq_name=iq.name, iq_sha256=sha256(iq), report_sha256=sha256(report_file),
                primary=check(directory, report), diversity=check(directory, report["diversity"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receptions", type=Path, nargs="+", help="directories produced by receive_drm_iq.py --diversity")
    args = parser.parse_args()
    print(json.dumps([receipt(path) for path in args.receptions], indent=2, ensure_ascii=False))
