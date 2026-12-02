"""Score the sealed speech-envelope forecasts against held readings and two AM references."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from evaluate import load_module
from forecast import AC, FIELD, PANELS, ROOT, checked, read, sha, save
from score_mix import COHORT, readings
from voiced_score import estoi

SOURCES = ("kss", "fleurs", "nov28")
ARMS = ("baseline", "received", "rotated")
PROTOCOL = "d90be36903683164b943b210ee3b2df23757d69cd0acb158138011221f08e8ac"
BASELINES = "a7b11fa96d37e66ae49b1f429d2367e805752226fe75841517ff05c40cd53a8c"


def verified_waves(seal):
    """Read all complete signed waveforms and verify each pin before opening targets."""
    if set(seal["files"]) != set(SOURCES):
        raise ValueError("Expected the complete three-source forecast")
    prior = read(checked(HERE.parents[1] / "mix-seal.json", BASELINES))["files"]
    waves, levels = {}, {}
    for name in SOURCES:
        row = seal["files"][name]
        if set(row["arms"]) != set(ARMS[1:]):
            raise ValueError(f"Incomplete arms for {name}")
        metadata = {"baseline": row["baseline"], **row["arms"]}
        if metadata["baseline"]["sha256"] != prior[name]["arms"]["received"]["sha256"]:
            raise ValueError(f"Baseline differs from the frozen harmonic receiver at {name}")
        waves[name], levels[name] = {}, {}
        for arm in ARMS:
            meta = metadata[arm]
            rate, samples = wavfile.read(checked(ROOT / meta["path"], meta["sha256"]), mmap=True)
            if rate != 32000 or samples.dtype != np.int16 or samples.ndim != 1 or samples.size % 640:
                raise ValueError(f"Unexpected {name}/{arm} PCM or word clock")
            if arm == "baseline":
                silent = ~samples.reshape(-1, 640).any(axis=1)
            elif samples.shape != waves[name]["baseline"].shape:
                raise ValueError(f"Changed timeline at {name}/{arm}")
            waves[name][arm] = samples
            level = dict(samples=int(samples.size), words=int(samples.size // 640),
                         original_silent_words=int(silent.sum()),
                         filled_silent_words=int(samples.reshape(-1, 640)[silent].any(axis=1).sum()),
                         peak=max(-int(samples.min()), int(samples.max())),
                         rails=int(np.count_nonzero((samples == -32768) | (samples == 32767))))
            for metric in ("filled_silent_words", "peak", "rails"):
                if (arm != "baseline" or metric in meta) and meta[metric] != level[metric]:
                    raise ValueError(f"Forecast metadata differs from PCM at {name}/{arm}/{metric}")
            levels[name][arm] = level
    return waves, levels


def held_scores(name, waves):
    result = readings(name, waves)
    rows = list(result["estoi"].values())
    if len(rows) != COHORT[name][2]:
        raise ValueError(f"Changed reading count at {name}")
    result["median_estoi"] = {arm: float(np.median([r[arm] for r in rows])) for arm in ARMS}
    other = [r["received"] - r["rotated"] for r in rows]
    result["paired_median_vs_rotated"] = float(np.median(other))
    result["improved_vs_rotated"] = int(np.count_nonzero(np.array(other) > 0))
    result["cohort_sha256"] = COHORT[name][1]
    return result


def radio_scores(waves):
    sys.path.append(str(FIELD / "open-speech/python"))
    sideband = load_module("envelope_estimator_am_reference",
                           AC / "simulcast-validation/sideband-reference/listening/compare.py")
    lower = sideband.sidebands()["lower"]
    prior = read(ROOT / "examples/receiver-control/estimated-speech/waveform-scores.json")
    full, rate = sf.read(checked(FIELD / "simulcast-validation/comparison/6100.wav", prior["am_sha256"]))
    if rate != 12000 or len(full) != len(lower) or full.ndim != 1:
        raise ValueError("AM reference clocks differ")
    radio = {}
    for definition, reference in (("lower", lower), ("full", full)):
        panels = {}
        for start, end in PANELS:
            segment = slice(start * 32000, end * 32000)
            target = sideband.aligned(reference, start, segment.stop - segment.start)
            scores = {arm: estoi(target, wav[segment]) for arm, wav in waves.items()}
            panels[f"{start}-{end}"] = dict(seconds=end - start, estoi=scores,
                                            gain=scores["received"] - scores["baseline"],
                                            gain_vs_rotated=scores["received"] - scores["rotated"])
        primary = [panels[f"{a}-{b}"] for a, b in PANELS[:2]]
        secondary = [panels[f"{a}-{b}"] for a, b in PANELS[2:]]
        radio[definition] = dict(
            panels=panels, primary_mean_gain=float(np.mean([p["gain"] for p in primary])),
            primary_beats_both=all(p["gain"] > 0 and p["gain_vs_rotated"] > 0 for p in primary),
            secondary_seconds=sum(p["seconds"] for p in secondary),
            secondary_duration_weighted_gain=float(np.average([p["gain"] for p in secondary],
                                                               weights=[p["seconds"] for p in secondary])))
    sources = dict(full_am_sha256=prior["am_sha256"], lower_am_iq_sha256=sideband.am.IQ,
                   sideband_check_sha256=sideband.REFERENCE_PIN, clock_offset_12000=-63120-326*15/16,
                   reference_samples_per_output_sample=3/8)
    return radio, sources


def main():
    checked(HERE / "protocol.md", PROTOCOL)
    manifest = HERE / "forecasts.json"
    manifest_hash = sha(manifest)
    frozen = read(manifest)
    if frozen["protocol"] != PROTOCOL or frozen["prior"] != BASELINES:
        raise ValueError("Different registered forecast study")
    checked(HERE / "training.json", frozen["training"])
    checked(HERE / "weights.npz", frozen["weights"])
    waves, levels = verified_waves(frozen)
    cohorts = {name: held_scores(name, waves[name]) for name in ("kss", "fleurs")}
    radio, references = radio_scores(waves["nov28"])
    gates = dict(held_corpus_paired_median_gain=all(c["paired_median"] > 0 for c in cohorts.values()),
                 primary_each_beats_baseline_and_rotated=all(r["primary_beats_both"] for r in radio.values()),
                 primary_mean_gain=all(r["primary_mean_gain"] >= .005 for r in radio.values()),
                 secondary_duration_weighted_gain=all(r["secondary_duration_weighted_gain"] > 0 for r in radio.values()),
                 levels_and_native_gaps=all(levels[name][arm]["peak"] <= 31456
                                            and levels[name][arm]["rails"] == levels[name][arm]["filled_silent_words"] == 0
                                            for name in SOURCES for arm in ARMS[1:]))
    checked(manifest, manifest_hash)
    save(HERE / "results.json", dict(protocol_sha256=PROTOCOL, baseline_seal_sha256=BASELINES,
                                     forecasts_sha256=manifest_hash, scorer_sha256=sha(Path(__file__)),
                                     references=references, levels=levels, cohorts=cohorts, radio=radio,
                                     gates=gates, accepted=all(gates.values())))


if __name__ == "__main__":
    main()
