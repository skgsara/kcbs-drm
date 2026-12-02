"""Reproduce previous eight raw waveforms and evaluate their fixed donor-calibrated gains."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import importlib.util
from io import BytesIO
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("old_waveform_endpoint", HERE.parent / "score.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
duration = previous.duration
digest, read = previous.digest, previous.read
WORK = duration.CACHE / "waveform-speech-objective/level-calibration"
REGISTRATION = "23eaf19250727ffe9d62965a1e33cb89d80b4cf07eb40b53688f43720e7b720e"
ENDPOINT = "2d324530c0aacdb0234c93f3e89ae27e46f2d35d9fc55979226f60ec488b48a0"


def pcm_at_gain(unscaled, gain):
    return np.clip(np.rint(unscaled * gain), -32767, 32767).astype("<i2")


def raw_hash(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def original_references():
    old = read(duration.PRIOR / "calibrated-receipt.json")
    pins = {}
    for pop in ("a1", "seoul"):
        path = duration.PRIOR / (pop + "-waveform.json")
        if digest(path) != old[pop + "_endpoint_sha256"]:
            raise ValueError(pop + " reference registration changed")
        pins[pop] = read(path)["folds"]
    return pins


def prepare_one(task):
    args, row, pin, bands = task
    name, fold = row["source"], row["calibration_fold"]
    with threadpool_limits(limits=1):
        _, carrier, eligible, _, meta = duration.conditions(row, fold, pin, args)
        if row["carrier_sha256"] != meta["carrier_sha256"]:
            raise ValueError("unexpected carrier for " + name)
        arrays = {}
        for arm in ("waveform", "shuffled"):
            wave = duration.a1.fusion.synthesize(bands[arm], carrier, eligible, fold)[0]["normalized"]
            original = row["arms"][arm]
            if (duration.a1.causal.wave_hash(wave) != original["unscaled_waveform_sha256"]
                    or raw_hash(pcm_at_gain(wave, row["gain"])) != original["pcm_s16le_sha256"]):
                raise ValueError("original raw or PCM16 waveform mismatch for " + name + "/" + arm)
            arrays[arm] = wave
        archive = args.work / "old-waves" / (name + ".npz")
        np.savez(archive, **arrays)
    print("Reproduced original waveform and timing control:", name, flush=True)
    return name, dict(file=archive.name, sha256=digest(archive), sample_count=len(arrays["waveform"]),
                      raw_hash={arm: duration.a1.causal.wave_hash(v) for arm, v in arrays.items()},
                      original_gain=row["gain"], original_candidate_and_shuffle_pcm_reproduced=True)


def prepare(args, old):
    pins = original_references()
    # The previous scorer additionally replays the predictions from direct inputs and both learned matrices.
    base_file = previous.STUDY / "results.json"
    if digest(base_file) != old["strong_endpoint_sha256"]:
        raise ValueError("strong baseline endpoint changed")
    raw = previous.freeze_inputs(args.work.parent, read(base_file)["sources"])
    folder = args.work / "old-waves"
    folder.mkdir(parents=True, exist_ok=True)
    tasks = []
    for row in old["sources"]:
        name, fold, pop = row["source"], row["calibration_fold"], row["population"]
        i = fold if pop == "a1" else previous.direct.HELD_SEOUL.index(name)
        bands = {previous.ALIASES[k]: v for k, v in raw[name][0].items()}
        tasks.append((args, row, pins[pop][i], bands))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        records = dict(pool.map(prepare_one, tasks))
    duration.a1.write_json(folder / "manifest.json", dict(previous_sha256=ENDPOINT,
                           protocol_sha256=REGISTRATION, sources=records))


def delivered_metrics(wave, gain, target, seed):
    scaled = wave * gain
    integer = pcm_at_gain(wave, gain)
    floating = duration.level.metrics(scaled, target, seed)
    pcm = duration.level.metrics(integer, target, seed)
    buffer = BytesIO()
    wavfile.write(buffer, 32000, integer)
    return dict(pcm16_estoi=pcm["estoi"], calibrated_float_estoi=floating["estoi"],
                pcm_sample_count=len(integer), pcm_s16le_sha256=raw_hash(integer),
                wav_sha256=sha256(buffer.getvalue()).hexdigest(), unscaled_waveform_sha256=duration.a1.causal.wave_hash(wave),
                duration_seconds=len(integer) / 32000, duration_exact=len(integer) == len(target),
                raw_rms_difference_db=floating["rms_difference_db"], raw_rms_within_6_db=floating["rms_within_6_db"],
                raw_rms_full_scale=floating["rms_full_scale"], raw_peak_full_scale=floating["peak_full_scale"],
                raw_above_full_scale=floating["above_full_scale"], raw_fraction_above_full_scale=floating["fraction_above_full_scale"],
                raw_below_one_percent=floating["less_than_one_percent_above_full_scale"],
                pcm_rms_difference_db=pcm["rms_difference_db"], pcm_rms_within_6_db=pcm["rms_within_6_db"],
                pcm_rms_full_scale=pcm["rms_full_scale"], stock_rms_full_scale=pcm["reference_rms_full_scale"],
                pcm_saturated_samples=int(np.count_nonzero(np.abs(np.rint(scaled)) > 32767)),
                five_second_estoi=duration.chunk_scores(target, integer, seed))


def score_one(task):
    args, row, pin, gain, expected, ordinal = task
    name, fold, pop = row["source"], row["calibration_fold"], row["population"]
    seed = 20261206 + fold if pop == "a1" else 20261202 + ordinal
    archive = args.work / "old-waves" / expected["file"]
    if digest(archive) != expected["sha256"]:
        raise ValueError("precomputed raw waves changed for " + name)
    with np.load(archive, allow_pickle=False) as f:
        waves = {arm: f[arm] for arm in ("waveform", "shuffled")}
    if pop == "a1":
        path = duration.a1.fusion.CACHE / name / "clean.pcm"
        if digest(path) != pin["stock_pcm_sha256"]:
            raise ValueError("registered A1 stock endpoint changed")
        target = np.fromfile(path, "<i2")
    else:
        target = duration.level.stock_seoul_pcm(name, pin)
    if raw_hash(target) != row["scored_stock_pcm_sha256"]:
        raise ValueError("stock PCM hash changed for " + name)
    arms = {arm: row["arms"][arm] for arm in ("baseline", "mse")}
    with threadpool_limits(limits=1):
        for arm, core in waves.items():
            arms[arm] = delivered_metrics(core, gain, target, seed)
            old_float = duration.level.metrics(core * row["gain"], target, seed)["estoi"]
            delta = arms[arm]["calibrated_float_estoi"] - old_float
            if abs(delta) > 1e-10:
                raise ValueError("float eSTOI changed under a positive scalar")
            arms[arm].update(previous_gain_float_estoi=old_float, float_score_change=delta,
                             previous_gain_pcm16_estoi=row["arms"][arm]["pcm16_estoi"],
                             gain_change_pcm16_estoi=arms[arm]["pcm16_estoi"] - row["arms"][arm]["pcm16_estoi"])
    mapping = {"candidate": "waveform", "prior": "baseline", "matched": "mse", "shuffled": "shuffled"}
    paired = duration.paired_chunks({k: arms[v] for k, v in mapping.items()}, fold)
    print(name, "PCM16 eSTOI", round(arms["waveform"]["pcm16_estoi"], 6),
          "RMS dB from stock", round(arms["waveform"]["raw_rms_difference_db"], 3), flush=True)
    return dict(source=name, population=pop, calibration_fold=fold, gain=gain,
                previous_gain=row["gain"], registered_stock_pcm_sha256=row["scored_stock_pcm_sha256"],
                arms=arms, paired={mapping[k]: v for k, v in paired.items()})


def score(args, old):
    priors = original_references()
    calibration = read(args.calibration)
    if calibration["protocol_sha256"] != REGISTRATION or [r["fold"] for r in calibration["folds"]] != list(range(4)):
        raise ValueError("unexpected gain registration or fold coverage")
    for fit in calibration["folds"]:
        donors = fit["donors"]
        if tuple(r["name"] for r in donors) != previous.benchmark.DONORS:
            raise ValueError("unexpected calibration donor cohort")
        for row in donors:
            if (row["samples"] != 36 * 32000 or row["calibration_frames"] != [10200, 12000]
                    or row["ratio"] != row["stock_rms"] / row["rendered_rms"]):
                raise ValueError("calibration interval or per-donor RMS ratio differs")
        independently_sorted = sorted(np.log(row["ratio"]) for row in donors)
        computed = float(np.exp(.5 * (independently_sorted[5] + independently_sorted[6])))
        if computed != fit["gain"]:
            raise ValueError("published gain differs from the median of twelve log ratios")
    gains = {r["fold"]: r["gain"] for r in calibration["folds"]}
    if not all(np.isfinite(v) and v > 0 for v in gains.values()):
        raise ValueError("invalid gain")
    file = args.work / "old-waves/manifest.json"
    manifest = read(file)
    if (manifest["protocol_sha256"] != REGISTRATION or manifest["previous_sha256"] != ENDPOINT
            or set(manifest["sources"]) != {r["source"] for r in old["sources"]}):
        raise ValueError("unexpected previous waveform reproduction")
    tasks = []
    for row in old["sources"]:
        name, fold, pop = row["source"], row["calibration_fold"], row["population"]
        i = fold if pop == "a1" else previous.direct.HELD_SEOUL.index(name)
        tasks.append((args, row, priors[pop][i], gains[fold], manifest["sources"][name], i))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(score_one, tasks))
    result = dict(sources=rows, summary=previous.summary(rows), protocol_sha256=REGISTRATION,
                  old_results_sha256=ENDPOINT, source_manifest_sha256=digest(file),
                  calibration_sha256=digest(args.calibration), scorer_sha256=digest(Path(__file__)))
    duration.a1.write_json(args.output, result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "score"))
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--calibration", type=Path, default=HERE / "calibration.json")
    p.add_argument("--output", type=Path, default=HERE / "old-eight.json")
    p.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    p.add_argument("--original-work", type=Path, default=duration.CACHE / "intelligibility-training")
    p.add_argument("--iq-root", type=Path, default=duration.CACHE / "korean-word-wave")
    p.add_argument("--carrier-model", type=Path, default=duration.CACHE / "partial-speech-rf/model.npz")
    args = p.parse_args()
    endpoint = HERE.parent / "results.json"
    if digest(endpoint) != ENDPOINT or digest(HERE / "protocol.md") != REGISTRATION:
        raise ValueError("old endpoint or follow-up protocol differs")
    old = read(endpoint)
    if args.action == "prepare":
        prepare(args, old)
    else:
        score(args, old)
