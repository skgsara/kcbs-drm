"""Refit the TCX level model and check every published November 27 receiver estimate."""
import argparse
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

import evaluate_level as study

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from tcx_music_level import export_tcx_music_level


def compare(projection, fit, exported_csv):
    with np.load(projection, allow_pickle=False) as src:
        keep = src["direct_octet_mask"][:, :, study.VISIBLE].all(axis=2)
        words = np.where(study.VISIBLE, src["direct_octets"][keep], np.uint8(0))
        coords = (20 * src["ticks"][:, None] + np.arange(20))[keep]

    expected_coords, expected_levels, runs = [], [], []
    complete_runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    for run in complete_runs:
        if not len(run):
            continue
        chunk = words[run]
        slots, features = study.features(chunk, np.broadcast_to(study.VISIBLE, chunk.shape))
        first, last = int(coords[run[0]]), int(coords[run[-1]])
        runs.append(dict(first_coordinate=first, last_coordinate=last, slots=len(run), tcx_frames=len(slots)))
        if len(slots):
            expected_coords.extend((*divmod(int(coords[i]), 20), first, last) for i in run[slots])
            expected_levels.extend(fit.predict(features))

    summary = export_tcx_music_level(projection, exported_csv)
    if (summary["complete_projection_slots"] != len(coords) or summary["estimated_slots"] != len(expected_coords)
            or summary["runs_with_estimates"] != sum(r["tcx_frames"] > 0 for r in runs)):
        raise ValueError("receiver coverage differs from the independent projection")
    with exported_csv.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    keys = ("tick", "slot", "run_first_coordinate", "run_last_coordinate")
    if [tuple(int(row[k]) for k in keys) for row in rows] != expected_coords:
        raise ValueError("receiver time coordinates or inclusive run boundaries differ")
    emitted = np.array([float(row["predicted_relative_level_db"]) for row in rows])
    difference = np.abs(emitted - expected_levels)
    np.testing.assert_allclose(emitted, expected_levels, rtol=0, atol=1e-12)
    return dict(complete_slots=len(coords), checked_tcx_frames=len(rows), runs=runs,
                maximum_absolute_error_db=float(np.max(difference, initial=0.0)),
                receiver_csv_sha256=study.digest(exported_csv))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Fresh JSON result path")
    parser.add_argument("--a1", type=Path, default=study.model.BASELINE, help="Three-donor music cache")
    parser.add_argument("--native", type=Path, default=ROOT / "work/dec01-iq/nov27-research",
                        help="Directory with November 27 IQ files and rf-*/transport/direct-slots.npz")
    args = parser.parse_args()
    pinned = HERE / "receipt.json"
    receipt = json.loads(pinned.read_text())
    if (study.digest(HERE / "evaluate_level.py") != receipt["code_sha256"]
            or study.digest(HERE / "protocol.md") != receipt["protocol_sha256"]):
        raise ValueError("study scorer or protocol differs from the sibling receipt")
    with threadpool_limits(limits=1), TemporaryDirectory() as temporary:
        fit = study.fit_level(args.a1, receipt["donors"])
        np.testing.assert_allclose(fit.coef_, receipt["coefficients_db"], rtol=0, atol=1e-13)
        captures = {}
        for band, (iq_hash, projection_hash) in study.PROJECTIONS.items():
            source = args.native / f"KCBS2_20261127T061722Z_{band}kHz_IQ.wav"
            projection = args.native / f"rf-{band}/transport/direct-slots.npz"
            if (study.digest(source) != iq_hash or study.digest(projection) != projection_hash
                    or projection_hash != receipt["receivers"][band]["projection_sha256"]):
                raise ValueError(f"{band} kHz capture or projection changed")
            captures[band] = dict(iq_sha256=iq_hash, projection_sha256=projection_hash,
                                  **compare(projection, fit, Path(temporary) / f"{band}.csv"))
    result = dict(study_receipt_sha256=study.digest(pinned), scorer_sha256=receipt["code_sha256"],
                  validation_script_sha256=study.digest(Path(__file__)),
                  receiver_exporter_sha256=study.digest(ROOT / "scripts/tcx_music_level.py"),
                  donors=[d["name"] for d in receipt["donors"]], refitted_coefficients_db=fit.coef_.tolist(),
                  absolute_tolerance_db=1e-12, captures=captures)
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
