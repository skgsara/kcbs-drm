"""Evaluate the frozen waveform objective with the published receiver and PCM timeline."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
from itertools import product
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
STUDY = ACOUSTICS / "speech-donor-duration"
CHECK = ACOUSTICS / "low-band-categorical/waveforms.py"
spec = importlib.util.spec_from_file_location("checked_acoustic_evaluation", CHECK)
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)
sys.path.append(str(ACOUSTICS / "speech-bound-features"))
# Other historical receiver archives have modules named inputs.
spec = importlib.util.spec_from_file_location("evaluation_direct_words", ACOUSTICS / "speech-bound-features/inputs.py")
direct = importlib.util.module_from_spec(spec)
spec.loader.exec_module(direct)

duration = benchmark.duration
digest, read = benchmark.digest, benchmark.load_json
ARMS = ("baseline", "mse", "waveform", "shuffled")
CONTROLS = ("baseline", "mse", "shuffled")
ALIASES = {"baseline": "baseline", "additive": "mse", "joint": "waveform", "shuffle": "shuffled"}
OLD_SHA = "2568b14b66716d790ce0f06f98bf07e8b67a58d0b049baf346ad837638807b95"
PROTOCOL_SHA = "c9fef1de332c894f0967b99835179e93968acf0d84518bab42ecb338b6f3a035"


def verify_estimator(base, modes, weights, proposed, delta):
    # Recompute both held-out predictions using only the frozen prior and first received octet.
    offsets = np.arange(len(base))[:, None] + np.array([-2, 0, 2])[None, :]
    neighbors = base[np.clip(offsets, 0, len(base) - 1)].reshape(len(base), 96)
    inputs = np.ones((len(base), 129), dtype=np.float32)
    inputs[:, :96] = np.clip((neighbors - weights["mean"]) / weights["scale"], -6, 6)
    inputs[:, 96:128] = np.eye(32, dtype=np.float32)[modes >> 3]
    for arm in ("waveform", "mse"):
        correction = np.tanh(inputs @ weights[arm])
        np.testing.assert_array_equal(proposed[arm][:, :19], np.clip(base[:, :19] + correction, 0, 20))
        if arm == "waveform":
            np.testing.assert_array_equal(delta, correction)


def freeze_inputs(work, selected):
    """Verify training identities and receiver-only predictions before scoring target PCM."""
    outputs = {}
    for fold in sorted({r["calibration_fold"] for r in selected}):
        fit_file = work / "out" / f"fold-{fold}.json"
        fit = read(fit_file)
        rows = [r for r in selected if r["calibration_fold"] == fold]
        weight_file = work / "out" / f"weights-{fold}.npz"
        if (fit["fold"] != fold or tuple(fit["donors"]) != benchmark.DONORS
                or set(fit["predictions"]) != {r["source"] for r in rows}
                or fit["protocol_sha256"] != PROTOCOL_SHA
                or fit["updates_per_arm"] != 240 or fit["unique_blocks"] != 360
                or fit["weights_sha256"] != digest(weight_file)):
            raise ValueError(f"fold {fold} donor, prediction, protocol or weight registration changed")
        with np.load(weight_file, allow_pickle=False) as z:
            weights = {name: z[name] for name in ("waveform", "mse", "mean", "scale")}
        for row in rows:
            name, n = row["source"], row["frames"]
            pin = fit["predictions"][name]
            path = work / "out" / (name + ".npz")
            if digest(path) != pin["sha256"] or pin["frames"] != n:
                raise ValueError("incorrect output hash or row count for " + name)
            with np.load(path, allow_pickle=False) as z:
                bands = {k: z[k] for k in ARMS}
                delta = z["residual"]
            for values in bands.values():
                if values.shape != (n, 32) or values.dtype != np.float32 or not np.isfinite(values).all():
                    raise ValueError("invalid held-out spectrum for " + name)
            if (delta.shape != (n, 19) or delta.dtype != np.float32 or not np.isfinite(delta).all()
                    or np.max(np.abs(delta)) > 1):
                raise ValueError("invalid preclip correction for " + name)
            base = bands["baseline"]
            if benchmark.raw_hash(base) != row["arms"]["candidate"]["predicted_bands_sha256"]:
                raise ValueError("frozen prior baseline differs for " + name)
            for values in bands.values():
                np.testing.assert_array_equal(values[:, 19:], base[:, 19:])
            modes = direct.source_input(name)["words"][:, 0]
            verify_estimator(base, modes, weights, bands, delta)
            order = np.arange(n)
            rng = np.random.default_rng([20270114, 93, fold])
            for mode in np.unique(modes):
                ids = np.flatnonzero(modes == mode)
                order[ids] = rng.permutation(ids)
            np.testing.assert_array_equal(bands["waveform"][:, :19], np.clip(base[:, :19] + delta, 0, 20))
            np.testing.assert_array_equal(bands["shuffled"][:, :19], np.clip(base[:, :19] + delta[order], 0, 20))
            info = dict(fit_receipt_sha256=digest(fit_file), predictions_sha256=pin["sha256"],
                        raw_low_correction_sha256=benchmark.raw_hash(delta),
                        both_adapter_predictions_reproduced_from_direct_inputs=True,
                        shuffle_rows_reordered=int(np.count_nonzero(order != np.arange(n))))
            engine_inputs = {alias: bands[arm] for alias, arm in ALIASES.items()}
            outputs[name] = (engine_inputs, modes, info)
    return outputs


def evaluate(task):
    # This endpoint checks the original carrier, reference, level and whole baseline PCM hash.
    row = benchmark.evaluate(task)
    row["arms"] = {ALIASES[k]: v for k, v in row["arms"].items()}
    row["paired"] = {ALIASES[k]: v for k, v in row["paired"].items()}
    return row


def summary(rows):
    result = {}
    for population in ("a1", "seoul"):
        cohort = [r for r in rows if r["population"] == population]
        scores = {k: [r["arms"][k]["pcm16_estoi"] for r in cohort] for k in ARMS}
        gain = {k: [r["paired"][k]["whole_pcm16_estoi_gain"] for r in cohort] for k in CONTROLS}
        result[population] = dict(
            source_count=len(cohort),
            median_pcm16_estoi={k: float(np.median(v)) for k, v in scores.items()},
            median_paired_waveform_gain={k: float(np.median(v)) for k, v in gain.items()},
            positive_sources_vs={k: int(np.count_nonzero(np.asarray(v) > 0)) for k, v in gain.items()})
        if len(cohort) == 4:
            # Enumerate all 4^4 source-with-replacement draws. Four sources give coarse limits.
            draws = np.array(list(product(range(4), repeat=4)))
            intervals = {}
            for arm, paired in gain.items():
                estimates = np.median(np.asarray(paired)[draws], axis=1)
                intervals[arm] = np.quantile(estimates, [.025, .975]).tolist()
            result[population]["paired_median_95pct_resampling_four_sources"] = intervals
    checks = ("duration_exact", "raw_rms_within_6_db", "pcm_rms_within_6_db", "raw_below_one_percent")
    passes = {r["source"]: all(r["arms"]["waveform"][k] for k in checks) for r in rows}
    hyun = next(r for r in rows if r["source"] == direct.A1[0])
    seoul = result["seoul"]
    active_controls = ("baseline", "mse")
    gates = dict(
        hyun_gain_001_vs_both=all(hyun["paired"][k]["whole_pcm16_estoi_gain"] >= .01 for k in active_controls),
        seoul_median_gain_001_vs_both=all(seoul["median_paired_waveform_gain"][k] >= .01 for k in active_controls),
        seoul_at_least_three_improved=seoul["positive_sources_vs"]["baseline"] >= 3,
        korean_duration_level_clipping=all(passes[n] for n in (direct.A1[0], *direct.HELD_SEOUL)))
    result.update(per_source_guard=passes, korean_gates=gates, passes_korean_gate=all(gates.values()),
                  korean_reaches_060=hyun["arms"]["waveform"]["pcm16_estoi"] >= .60)
    if len(rows) == 8:
        result["a1_median_reaches_060"] = result["a1"]["median_pcm16_estoi"]["waveform"] >= .60
        result["all_eight_guard"] = all(passes.values())
    return result


def score(args):
    original = STUDY / "results.json"
    if digest(original) != OLD_SHA or digest(HERE / "protocol.md") != PROTOCOL_SHA:
        raise ValueError("unexpected strong model endpoint or study protocol")
    previous = read(original)
    if digest(STUDY / "score.py") != previous["scorer_sha256"]:
        raise ValueError("original assessment implementation changed")
    calibrated = duration.PRIOR / "calibrated-receipt.json"
    if (digest(calibrated) != previous["published_calibration_sha256"] or
            digest(args.carrier_model) != "872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30"):
        raise ValueError("unexpected calibration or carrier model")
    calibration = read(calibrated)
    gain_file = duration.PRIOR / "calibration.json"
    decoder = duration.ROOT / "work/evs_gcc_independent/EVS_dec"
    if (digest(gain_file) != calibration["calibration_sha256"] or
            digest(decoder) != "e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184"):
        raise ValueError("unexpected receiver gain or stock reference decoder")
    gains = read(gain_file)["folds"]
    selected = [r for r in previous["sources"] if not args.korean_only or r["calibration_fold"] == 0]
    predictions = freeze_inputs(args.work, selected)
    source_pins = {}
    for population in ("a1", "seoul"):
        path = duration.PRIOR / f"{population}-waveform.json"
        if digest(path) != calibration[population + "_endpoint_sha256"]:
            raise ValueError(population + " stock or carrier pins changed")
        source_pins[population] = read(path)["folds"]
    tasks = []
    for row in selected:
        name, fold, pop = row["source"], row["calibration_fold"], row["population"]
        ordinal = fold if pop == "a1" else direct.HELD_SEOUL.index(name)
        pin = source_pins[pop][ordinal]
        if pin.get("source", pin.get("speaker")) != name or gains[fold]["gain"] != row["gain"]:
            raise ValueError("unexpected source or gain for " + name)
        tasks.append((row, pin, ordinal, *predictions[name], args))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(evaluate, tasks))
    report = dict(sources=rows, summary=summary(rows), protocol_sha256=PROTOCOL_SHA,
                  scorer_sha256=digest(Path(__file__)), strong_endpoint_sha256=OLD_SHA,
                  application_of_frozen_renderer_sha256=digest(CHECK),
                  all_prediction_hashes_checked_before_references=len(rows),
                  chunk_uncertainty=previous["chunk_uncertainty"])
    duration.a1.write_json(args.output, report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--korean-only", action="store_true")
    p.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=3)
    p.add_argument("--original-work", type=Path, default=duration.CACHE / "intelligibility-training")
    p.add_argument("--iq-root", type=Path, default=duration.CACHE / "korean-word-wave")
    p.add_argument("--carrier-model", type=Path, default=duration.CACHE / "partial-speech-rf/model.npz")
    score(p.parse_args())
