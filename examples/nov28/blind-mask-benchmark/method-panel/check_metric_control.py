"""Check the evaluator's empirical and fixed 99.5% cutoffs on invented labels only.

The registered evaluator (SHA-256 2ed97232...955cb) let the uniform score of the one missing
prediction into its empirical 99.5% cut (200/200 bytes, 1,600/1,600 bits) and printed that empirical
8.00 bits per group as `bits_per_group_995` even in a frozen-threshold run, where the frozen JSON
reported 7.96. The patched evaluator treats a missing prediction as an abstention everywhere (never
called, counted as missing in every block), prints the frozen rows under "frozen" and oracle cuts only
under "empirical", and adds Clopper-Pearson bounds to every frozen row.
"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

EVALUATOR = Path(__file__).resolve().parents[4] / "scripts/eval_mask_predictions.py"
CUTOFF = 0.995
GROUPS = 200
PROVIDED = 199


def run_toy(directory, byte_cutoff=CUTOFF, bit_cutoff=CUTOFF):
    group_ids = np.array([f"toy-{i}" for i in range(GROUPS)])
    truth = np.full((GROUPS, 44), -1, dtype=np.int16)
    truth[:, 0] = 0  # One target byte in each group.
    truth_path = directory / "truth.npz"
    np.savez(truth_path, target=truth >= 0, truth=truth, group_id=group_ids,
             capture=np.full(GROUPS, "toy-capture"), split="toy", task="control")

    probabilities = np.zeros((PROVIDED, 256))
    probabilities[:, 0] = 1
    predictions_path = directory / "predictions.npz"
    np.savez(predictions_path, group=group_ids[:PROVIDED], role=np.zeros(PROVIDED, dtype=int),
             j=np.zeros(PROVIDED, dtype=int), probs=probabilities)

    # A deliberately specified threshold gives the frozen and empirical summaries distinct results.
    thresholds_path = directory / "toy-thresholds.json"
    thresholds_path.write_text(json.dumps({"metrics": {"method": {
        "bytes": {"at_precision": {str(CUTOFF): {"threshold": byte_cutoff}}},
        "bits": {"at_precision": {str(CUTOFF): {"threshold": bit_cutoff}}}}}}))
    report_path = directory / "report.json"
    completed = subprocess.run(
        [sys.executable, "-B", str(EVALUATOR), "--truth", str(truth_path), "--predictions", str(predictions_path),
         "--no-baselines", "--frozen-thresholds", str(thresholds_path), "--out", str(report_path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(report_path.read_text()), json.loads(completed.stdout)["summary"]["method"]


def main():
    with TemporaryDirectory() as tmp:
        report, summary = run_toy(Path(tmp))
    with TemporaryDirectory() as tmp:
        # Cutoffs low enough that the uniform abstention would pass them: it must still not be called.
        low_report, low_summary = run_toy(Path(tmp), byte_cutoff=0.0, bit_cutoff=0.5)

    predictions = report["predictions"]
    assert (predictions["provided"], predictions["missing"]) == (199, 1)
    metrics = report["metrics"]["method"]
    assert metrics["missing"] == 1 and metrics["per_role_j"]["r0j0"]["missing"] == 1
    assert metrics["per_capture"]["toy-capture"]["missing"] == 1
    empirical_bytes = metrics["bytes"]["at_precision"][str(CUTOFF)]
    empirical_bits = metrics["bits"]["at_precision"][str(CUTOFF)]
    nominal_bytes = next(row for row in metrics["bytes"]["coverage"] if row["threshold"] == CUTOFF)
    nominal_bits = metrics["bits"]["at_nominal_confidence"][str(CUTOFF)]
    frozen_bytes = metrics["bytes"]["frozen"][str(CUTOFF)]
    frozen_bits = metrics["bits"]["frozen"][str(CUTOFF)]

    assert (empirical_bytes["called"], empirical_bytes["precision"], empirical_bytes["threshold"]) == (199, 1.0, 1.0)
    assert (empirical_bits["called"], empirical_bits["precision"], empirical_bits["threshold"]) == (1592, 1.0, 1.0)
    assert (nominal_bytes["called"], nominal_bytes["accuracy"]) == (199, 1.0)
    assert (nominal_bits["called"], nominal_bits["precision"]) == (1592, 1.0)
    assert frozen_bytes["called"] == 199 and frozen_bits["called"] == 1592
    assert frozen_bits["bits_per_group"] == 7.96
    assert 0.98 < frozen_bytes["cp95_lower"] < 1.0 and frozen_bytes["cp95"][1] == 1.0
    assert "bits_per_group_995" not in summary                      # no unlabelled empirical count
    assert summary["frozen"][str(CUTOFF)]["bits"]["bits_per_group"] == 7.96
    assert summary["empirical"]["bits_per_group_995"] == 7.96 and summary["missing"] == 1

    low = low_report["metrics"]["method"]
    low_bytes, low_bits = low["bytes"]["frozen"][str(CUTOFF)], low["bits"]["frozen"][str(CUTOFF)]
    assert (low_bytes["called"], low_bytes["missing_excluded"]) == (199, 1)
    assert (low_bits["called"], low_bits["missing_excluded"]) == (1592, 8)
    assert low_summary["frozen"][str(CUTOFF)]["bits"]["bits_per_group"] == 7.96

    print("The toy has 199 certain correct byte predictions and 1 omitted byte across 200 groups.")
    print("The registered evaluator called 200/200 bytes and 1600/1600 bits at its empirical 99.5% cut and printed "
          "bits_per_group_995=8.00 next to a frozen 7.96.")
    print(f"At 99.5% empirical precision, {empirical_bytes['called']}/200 bytes, {empirical_bits['called']}/1600 bits called.")
    print(f"At 99.5% nominal confidence, {nominal_bytes['called']}/200 bytes, {nominal_bits['called']}/1600 bits called.")
    print(f"At the frozen cutoff of 0.995, {frozen_bytes['called']}/200 bytes, {frozen_bits['called']}/1600 bits called "
          f"(bytes CP95 lower {frozen_bytes['cp95_lower']}).")
    print(f"At frozen cutoffs of 0.0 (bytes) and 0.5 (bits), {low_bytes['called']} bytes and {low_bits['called']} bits are "
          f"called; the abstention ({low_bytes['missing_excluded']} byte, {low_bits['missing_excluded']} bits) is not.")
    print(f"The CLI prints frozen bits_per_group={summary['frozen'][str(CUTOFF)]['bits']['bits_per_group']:.2f} and, "
          f"labelled empirical, {summary['empirical']['bits_per_group_995']:.2f}.")


if __name__ == "__main__":
    main()
