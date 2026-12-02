"""Rerun both public November IQs independently, then score the three fixed carrier arms."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from threadpoolctl import threadpool_limits

from carrier import HERE, infer_one, period_union, prior
import evaluate as benchmark

model = prior.model
RECEIVER = model.ROOT / "scripts/receive_drm_iq.py"


def from_iq(fit, native, channel, scratch):
    iq = native / f"KCBS2_20261127T061722Z_{channel}kHz_IQ.wav"
    iq_sha, projection_sha = prior.PROJECTIONS[channel]
    if prior.digest(iq) != iq_sha:
        raise ValueError("IQ input digest mismatch")
    out = scratch / channel
    subprocess.run([sys.executable, "-B", RECEIVER, iq, out], check=True, stdout=subprocess.DEVNULL)
    projection = out / "transport/direct-slots.npz"
    if prior.digest(projection) != projection_sha:
        raise ValueError("fresh single-IQ projection differs from published benchmark")
    report = json.loads((out / "report.json").read_text())
    origin = dict(iq=iq.name, iq_sha256=iq_sha, fresh_projection_sha256=projection_sha,
                  sample_pairs=report["sample_pairs"], dream_sha256=prior.digest(Path(report["dream"])),
                  receiver_status=report["status"], supplied_audio_words=report["coverage"]["supplied_audio_words"])
    return infer_one(fit, projection), origin


def span_summary(values):
    return dict(min=float(np.min(values)), median=float(np.median(values)), max=float(np.max(values)))


def evidence_summary(native, scored):
    pairs = [native["evidence"][i] for i in scored]
    shuffled = [native["shuffled"][i] for i in scored]
    eligible = np.array([p is not None for p in pairs], dtype=bool)
    ordered = native["arms"]["ordered"]["waveform"][scored]
    original = native["arms"]["baseline"]["waveform"][scored]
    def quantize(a):
        return np.clip(np.rint(a), -32768, 32767).astype("<i2")
    changed = np.any(quantize(ordered) != quantize(original), axis=1)
    if np.any(changed & ~native["neighboring"][scored]):
        raise ValueError("unconditioned samples changed")
    pair_counts = Counter(p for p in pairs if p is not None)
    modes = Counter(f"0x{m:02X}" for m in native["modes"][scored][eligible])
    spans, widths = [], []
    types = []
    for pair, count in sorted(pair_counts.items()):
        union = period_union(pair)
        span = float(12 * np.log2(union[-1][1] / union[0][0]))
        width = float(sum(12 * np.log2(hi / lo) for lo, hi in union))
        spans.extend([span]*count)
        widths.extend([width]*count)
        types.append(dict(short_lag_samples_12k8=pair[0], long_lag_samples_12k8=pair[1],
                          union_lag_samples_12k8=union, frames=count))
    moved = sum(a != b for a, b in zip(pairs, shuffled, strict=True))
    return dict(frames=len(scored), eligible=int(eligible.sum()), eligible_modes=dict(modes),
                eligible_fraction=float(eligible.mean()), interval_pairs=types,
                outer_span_semitones=span_summary(spans) if spans else None,
                width_of_admissible_union_semitones=span_summary(widths) if widths else None,
                shuffled_interval_pairs_changed=moved,
                shuffled_fraction_changed=moved / len(scored),
                shuffled_fraction_eligible_changed=moved / len(spans) if spans else None,
                frames_in_overlap_of_any_eligible_window=int(native["neighboring"][scored].sum()),
                quantized_output_frames_changed_from_baseline=int(changed.sum()),
                ordered_bounds_sha256=sha256(json.dumps(pairs, separators=(",", ":")).encode()).hexdigest())


def run(args):
    trained, donors = prior.train(args.a1)
    predictions, origins = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for channel in prior.PROJECTIONS:
            predictions[channel], origins[channel] = from_iq(trained, args.native, channel, Path(tmp))

    # All three waveforms for both RF channels have been finalized. Only now open validation material.
    previous_file = prior.HERE / "receipt.json"
    old = json.loads(previous_file.read_text())
    ids, classes, pcm, blocks, good, info = benchmark.reference()
    if info != old["historical_reference"] or donors != old["donors"]:
        raise ValueError("historical reference or ridge training differs from benchmark")
    true_bands = model.spectral_labels(pcm)
    results, subsets = {}, {}
    for channel, native in predictions.items():
        record, subset = benchmark.assess(native, ids, classes, pcm, true_bands)
        if len(subset) != benchmark.STOP - benchmark.START:
            raise ValueError("did not reproduce the complete published scoring window")
        matched = np.searchsorted(native["coordinates"], ids[subset])
        if not np.array_equal(native["coordinates"][matched], ids[subset]):
            raise ValueError("native coordinate mismatch")
        record.update(source=origins[channel], evidence=evidence_summary(native, matched))
        results[channel], subsets[channel] = record, subset
    benchmark.erasure_curves(blocks, good, pcm, results, subsets)
    for channel, record in results.items():
        former = old["receivers"][channel]
        arms = record["arms"]
        if (record["erasure_curve_lsd_db"] != former["erasure_curve_lsd_db"]
                or arms["baseline"] != former["arms"]["ordered"]
                or record["scored_native_coordinate_ranges_inclusive"] != former["scored_native_coordinate_ranges_inclusive"]):
            raise ValueError("noise benchmark, erasure calibration or coordinates differ")
        if len({arm["predicted_log_bands_sha256"] for arm in arms.values()}) != 1:
            raise ValueError("controls changed the predicted acoustic bands")
        loss = arms["ordered"]["low_band_lsd_db"]
        delta_noise = arms["baseline"]["low_band_lsd_db"] - loss
        delta_shuffle = arms["within_mode_shuffle"]["low_band_lsd_db"] - loss
        material = delta_noise >= .10 and delta_shuffle >= .10
        record.update(ordered_lsd_reduction_vs_noise_db=delta_noise,
                      ordered_lsd_reduction_vs_shuffled_evidence_db=delta_shuffle, material_benefit=material,
                      reaches_25pct_calibration=loss <= record["erasure_curve_lsd_db"]["25"]["mean"])
    files = [HERE / "protocol.md", HERE / "carrier.py", Path(__file__), prior.HERE / "predict.py",
             prior.HERE / "evaluate.py", previous_file, model.HERE / "score.py", model.PREPARER, RECEIVER,
             model.ROOT / "scripts/evs_direct_tcx_pitch.py", model.ROOT / "scripts/evs_direct_acoustics.py",
             model.ROOT / "work/evs_gcc_independent/EVS_cod", model.ROOT / "work/evs_gcc_independent/EVS_dec"]
    receipt = dict(study="Harmonic noise carrier integrated over directly received TCX lag bounds",
                   primary_khz=3205, donors=donors, historical_reference=info, receivers=results,
                   demonstration_qualified=all(r["material_benefit"] and r["reaches_25pct_calibration"]
                                               for r in results.values()),
                   hashes={str(f.relative_to(model.ROOT)):prior.digest(f) for f in files})
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a1", type=Path, default=model.BASELINE)
    p.add_argument("--native", type=Path, default=model.ROOT / "work/dec01-iq/nov27-research")
    p.add_argument("--output", type=Path, default=HERE / "receipt.json")
    with threadpool_limits(limits=1):
        run(p.parse_args())
