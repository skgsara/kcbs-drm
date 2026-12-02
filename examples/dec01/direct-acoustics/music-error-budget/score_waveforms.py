"""Verify source-disjoint forecasts and evaluate them on the fixed music clocks."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "music-waveform-training"
spec = importlib.util.spec_from_file_location("music_waveform_endpoint", OLD / "score_music.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
OLD_SHA = "6bb042653973148e61779f52faa66c53610af3f55375173b5056a7c30b30258b"
REGISTRATION = "0d6e1cc4f202482687e21b5430e7c4b20963eda68580f7d3a9970a294b8a7a90"
ESTIMATOR_PROTOCOL = "4ada89b6b27dbaddac2aea207382426112a0da0f91200095a7ff2a18320a9725"
WORK = old.prior.model.ROOT / "work/dec02-spectrum"
ARMS = ("coarse", "candidate", "shuffle")
digest = old.prior.digest


def freeze(args, benchmark):
    manifest_file = args.estimator / "manifest.json"
    manifest = old.load(manifest_file)
    if (set(manifest["sources"]) != set((*old.SOURCES, *old.CHANNELS))
            or manifest["protocol_sha256"] != ESTIMATOR_PROTOCOL or manifest["code_sha256"] != digest(HERE / "estimator.py")
            or manifest["previous_quality_sha256"] != OLD_SHA):
        raise ValueError("wrong estimator cohort")
    predictions = {}
    for name, pin in manifest["sources"].items():
        path = args.estimator / pin["file"]
        expected_donors = set(old.SOURCES) - {name}
        fold = 3 if name in old.CHANNELS else old.SOURCES.index(name)
        if (set(pin["donors"]) != expected_donors or pin["sha256"] != digest(path) or pin["fold"] != fold
                or pin["weights_sha256"] != digest(args.estimator / f"weights-{fold}.npz")):
            raise ValueError("wrong source-disjoint fit or estimate hash for " + name)
        original, coords, selected, meta = old.render(args.original, name, args.iq, args.original / "models")
        baseline = original["candidate"]
        old_group = "receivers" if name in old.CHANNELS else "folds"
        base_pin = benchmark[old_group][name]["arms"]["candidate"]
        if old.array_hash(baseline["samples"][selected]) != base_pin["in_memory_waveform_sha256"]:
            raise ValueError("earlier delivered waveform differs for " + name)
        arms = {"old": baseline}
        with np.load(path, allow_pickle=False) as z:
            np.testing.assert_array_equal(z["coordinates"], coords)
            for arm in ARMS:
                samples = z[arm]
                if samples.shape != (len(coords), old.HOP) or samples.dtype != np.dtype("<i2"):
                    raise ValueError("incomplete signed PCM waveform " + name + "/" + arm)
                if old.array_hash(samples[selected]) != pin["signed_scored_pcm_sha256"][arm]:
                    raise ValueError("sealed signed PCM digest differs for " + name + "/" + arm)
                rms, peak = float(z[arm + "_raw_rms"].item()), float(z[arm + "_raw_peak"].item())
                clipped = int(z[arm + "_clip_count"].item())
                if not (0 < rms <= peak and np.isfinite(peak) and 0 <= clipped <= samples[selected].size):
                    raise ValueError("invalid raw level for " + name + "/" + arm)
                arms[arm] = dict(samples=samples, band_hash=None, float_rms=rms,
                                 peak_full_scale=peak, clipping_samples=clipped)
        meta.update(new_estimator_sha256=pin["sha256"], new_estimator_weight_sha256=pin["weights_sha256"],
                    new_estimator_donors=sorted(expected_donors), old_baseline_sha256=base_pin["in_memory_waveform_sha256"],
                    detail_sha256=pin["scored_fine_ln_amplitude_sha256"])
        predictions[name] = (coords, selected, arms, meta)
    return predictions, digest(manifest_file)


def shifted_distance(samples, reference):
    # Compare only 20 ms windows which lie completely inside both selected passages.
    a = samples.ravel()[old.HOP // 2: -old.HOP // 2].reshape(-1, old.HOP)
    b = reference.ravel()[old.HOP // 2: -old.HOP // 2].reshape(-1, old.HOP)
    return old.history.lsd(a, b)


def compare(item, target, ref_ids, expected):
    coords, selected, arms, meta = item
    # The existing general scorer reserves the name "candidate" for a different four-way comparison.
    labels = {"old": "old", "coarse": "coarse", "candidate": "fine", "shuffle": "shuffle"}
    incoming = {labels[k]: v for k, v in arms.items()}
    result = old.compare(incoming, coords, selected, target, ref_ids, meta, expected["stock_lsd_low_erasure_curve_db"])
    if result["arms"]["old"] != expected["arms"]["candidate"]:
        raise ValueError("published music waveform endpoint failed to reproduce")
    reference = target[ref_ids]
    active = np.sum(reference.astype(np.float32) ** 2, axis=1) > old.HOP * (32768 * 10 ** (-60 / 20)) ** 2
    blocks = np.arange(len(selected)) // 50
    count = int(blocks[-1]) + 1
    counts = np.bincount(blocks[active], minlength=count)
    draws = np.random.default_rng([20261231, 73, count]).integers(0, count, size=(10000, count))
    denom = counts[draws].sum(axis=1)
    if np.any(np.diff(coords[selected]) != 1) or np.any(denom == 0):
        raise ValueError("invalid time-block bootstrap")
    losses = {}
    for arm, bundle in incoming.items():
        samples = bundle["samples"][selected]
        losses[arm] = old.frequency_errors(samples, reference, old.HOP, False).astype(float)
        shifted, usable = shifted_distance(samples, reference)
        result["arms"][arm].update(half_hop_shifted_lsd_db=shifted, half_hop_shifted_active_frames=usable)
        if arm != "old":
            result["arms"][arm].pop("predicted_log_bands_sha256")
    fine = result["arms"]["fine"]
    paired = {}
    for control in ("old", "coarse", "shuffle"):
        r = result["arms"][control]
        delta = losses[control] - losses["fine"]
        sums = np.bincount(blocks[active], weights=delta[active], minlength=count)
        distribution = sums[draws].sum(axis=1) / denom
        paired[control] = dict(reduction_lsd_db=r["low_band_lsd_db"] - fine["low_band_lsd_db"],
                               block_95pct_db=np.quantile(distribution, [.025, .975]).tolist(),
                               reduction_centered_40ms_shape_db=r["shape_40ms_low_band_db"] - fine["shape_40ms_low_band_db"],
                               reduction_half_hop_lsd_db=r["half_hop_shifted_lsd_db"] - fine["half_hop_shifted_lsd_db"])
    result.update(paired=paired, block_frames=50, nonoverlapping_blocks=count, bootstrap_draws=10000)
    return result


def evaluate(args):
    result_file = OLD / "result.json"
    if (digest(result_file) != OLD_SHA or digest(HERE / "scoring-protocol.md") != REGISTRATION
            or digest(HERE / "estimator-protocol.md") != ESTIMATOR_PROTOCOL):
        raise ValueError("unexpected old endpoint or new test registration")
    benchmark = old.load(result_file)
    predictions, manifest_hash = freeze(args, benchmark)
    held = {}
    for name in old.SOURCES:
        expected = benchmark["folds"][name]
        pcm = np.load(args.original / "input/pcm" / (name + ".npy"), allow_pickle=False)
        if old.array_hash(pcm) != expected["stock_pcm_sha256"]:
            raise ValueError("wrong public stock reference for " + name)
        held[name] = compare(predictions[name], pcm, predictions[name][1], expected)
    # Opening the historical reference occurs after every independent source prediction is verified.
    ids, classes, wave, _, _, info = old.history.reference()
    if info != benchmark["historical_reference"]:
        raise ValueError("historical reconstruction provenance changed")
    ref = wave.reshape(-1, old.HOP)
    fixed = np.arange(old.history.START, old.history.STOP)
    np.testing.assert_array_equal(ids[fixed], old.NATIVE_RANGE)
    radio = {ch: compare(predictions[ch], ref, fixed, benchmark["receivers"][ch]) for ch in old.CHANNELS}
    rf_repeat = radio["3205"]["arms"]["fine"]["in_memory_waveform_sha256"] == radio["6140"]["arms"]["fine"]["in_memory_waveform_sha256"]
    primary = radio["3205"]
    gain = [r["paired"]["old"]["reduction_lsd_db"] for r in held.values()]
    general = bool(min(gain) > 0 and np.median(gain) >= .1 and primary["paired"]["old"]["reduction_lsd_db"] >= .1)
    paired_medians = {k: float(np.median([r["paired"][k]["reduction_lsd_db"] for r in held.values()]))
                      for k in ("old", "coarse", "shuffle")}
    detail_gate = all(paired_medians[k] >= .1 and primary["paired"][k]["reduction_lsd_db"] >= .1
                      for k in ("coarse", "shuffle"))
    report = dict(folds=held, receivers=radio, historical_reference=info, old_results_sha256=OLD_SHA,
                  scoring_protocol_sha256=REGISTRATION, estimator_protocol_sha256=ESTIMATOR_PROTOCOL,
                  prospective_manifest_sha256=manifest_hash,
                  scoring_code_sha256=digest(Path(__file__)), forecast_archives_verified_before_any_reference=5,
                  both_scored_rf_waveforms_identical=rf_repeat, public_median_improvement_over_prior_db=float(np.median(gain)),
                  common_improvement_gate=general, increment_and_rf_repeat=general and rf_repeat,
                  detail_attribution_gate=detail_gate, public_paired_medians_db=paired_medians,
                  primary_reaches_25_percent=primary["arms"]["fine"]["meets_25_percent"],
                  public_sources_reaching_25_percent=sum(r["arms"]["fine"]["meets_25_percent"] for r in held.values()))
    with args.output.open("x") as out:
        json.dump(report, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original", type=Path, default=WORK / "music-waveform-training")
    p.add_argument("--estimator", type=Path, default=WORK / "music-error-budget/estimator")
    p.add_argument("--iq", type=Path, default=old.RAW_IQ)
    p.add_argument("--output", type=Path, default=HERE / "result.json")
    args = p.parse_args()
    with threadpool_limits(limits=1):
        evaluate(args)
