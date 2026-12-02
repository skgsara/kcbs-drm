"""Replay sealed station-envelope estimates and score the held speech waveforms."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "estimator"
PRIOR_FORECASTS = "531f8e83381b1a6e88d0f11e0ae5dee2df5040730198e1fef9458a3687092c8e"
PRIOR_SCORES = "62887742b73d37c649bd9e253c80892218f8d41907b104c13f1b5796a27df4cd"
SCORER = "b202def451eaef0caec2f2fdc6b229a3fc56e867a2614173a80b58446c6213a7"
CONTROLS = ("rotated", "shuffled")
ARMS = ("received", *CONTROLS)


def scorer():
    source = PRIOR / "score.py"
    if sha256(source.read_bytes()).hexdigest() != SCORER:
        raise ValueError("Different held reference scorer")
    spec = spec_from_file_location("station_held_reference_scorer", source)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pcm_health(wave, silent):
    return dict(samples=int(wave.size), original_silent_words=int(silent.sum()),
                filled_silent_words=int(wave.reshape(-1, 640)[silent].any(axis=1).sum()),
                peak=max(-int(wave.min()), int(wave.max())),
                rails=int(np.count_nonzero((wave == -32768) | (wave == 32767))))


def load_forecasts(name, snapshot, prior, evaluator, render):
    item = prior["files"][name]["baseline"]
    path = evaluator.checked(evaluator.ROOT / item["path"], item["sha256"])
    rate, baseline = wavfile.read(path, mmap=True)
    if rate != 32000 or baseline.dtype != np.int16 or baseline.ndim != 1 or baseline.size % 640:
        raise ValueError(f"Invalid {name} baseline timeline")
    silent = ~baseline.reshape(-1, 640).any(axis=1)
    waves = {"baseline": baseline}
    levels = {"baseline": pcm_health(baseline, silent)}
    row = snapshot["files"][name]
    for source in ("baseline", "direct"):
        if row[source] != prior["files"][name][source]:
            raise ValueError(f"Changed held {name}/{source} source")
    for arm in ARMS:
        wave, report = render(name, arm)
        if wave.dtype != np.dtype("<i2") or wave.shape != baseline.shape:
            raise ValueError(f"Invalid {name}/{arm} waveform shape or type")
        pcm_hash = sha256(np.ascontiguousarray(wave).view(np.uint8)).hexdigest()
        if pcm_hash != row["arms"][arm]["pcm"]:
            raise ValueError(f"Different {name}/{arm} signed waveform")
        level = pcm_health(wave, silent)
        for metric in ("filled_silent_words", "peak", "rails"):
            if level[metric] != report[metric] or level[metric] != row["arms"][arm][metric]:
                raise ValueError(f"Different {name}/{arm}/{metric}")
        level["pcm"] = pcm_hash
        level["changed_samples"] = int(np.count_nonzero(wave != baseline))
        levels[arm] = level
        waves[arm] = wave
    return waves, levels


def cohort(evaluator, name, waves, previous):
    result = evaluator.held_scores(name, waves)
    rows = result["estoi"]
    old = previous["cohorts"][name]["estoi"]
    if set(old) != set(rows):
        raise ValueError(f"Different {name} held cases")
    for key, row in rows.items():
        np.testing.assert_allclose(row["baseline"], old[key]["baseline"], rtol=0, atol=1e-10)
    result["median_estoi"]["shuffled"] = float(np.median([r["shuffled"] for r in rows.values()]))
    shuffled = [r["received"] - r["shuffled"] for r in rows.values()]
    seoul = [r["received"] - old[key]["received"] for key, r in rows.items()]
    result["paired_median_vs_shuffled"] = float(np.median(shuffled))
    result["improved_vs_shuffled"] = int(np.count_nonzero(np.asarray(shuffled) > 0))
    result["paired_median_vs_seoul_estimator"] = float(np.median(seoul))
    return result


def broadcast(evaluator, waves, previous):
    result, reference = evaluator.radio_scores(waves)
    for sideband, scores in result.items():
        for key, row in scores["panels"].items():
            old = previous["radio"][sideband]["panels"][key]["estoi"]
            np.testing.assert_allclose(row["estoi"]["baseline"], old["baseline"], rtol=0, atol=1e-10)
            row["gain_vs_shuffled"] = row["estoi"]["received"] - row["estoi"]["shuffled"]
            row["gain_vs_seoul_estimator"] = row["estoi"]["received"] - old["received"]
        primary, secondary = ([scores["panels"][f"{a}-{b}"] for a, b in panels]
                              for panels in (evaluator.PANELS[:2], evaluator.PANELS[2:]))
        scores["primary_beats_shuffled"] = all(r["gain_vs_shuffled"] > 0 for r in primary)
        scores["primary_mean_gain_vs_seoul_estimator"] = float(np.mean(
            [r["gain_vs_seoul_estimator"] for r in primary]))
        scores["secondary_duration_weighted_gain_vs_shuffled"] = float(np.average(
            [r["gain_vs_shuffled"] for r in secondary], weights=[r["seconds"] for r in secondary]))
    return result, reference


def main():
    from freeze_station import render

    evaluator = scorer()
    seal = HERE / "held.json"
    seal_hash = evaluator.sha(seal)
    frozen = evaluator.read(seal)
    if frozen["earlier"] != PRIOR_FORECASTS or set(frozen["files"]) != {"kss", "fleurs", "nov28"}:
        raise ValueError("Different held sources or baseline forecast")
    for file, key in (("protocol.md", "protocol"), ("training.json", "training"),
                      ("weights.npz", "weights"), ("freeze_station.py", "code")):
        evaluator.checked(HERE / file, frozen[key])
    prior = evaluator.read(evaluator.checked(PRIOR / "forecasts.json", PRIOR_FORECASTS))
    previous = evaluator.read(evaluator.checked(PRIOR / "results.json", PRIOR_SCORES))
    cohorts, levels = {}, {}
    for name in ("nov28", "kss", "fleurs"):
        waves, levels[name] = load_forecasts(name, frozen, prior, evaluator, render)
        if name == "nov28":
            radio, references = broadcast(evaluator, waves, previous)
        else:
            cohorts[name] = cohort(evaluator, name, waves, previous)
        del waves
    evaluation_gates = dict(
        primary_beats_baseline_and_both_controls=all(
            side["primary_beats_both"] and side["primary_beats_shuffled"] for side in radio.values()),
        primary_mean_gain_at_least_005=all(side["primary_mean_gain"] >= .005 for side in radio.values()),
        secondary_weighted_gain_positive=all(
            side["secondary_duration_weighted_gain"] > 0 for side in radio.values()),
        held_readings_positive_paired_medians=all(c["paired_median"] > 0 for c in cohorts.values()),
        preserves_gaps_and_headroom=all(
            v["filled_silent_words"] == v["rails"] == 0 and v["peak"] <= 31456
            for name in levels for arm, v in levels[name].items() if arm != "baseline"),
    )
    evaluator.checked(seal, seal_hash)
    evaluator.save(HERE / "results.json", dict(
        forecasts=seal_hash, scorer=evaluator.sha(Path(__file__)), prior_scorer=SCORER,
        prior_forecasts=PRIOR_FORECASTS, prior_scores=PRIOR_SCORES,
        references=references, levels=levels, radio=radio, cohorts=cohorts,
        held_iq_and_studio_gates=evaluation_gates))


if __name__ == "__main__":
    main()
