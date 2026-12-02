"""Compare phase-consistent resynthesis with the registered random-phase speech vocoder."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

# The ridge fit, FFTs, source preparation and scoring share at most one CPU.
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
             "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
if hasattr(os, "sched_setaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

import numpy as np
from pystoi import stoi

HERE = Path(__file__).resolve().parent
SIBLING = HERE.parent / "pulse-synthesis"
sys.path.insert(0, str(SIBLING))
from evaluate import original, predict_spectra

HOP, WIDTH = original.HOP, original.WIDTH
CHUNK = 128


def array_hash(values, dtype):
    return hashlib.sha256(np.ascontiguousarray(values, dtype=dtype).tobytes()).hexdigest()


def griffin_lim(log_bands, initial):
    magnitude = np.exp(np.array([np.interp(original.BIN_MEL, original.CENTERS, b) for b in log_bands]))
    n = len(log_bands)
    window = original.WINDOW
    norm = np.zeros(n * HOP + HOP)
    for i in range(n):
        norm[i * HOP:i * HOP + WIDTH] += window**2
    crop = slice(HOP // 2, (n * HOP) + HOP // 2)
    current = initial
    for _ in range(32):
        padded = np.pad(current, (HOP // 2, HOP // 2))
        frames = np.lib.stride_tricks.sliding_window_view(padded, WIDTH)[::HOP]
        output = np.zeros_like(padded)
        # Two contiguous half-frames per hop. This adds the same window overlaps
        # as per-frame accumulation without allocating full-recording complex FFTs.
        for lo in range(0, n, CHUNK):
            hi = min(lo + CHUNK, n)
            spectra = np.fft.rfft(frames[lo:hi] * window)
            amplitudes = np.abs(spectra)
            phases = np.divide(spectra, amplitudes, out=np.ones_like(spectra), where=amplitudes != 0)
            time_frames = np.fft.irfft(magnitude[lo:hi] * phases) * window
            output[lo * HOP:hi * HOP] += time_frames[:, :HOP].ravel()
            output[(lo + 1) * HOP:(hi + 1) * HOP] += time_frames[:, HOP:].ravel()
        current = output[crop] / norm[crop]
    if current.shape != initial.shape or not np.isfinite(current).all():
        raise ValueError("unexpected Griffin–Lim duration or nonfinite audio")
    return current


def compare(bands, target, ordinal, registered_estoi):
    baseline = original.synthesize(bands, ordinal)
    if baseline.shape != target.pcm.shape:
        raise ValueError("unexpected baseline duration")
    ref = target.pcm.astype(np.float64)
    np.random.seed(20261201 + ordinal)
    baseline_score = float(stoi(ref, baseline, original.RATE, extended=True))
    if abs(baseline_score - registered_estoi) > 1e-7:
        raise ValueError(f"{target.name}: random-phase baseline differs from registered score")
    reconstructed = griffin_lim(bands, baseline)
    np.random.seed(20261201 + ordinal)
    consistent_score = float(stoi(ref, reconstructed, original.RATE, extended=True))
    return dict(band_f32le_sha256=array_hash(bands, "<f4"),
                baseline_f64le_sha256=array_hash(baseline, "<f8"),
                griffin_lim_f64le_sha256=array_hash(reconstructed, "<f8"),
                baseline_estoi=baseline_score, griffin_lim_estoi=consistent_score,
                paired_difference=consistent_score - baseline_score)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=original.BASELINE, help="A1 replay receipts and sources")
    parser.add_argument("--out", type=Path, required=True, help="new result JSON")
    args = parser.parse_args()
    protocol_sha = original.envelope.sha256(HERE / "protocol.md")
    if protocol_sha != (HERE / "protocol.sha256").read_text().split()[0]:
        raise ValueError("frozen protocol hash mismatch")
    ref_path = original.HERE / "receipt.json"
    oracle_path = original.HERE / "oracle_bands_receipt.json"
    bands_path = SIBLING / "receipt.json"
    prior, oracle, pulse = [json.loads(p.read_bytes())["folds"] for p in (ref_path, oracle_path, bands_path)]
    sources = [original.prepare(i, args.baseline, original.ROOT / "work/evs_gcc_independent") for i in range(4)]
    folds = []
    for i, (target, registered, true_reference, predictions) in enumerate(zip(sources, prior, oracle, pulse, strict=True)):
        if any(entry["target"] != target.name for entry in (registered, true_reference, predictions)):
            raise ValueError("source order differs from registration")
        if any(registered[key] != value or predictions[key] != value for key, value in target.hashes.items()):
            raise ValueError("source or reference PCM hash mismatch")
        if true_reference["pcm_sha256"] != target.hashes["pcm_sha256"]:
            raise ValueError("oracle control's reference PCM hash mismatch")
        donors = [s for j, s in enumerate(sources) if j != i]
        bands = predict_spectra(donors, target.inputs)
        if array_hash(bands, "<f4") != predictions["spectrum_sha256"]:
            raise ValueError("predicted band array differs from the original")
        fold = dict(target=target.name, donors=[s.name for s in donors], frames=len(bands), samples=len(target.pcm),
                    **target.hashes, predicted=compare(bands, target, i, registered["estoi"]["observed"]),
                    true_band_diagnostic=compare(target.labels, target, i, true_reference["oracle_bands_estoi"]))
        folds.append(fold)
        print(target.name, fold["predicted"]["paired_difference"],
              fold["true_band_diagnostic"]["paired_difference"], flush=True)
    summary = {}
    for label in ("predicted", "true_band_diagnostic"):
        summary[label] = {key: float(np.median([f[label][key] for f in folds])) for key in
                          ("baseline_estoi", "griffin_lim_estoi", "paired_difference")}
    tracked = [Path(__file__), HERE / "protocol.md", SIBLING / "evaluate.py", original.HERE / "score.py",
               original.PREPARER, ref_path, oracle_path, bands_path]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(dict(iterations=32, sample_rate_hz=original.RATE, width=WIDTH, hop=HOP, folds=folds,
                       medians=summary, sha256={str(p.relative_to(original.ROOT)): original.envelope.sha256(p)
                                               for p in tracked}), f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
