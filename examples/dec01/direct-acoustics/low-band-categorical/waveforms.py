"""Evaluate frozen low-band spectra with the registered carrier and PCM16 endpoint."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
DURATION = HERE.parent / "speech-donor-duration"
OLD = DURATION / "results.json"
OLD_SHA = "2568b14b66716d790ce0f06f98bf07e8b67a58d0b049baf346ad837638807b95"
PROTOCOL_SHA = "1bc93a92a1132665d9c4e1eb7db7691ea3212329f7b2fe66c7dddff2001e0880"
SPEC = importlib.util.spec_from_file_location("duration_waveform_endpoint", DURATION / "score.py")
duration = importlib.util.module_from_spec(SPEC)
allowed_cpus = os.sched_getaffinity(0) if hasattr(os, "sched_getaffinity") else None
SPEC.loader.exec_module(duration)
if allowed_cpus is not None:
    os.sched_setaffinity(0, allowed_cpus)

ARMS = ("baseline", "additive", "joint", "shuffle")
CONTROLS = ("baseline", "additive", "shuffle")
DONORS = ("s01", "s06", "s07", "s12", "s16", "s17", "s21", "s22", "s26", "s31", "s32", "s37")
digest = duration.seoul.digest
load_json = duration.a1.load


def raw_hash(array):
    return sha256(array.tobytes(order="C")).hexdigest()


def freeze_inputs(work, sources):
    """Validate and load all eight archives before any scorer or reference reader runs."""
    predictions = {}
    for fold in range(4):
        fit_file = work / "out" / f"fit-{fold}.json"
        meta = load_json(fit_file)
        fold_sources = {source["source"]: source for source in sources if source["calibration_fold"] == fold}
        if (meta["fold"] != fold or meta["protocol_sha256"] != PROTOCOL_SHA
                or set(meta["predictions"]) != set(fold_sources)
                or sorted(meta["donor_ids"]) != sorted(DONORS)):
            raise ValueError(f"Unexpected sources or donors for fold {fold}")
        for name, pin in meta["predictions"].items():
            source = fold_sources[name]
            path = work / "out" / (name + ".npz")
            if digest(path) != pin["sha256"] or pin["frames"] != source["frames"]:
                raise ValueError("Prediction digest or frame count mismatch for " + name)
            with np.load(path, allow_pickle=False) as archive:
                if set(archive.files) not in (set(ARMS), set(ARMS) | {"modes"}):
                    raise ValueError("Unexpected prediction fields for " + name)
                bands = {arm: archive[arm] for arm in ARMS}
                modes = archive["modes"] if "modes" in archive else None
            for arm, value in bands.items():
                if value.shape != (source["frames"], 32) or value.dtype != np.float32 or not np.isfinite(value).all():
                    raise ValueError(f"Invalid bands for {name}/{arm}")
                if not np.array_equal(value[:, 19:].view(np.uint32), bands["baseline"][:, 19:].view(np.uint32)):
                    raise ValueError(f"High 13 bands changed for {name}/{arm}")
            if raw_hash(bands["baseline"]) != source["arms"]["candidate"]["predicted_bands_sha256"]:
                raise ValueError("Strong baseline spectra differ from duration study for " + name)
            data = dict(fit_receipt_sha256=digest(fit_file), predictions_sha256=pin["sha256"],
                        high_13_bands_sha256=raw_hash(bands["baseline"][:, 19:]))
            predictions[name] = (bands, modes, data)
    if len(predictions) != 8:
        raise ValueError("Expected eight distinct prediction archives")
    return predictions


def evaluate(task):
    source, pin, ordinal, bands, reported_modes, receipt, args = task
    name = source["source"]
    fold = source["calibration_fold"]
    seed = 20261206 + fold if source["population"] == "a1" else 20261202 + ordinal
    with threadpool_limits(limits=1):
        _, carrier, eligible, modes, info = duration.conditions(source, fold, pin, args)
        if (info["carrier_sha256"] != source["carrier_sha256"]
                or int(eligible.sum()) != source["carrier_eligible_frames"]):
            raise ValueError("Original carrier differs for " + name)
        if reported_modes is not None:
            np.testing.assert_array_equal(reported_modes, modes)
        renders = {arm: duration.render(values, carrier, eligible, fold, source["gain"])
                   for arm, values in bands.items()}
        expected = source["arms"]["candidate"]
        if renders["baseline"][1]["pcm_s16le_sha256"] != expected["pcm_s16le_sha256"]:
            raise ValueError("Baseline PCM16 playback differs for " + name)
        if source["population"] == "a1":
            pcm_file = duration.a1.fusion.CACHE / name / "clean.pcm"
            if digest(pcm_file) != pin["stock_pcm_sha256"]:
                raise ValueError("Unexpected A1 reference for " + name)
            ref = np.fromfile(pcm_file, "<i2")
        else:
            ref = duration.level.stock_seoul_pcm(name, pin)
        if raw_hash(ref) != source["scored_stock_pcm_sha256"]:
            raise ValueError("Scored reference differs for " + name)
        records = {}
        for arm, (pcm, record) in renders.items():
            score = duration.level.metrics(pcm, ref, seed)
            raw_difference = float(20 * np.log10(record["raw_rms_full_scale"] / score["reference_rms_full_scale"]))
            record.update(pcm16_estoi=score["estoi"], pcm_sample_count=len(pcm),
                          duration_seconds=len(pcm) / 32000, duration_exact=len(pcm) == len(ref),
                          stock_rms_full_scale=score["reference_rms_full_scale"], pcm_rms_full_scale=score["rms_full_scale"],
                          pcm_rms_difference_db=score["rms_difference_db"], pcm_rms_within_6_db=score["rms_within_6_db"],
                          raw_rms_difference_db=raw_difference, raw_rms_within_6_db=abs(raw_difference) <= 6,
                          five_second_estoi=duration.chunk_scores(ref, pcm, seed))
            records[arm] = record
        if records["baseline"]["pcm16_estoi"] != expected["pcm16_estoi"]:
            raise ValueError("Baseline whole-waveform eSTOI differs for " + name)
        # Reuse the registered common-block bootstrap by mapping the four treatment names.
        aliases = dict(candidate="joint", prior="baseline", matched="additive", shuffled="shuffle")
        prior_pairs = duration.paired_chunks({old: records[new] for old, new in aliases.items()}, fold)
        paired = {aliases[key]: value for key, value in prior_pairs.items()}
        for data in paired.values():
            data["unscorable_complete_chunks"] = data["total_complete_chunks"] - data["valid_chunk_count"]
    info.update(source=name, population=source["population"], arms=records, paired=paired,
                strong_baseline_reproduced_exactly=True, scored_stock_pcm_sha256=raw_hash(ref),
                incomplete_tail_seconds=(len(ref) % duration.BLOCK_SAMPLES) / 32000, **receipt)
    print(name, {arm: round(row["pcm16_estoi"], 7) for arm, row in records.items()}, flush=True)
    return info


def summary(rows):
    result = {}
    for population in ("a1", "seoul"):
        group = [r for r in rows if r["population"] == population]
        if len(group) != 4:
            raise ValueError("Incomplete population " + population)
        gains = {arm: [r["paired"][arm]["whole_pcm16_estoi_gain"] for r in group] for arm in CONTROLS}
        result[population] = dict(median_pcm16_estoi={arm: float(np.median([r["arms"][arm]["pcm16_estoi"] for r in group]))
                                                      for arm in ARMS},
                                  joint_median_paired_gain={arm: float(np.median(v)) for arm, v in gains.items()},
                                  joint_positive_sources={arm: int(np.count_nonzero(np.asarray(v) > 0))
                                                          for arm, v in gains.items()})
    result["joint_coverage_level_clipping"] = {r["source"]: all(r["arms"]["joint"][k] for k in
        ("duration_exact", "pcm_rms_within_6_db", "raw_rms_within_6_db", "raw_below_one_percent")) for r in rows}
    hyun = next(row for row in rows if row["source"] == "librivox-ko-hyun-01")
    gates = dict(hyun_paired_gain_0005=hyun["paired"]["baseline"]["whole_pcm16_estoi_gain"] >= .005,
                 all_eight_guard_checks=all(result["joint_coverage_level_clipping"].values()))
    for pop in ("a1", "seoul"):
        gain = result[pop]["joint_median_paired_gain"]
        gates[pop + "_median_gain_0005_vs_baseline"] = gain["baseline"] >= .005
        gates[pop + "_three_improve_vs_baseline"] = result[pop]["joint_positive_sources"]["baseline"] >= 3
        for arm in ("additive", "shuffle"):
            gates[pop + "_median_gain_0002_vs_" + arm] = gain[arm] >= .002
    result.update(gates=gates, meets_material_improvement=all(gates.values()),
                  hyun_reaches_060=hyun["arms"]["joint"]["pcm16_estoi"] >= .60,
                  a1_median_reaches_060=result["a1"]["median_pcm16_estoi"]["joint"] >= .60)
    return result


def run(args):
    if digest(OLD) != OLD_SHA or digest(HERE / "protocol.md") != PROTOCOL_SHA:
        raise ValueError("Unexpected duration endpoint or low-band protocol")
    previous = load_json(OLD)
    if digest(DURATION / "score.py") != previous["scorer_sha256"]:
        raise ValueError("Duration endpoint implementation changed")
    sources = previous["sources"]
    predictions = freeze_inputs(args.work, sources)
    calibrated = duration.PRIOR / "calibrated-receipt.json"
    if digest(calibrated) != previous["published_calibration_sha256"]:
        raise ValueError("Original calibration receipt changed")
    calibration = load_json(calibrated)
    def read_pin(file, key):
        path = duration.PRIOR / file
        if digest(path) != calibration[key]:
            raise ValueError("Unexpected original source receipt " + file)
        return load_json(path)["folds"]
    a1 = read_pin("a1-waveform.json", "a1_endpoint_sha256")
    seoul = read_pin("seoul-waveform.json", "seoul_endpoint_sha256")
    gains = read_pin("calibration.json", "calibration_sha256")
    decoder = duration.ROOT / "work/evs_gcc_independent/EVS_dec"
    if (digest(args.carrier_model) != "872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30"
            or digest(decoder) != "e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184"):
        raise ValueError("Unexpected English carrier model or stock decoder")
    tasks = []
    for source in sources:
        name, fold = source["source"], source["calibration_fold"]
        ordinal = fold if source["population"] == "a1" else duration.seoul.SPEAKERS.index(name)
        pin = (a1 if source["population"] == "a1" else seoul)[ordinal]
        if pin.get("source", pin.get("speaker")) != name or gains[fold]["gain"] != source["gain"]:
            raise ValueError("Unexpected source order or gain")
        tasks.append((source, pin, ordinal, *predictions[name], args))
    if args.workers == 1:
        rows = [evaluate(task) for task in tasks]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            rows = list(pool.map(evaluate, tasks))
    report = dict(sources=rows, summary=summary(rows), scorer_sha256=digest(Path(__file__)),
                  protocol_sha256=digest(HERE / "protocol.md"), registered_duration_results_sha256=OLD_SHA,
                  registered_duration_scorer_sha256=previous["scorer_sha256"],
                  chunk_uncertainty=previous["chunk_uncertainty"], verified_prediction_archives_before_scoring=8)
    duration.a1.write_json(args.output, report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    p.add_argument("--original-work", type=Path, default=duration.CACHE / "intelligibility-training")
    p.add_argument("--iq-root", type=Path, default=duration.CACHE / "korean-word-wave")
    p.add_argument("--carrier-model", type=Path, default=duration.CACHE / "partial-speech-rf/model.npz")
    run(p.parse_args())
