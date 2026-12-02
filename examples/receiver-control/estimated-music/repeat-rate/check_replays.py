"""Verify production estimates at both Nov 27 frequencies and the two negative RF controls."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STUDY = ROOT / "examples/dec01/direct-acoustics/music-pitch/period-trajectory/receiver"
REFERENCE = "e0e37986968ec4745c92a0379804bb57c74ea68d424b7ff5f28ef539e1b62d58"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(root):
    historic = STUDY / "receptions.json"
    if digest(historic) != REFERENCE:
        raise ValueError("Changed registered waveform or track")
    old = json.loads(historic.read_bytes())["receptions"]
    cases = {}
    for folder, reference in (("tone", "3205-full"), ("both", "3205-full"), ("6140", "6140-full")):
        directory = root / folder
        radio = json.loads((directory / "report.json").read_bytes())
        prior = old[reference]
        summary = radio["estimated_repeat_rate"]
        detail = json.loads((directory / summary["report_file"]).read_bytes())
        iq_sha = digest(Path(radio["source"]))
        projection = directory / radio["direct_slots"]["file"]
        track = directory / summary["track_file"]
        if (radio["consumed_sample_pairs"] != radio["sample_pairs"] or iq_sha != prior["iq_sha256"]
                or radio["audio"]["supplied_words"] != 0 or digest(projection) != prior["projection_sha256"]
                or digest(track) != prior["track_sha256"] or detail["files"] != prior["files"]):
            raise ValueError(f"Published IQ, projection, track or playback differs on {folder}")
        for key in ("received_words", "tcx_supported_words", "contiguous_runs", "received_samples", "silence_samples"):
            if detail[key] != prior[key]:
                raise ValueError(f"Unexpected {key} in {folder}")
        for row in prior["files"]:
            if digest(directory / "estimated-repeat-rate" / row["file"]) != row["sha256"]:
                raise ValueError(f"Signed PCM changed on {folder}")
        with np.load(projection, allow_pickle=False) as p, np.load(track, allow_pickle=False) as t:
            visible = np.arange(33) % 3 != 1
            row, slot = np.nonzero(p["direct_octet_mask"][:, :, visible].all(axis=2))
            np.testing.assert_array_equal(p["ticks"][row]*20+slot, t["native_word"])
            if len(t["native_word"]) != detail["received_words"] or int(t["tcx_support"].sum()) != detail["tcx_supported_words"]:
                raise ValueError(f"Inconsistent native clock or period evidence in {folder}")
        cases[folder] = dict(iq_sha256=iq_sha, service="A00002", consumed_iq_pairs=radio["consumed_sample_pairs"],
                             projection_sha256=digest(projection), track_sha256=digest(track),
                             received_words=detail["received_words"], tcx_supported_words=detail["tcx_supported_words"],
                             signed_wav_sha256=[row["sha256"] for row in detail["files"]])
    for folder, status, service, words in (("empty", "no_msc_output", set(), 0), ("foreign", "clear_audio", {"EF0201"}, 600)):
        directory = root / folder
        report = json.loads((directory / "report.json").read_bytes())
        if (report["status"] != status or {s["service_id"] for s in report["services"]} != service
                or report["audio"]["supplied_words"] != words or (directory / "estimated-repeat-rate").exists()
                or report["estimated_repeat_rate"] != {"status":"no_kcbs_projection","estimated_samples":0,"files":[]}):
            raise ValueError(f"Incorrect handling of {folder} IQ")
        cases[folder] = dict(iq_sha256=digest(Path(report["source"])), receiver_status=status,
                             supplied_clear_words=words, synthesised_repeat_rate_samples=0)
    return dict(historical_receptions_sha256=REFERENCE, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    results = verify(args.root)
    with args.output.open("x") as stream:
        json.dump(results, stream, indent=2)
        stream.write("\n")
