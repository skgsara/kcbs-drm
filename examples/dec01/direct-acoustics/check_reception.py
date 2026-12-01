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
    cells = {(int(r["counter"]), int(r["phase"]), int(r["cycle"]), int(r["position"])) for r in rows}
    if len(cells) != len(rows):
        raise ValueError(f"duplicate slot in {table}")
    for row in rows:
        if row["midframe_lag_samples"]:
            lag, hz = float(row["midframe_lag_samples"]), float(row["midframe_pitch_hz"])
            if lag * 4 != round(lag * 4) or not np.isclose(lag * hz, 12800):
                raise ValueError(f"inconsistent pitch in {row}")
    innovation = assembly["direct_innovation"]
    archive = directory / innovation["file"]
    with np.load(archive, allow_pickle=False) as saved:
        tracks, pulses = saved["known_tracks"], saved["pulses"]
        coords = list(zip(saved["ticks"].tolist(), saved["slots"].tolist(), strict=True))
    n = len(coords)
    if (len(set(coords)) != n or tracks.shape != (n, 4, 4) or pulses.shape != (n, 4, 64)
            or tracks.dtype != np.bool_ or pulses.dtype != np.int8):
        raise ValueError(f"invalid slot or sample layout in {archive}")
    if (n != innovation["slots_with_tracks"] or not tracks.any(axis=(-2, -1)).all()
            or int(tracks.sum()) != innovation["known_tracks"]
            or int(tracks.all(axis=-1).sum()) != innovation["fully_observed_subframes"]
            or np.any(pulses.reshape(n, 4, 16, 4) * ~tracks[:, :, None, :])):
        raise ValueError(f"innovation track receipts disagree in {archive}")
    return dict(complete_groups=assembly["unique_complete_counters"], fields=fields,
                csv_sha256=sha256(table), slots_with_tracks=n, known_tracks=int(tracks.sum()),
                signed_unit_pulses=int(np.abs(pulses).sum()), fully_observed_subframes=innovation["fully_observed_subframes"],
                innovation_sha256=sha256(archive), verified_words=assembly["coverage"]["supplied_audio_words"])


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
