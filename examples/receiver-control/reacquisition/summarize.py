"""Compare two reacquisition runs, baseline byte witnesses and the direct fields."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from check import checked_snapshot, compare

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def summarize(first, repeat, baseline):
    data = read(first / "result.json")
    if data != read(repeat / "result.json"):
        raise ValueError("native manifests, coverage or exported bytes differ across repeat")
    before = checked_snapshot(baseline / "diversity/transport", {})
    after = checked_snapshot(first / "combined/transport", {})
    reproduced = checked_snapshot(repeat / "combined/transport", {})
    checks = compare(before, after)
    again = compare(after, reproduced)
    if any(r["added"] or r["missing"] or r["different"] for r in again["byte_comparisons"].values()):
        raise ValueError("repeat content mismatch")
    new = set(after.packets) - set(before.packets)
    counts = Counter()
    for key in new:
        for path in after.witnesses[key]:
            name = Path(path).parent
            if name.parent != first:
                raise ValueError("an old pass is credited with a new packet")
            counts[name.name] += 1
    baseline_counts = data["assemblies"]["baseline"]
    final_counts = data["assemblies"]["combined"]
    summary = {}
    for stage, record in data["assemblies"].items():
        summary[stage] = {k:v for k,v in record.items() if k not in ("content_sha256", "acoustic_by_field")}
    acoustic_delta = {name:final_counts["acoustic_by_field"].get(name,0) - baseline_counts["acoustic_by_field"].get(name,0)
                      for name in sorted(set(final_counts["acoustic_by_field"]) | set(baseline_counts["acoustic_by_field"]))}
    check_hashes = {k:v for k,v in data.items() if k in ("iq_name","iq_sha256","source_sample_rate_hz","source_samples","baseline_msc_sha256")}
    windows = []
    for w in data["windows"]:
        start, profile = w["start_seconds"], w["profile"]
        windows.append(dict(profile=profile, mlc_iterations=w["mlc_iterations"],
                            original_sample_range=w["original_samples"], centered_sample_range=w["centered_samples"],
                            start_seconds=start, identity_accepted=w["identity_accepted"],
                            msc_sha256=w["msc_sha256"], signalling_sha256=w["signalling_sha256"],
                            additional_packet_witnesses=counts[f"{profile}-{start:03d}"]))
    return dict(**check_hashes, nominal_matches_original_primary=True,
                nominal_msc_sha256=data["nominal_control"]["msc_sha256"], nominal_signalling_sha256=data["nominal_control"]["signalling_sha256"],
                windows=windows, totals=summary, strict_wire_verification=checks, repeat_comparisons=again["byte_comparisons"],
                repeat_wire_witnesses_checked=reproduced.wire_checks, repeated_final_hashes=final_counts["content_sha256"],
                additional_observations_by_csv_column={k:v for k,v in acoustic_delta.items() if v})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", type=Path, help="contains first/ and repeat/, each with 3205/ and 6140/")
    p.add_argument("baselines", type=Path, help="contains {frequency}-diversity/ ordinary receiver runs")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    bands = {}
    for freq in ("3205","6140"):
        bands[freq] = summarize((args.runs/"first"/freq).resolve(), (args.runs/"repeat"/freq).resolve(),
                                (args.baselines/f"{freq}-diversity").resolve())
    receipt = dict(protocol_sha256=sha(HERE/"protocol.md"), dream_sha256=read(args.runs/"first/3205/result.json")["dream_sha256"],
                   source_hashes={n:sha(HERE/n) for n in ("run.py","check.py","summarize.py")}, recordings=bands)
    args.output.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
