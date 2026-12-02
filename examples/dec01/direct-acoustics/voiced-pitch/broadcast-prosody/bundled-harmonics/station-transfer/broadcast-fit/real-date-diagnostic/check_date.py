"""Verify whether the two November 29 waveforms have an independently accepted comparison clock."""
from pathlib import Path

from forecasts import HERE, PINS, PROTOCOL, digest, read, save

ROOT = next(p for p in HERE.parents if (p / ".git").is_dir())
TIMING = ROOT / "examples/receiver-control/programme-listening/nov29-common-clock"
RECEIPTS = {
    "results.json": "66e39f823ded7dc70e3017e236476f28a8600eff34b55de0665ed28a39ccbe22",
    "adjacent/results.json": "8d6a6939a89775cd6160d29e083c3fb1af6cd0db6baba2fb260c7f8a1521267f",
    "direct-energy/results.json": "004c868ac8e72907939312443773263613c590577eb83c3d0d82a651abfc5309",
}


def main():
    forecast = read(HERE / "forecasts.json", "0d412dfbc745f796dced565f0d30c0e6df16073981c47bf5c70cb0663e5b07d7")
    assert forecast["protocol"] == digest(HERE / "protocol.md") == PROTOCOL
    received = {k:read(TIMING / k, pin) for k,pin in RECEIPTS.items()}
    initial = received["results.json"]["sites"]["7l4iou"]
    first = forecast["cases"]["7l4iou"]
    assert (initial["projection_sha256"], initial["speech_sha256"]) == PINS["7l4iou"][:2]
    assert first["first"] == initial["native_origin"]
    assert not initial["training_pass"] and initial["qualified_cells"] == []
    assert not any(row["qualified"] for row in initial["windows"].values())
    adjacent = received["adjacent/results.json"]
    second = forecast["cases"]["7l4iou-part02"]
    assert adjacent["second_listener"] == second["receiver_report"]
    assert not any(row["eligible"] for row in adjacent["native_only_training_support"].values())
    assert adjacent["selected_training_start"] is None
    energy = received["direct-energy/results.json"]
    assert energy["origins"] == [first["first"],second["first"]]
    assert energy["passed_positive"] and not energy["agree_within_100ms"]
    assert energy["independent_clock_difference_s"] > .1
    save(HERE / "results.json", dict(protocol=PROTOCOL, recorded_forecasts=digest(HERE / "forecasts.json"),
        chronology="The field analyst sent the aggregate eligibility outcome during the frozen render. This evaluator opened the clock receipts only after the signed forecast was saved.",
        checker=digest(Path(__file__)), independent_receipts=RECEIPTS,
        first_mode_correlation=initial["training"]["score"], first_training_support=initial["training"]["used_bins"],
        second_training_panels=adjacent["native_only_training_support"], excitation_clock_disagreement_s=energy["independent_clock_difference_s"],
        qualified_cells={"7l4iou": [], "7l4iou-part02": []}, scored=0, eligible_field_recording_dates=0,
        status="no independently qualified speech interval", extended_stoi=None,
        am_waveform_opened_by_model_evaluator=False, receiver_promotion=False))


if __name__ == "__main__":
    main()
