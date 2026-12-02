"""Check the November 19 native receiver against the previously published 24-second CS8 control."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
CONTROL = ROOT / "examples/receiver-control/sign-iq/field"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", type=Path, help="signed I/Q pairs from source seconds [156,180)")
    parser.add_argument("work", type=Path, help="fresh directory for even-pair view and receiver output")
    parser.add_argument("--dream", type=Path)
    args = parser.parse_args()
    expected = json.loads((CONTROL / "even-samples.json").read_bytes())
    if digest(args.window) != expected["source_window_sha256"]:
        raise ValueError("published raw window hash mismatch")
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    raw = work / "even.cs8"
    pairs = np.fromfile(args.window, np.int8).reshape(-1, 2)
    pairs[::2].tofile(raw)
    if digest(raw) != expected["output_sha256"]:
        raise ValueError("published even-pair input hash mismatch")
    rate = expected["output_rate_hz"]
    dest = work / "receiver"
    command = [sys.executable, str(ROOT / "scripts/receive_drm_iq.py"), str(raw), str(dest),
               "--sample-rate", str(rate), "--diversity"]
    if args.dream:
        command.extend(["--dream", str(args.dream.resolve())])
    with (work / "stdout.json").open("w") as log:
        subprocess.run(command, stdout=log, check=True)

    # The comparison uses only published physical MSC rows after every receiver pass is finished.
    report = json.loads((dest / "report.json").read_bytes())
    primary_msc = dest / "rf/msc.bin"
    archived = CONTROL / "odd-msc.bin"
    same = primary_msc.read_bytes() == archived.read_bytes()
    count = expected["output_sample_pairs"]
    if (not same or report["consumed_sample_pairs"] != count or not report["services"] or
            any(s["service_id"] != "A00002" for s in report["services"]) or
            report["diversity"]["status"] != "combined"):
        raise ValueError("CS8 reduction or MSC differs from the archived control")
    outputs = {}
    for key, result in (("primary", report), ("diversity", report["diversity"])):
        outputs[key] = dict(crc_valid_units=result["crc_valid_assigned_units"],
                            complete_groups=result["unique_complete_counters"],
                            transport_slots=result["coverage"]["accepted_transport_slots"],
                            confirmed_direct_bits=result["direct_slots"]["confirmed_direct_bits"],
                            complete_clear_words=result["direct_slots"]["full_clear_words"])
    print(json.dumps(dict(service=report["services"][0]["service_id"], source_pair_range=[142272000,164160000],
                          source_rate_hz=912000, source_window_sha256=digest(args.window), even_sha256=digest(raw),
                          consumed_even_pairs=count, even_rate_hz=rate, offset_hz=report["channel_offset_hz"],
                          dream_sha256=digest(Path(report["dream"])), native_rows=report["native_rows"],
                          native_msc_bytes=primary_msc.stat().st_size, native_msc_sha256=digest(primary_msc),
                          archived_odd_msc_sha256=digest(archived), identical_to_published_odd_msc=same,
                          estimator_profiles=[p["profile"] for p in report["diversity"]["passes"]], **outputs),
                     indent=2))


if __name__ == "__main__":
    main()
