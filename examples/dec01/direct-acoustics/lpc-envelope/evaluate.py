"""Compare aligned and time-shifted target LPC shape in the fixed A1 noise vocoder."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
if hasattr(os, "sched_setaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

import numpy as np
from pystoi import stoi
from scipy.linalg import solve_toeplitz
from scipy.signal import lfilter, resample_poly

HERE = Path(__file__).resolve().parent
PREDICTOR = HERE.parent / "pulse-synthesis"
sys.path.insert(0, str(PREDICTOR))
from evaluate import original, predict_spectra

CORE_WIDTH, CORE_HOP, ORDER = 512, 256, 16
PREEMPHASIS = 0.68
LOW = np.fft.rfftfreq(original.WIDTH, 1 / original.RATE) <= 6000
LOW_BANDS = original.BAND_ID[LOW]
BAND_IDS, BIN_COUNTS = np.unique(LOW_BANDS, return_counts=True)
# All bands present below the limit are contiguous from DC.
assert np.array_equal(BAND_IDS, np.arange(len(BAND_IDS)))
WEIGHTS = np.full(LOW.sum(), 2.0)
WEIGHTS[0] = 1


def digest(values, dtype):
    return hashlib.sha256(np.ascontiguousarray(values, dtype=dtype).tobytes()).hexdigest()


def lpc_shapes(pcm):
    """Compute gain-free all-pole magnitude from the clean reference, at the old band resolution."""
    core = resample_poly(pcm.astype(np.float64), 2, 5)
    highpass = lfilter([1, -PREEMPHASIS], [1], core)
    padded = np.pad(highpass, (CORE_HOP // 2, CORE_HOP // 2))
    frames = np.lib.stride_tricks.sliding_window_view(padded, CORE_WIDTH)[::CORE_HOP]
    if len(frames) * original.HOP != len(pcm):
        raise ValueError("LPC and original timeline mismatch")
    result = np.zeros((len(frames), len(BAND_IDS)))
    win = np.hamming(CORE_WIDTH)
    deemphasis_denominator = np.abs(np.fft.rfft([1, -PREEMPHASIS], n=CORE_WIDTH))[:len(WEIGHTS)]
    for i, raw in enumerate(frames):
        frame = raw * win
        corr = np.array([frame[lag:] @ frame[:CORE_WIDTH - lag] for lag in range(ORDER + 1)])
        if corr[0] == 0:
            continue
        first_column = corr[:-1].copy()
        first_column[0] += 1e-6 * max(1., corr[0])
        a = np.r_[1., solve_toeplitz((first_column, first_column), -corr[1:])]
        denominator = np.abs(np.fft.rfft(a, n=CORE_WIDTH)[:len(WEIGHTS)]) * deemphasis_denominator
        power = 1. / np.square(denominator)
        result[i] = 0.5 * np.log(np.bincount(LOW_BANDS, weights=power) / BIN_COUNTS)
    if not np.isfinite(result).all():
        raise ValueError("nonfinite LPC shape")
    return result


def render(predicted, shapes, ordinal):
    """Modify low-bin magnitudes only, starting all conditions with the same synthetic phases."""
    hop, width = original.HOP, original.WIDTH
    count = len(predicted)
    shift = count // 2
    labels = ("predicted", "aligned", "shifted")
    waves = {label: np.zeros((count + 1) * hop) for label in labels}
    errors = {label: 0. for label in ("aligned", "shifted")}
    norm = np.zeros_like(waves["predicted"])
    phases = np.random.Generator(np.random.PCG64([20261202, ordinal]))
    for i, log_bands in enumerate(predicted):
        magnitude = np.exp(np.interp(original.BIN_MEL, original.CENTERS, log_bands))
        phase = phases.uniform(-np.pi, np.pi, len(original.BIN_MEL))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0, np.pi)
        unit = np.exp(1j * phase)
        region = slice(i * hop, i * hop + width)
        norm[region] += original.WINDOW ** 2
        target_power = WEIGHTS @ np.square(magnitude[LOW])
        for label, frame_index in (("predicted", None), ("aligned", i), ("shifted", (i - shift) % count)):
            if frame_index is not None:
                low = np.exp(np.interp(original.BIN_MEL[LOW], original.CENTERS[BAND_IDS], shapes[frame_index]))
                low *= np.sqrt(target_power / (WEIGHTS @ np.square(low)))
                errors[label] = max(errors[label], abs((WEIGHTS @ np.square(low)) / target_power - 1.))
                magnitude[LOW] = low
            waves[label][region] += np.fft.irfft(magnitude * unit) * original.WINDOW
    crop = slice(hop // 2, (count * hop) + hop // 2)
    if max(errors.values()) >= 1e-12:
        raise ValueError("low-band power mismatch")
    return {label: wave[crop] / norm[crop] for label, wave in waves.items()}, errors


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, default=original.BASELINE)
    p.add_argument("--out", type=Path, required=True, help="fresh JSON results path")
    args = p.parse_args()
    hash_file = original.envelope.sha256
    if hash_file(HERE / "protocol.md") != (HERE / "protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol hash differs")
    prior_path = HERE.parent / "band-resynthesis" / "result.json"
    prior = json.loads(prior_path.read_bytes())["folds"]
    stock = original.ROOT / "work/evs_gcc_independent"
    sources = [original.prepare(i, args.baseline, stock) for i in range(4)]
    folds = []
    for i, (target, registered) in enumerate(zip(sources, prior, strict=True)):
        if target.name != registered["target"] or any(registered[k] != v for k, v in target.hashes.items()):
            raise ValueError("source, stream or stock PCM differs")
        donors = [s for j, s in enumerate(sources) if i != j]
        bands = predict_spectra(donors, target.inputs)
        band_hash = digest(bands, "<f4")
        if band_hash != registered["predicted"]["band_f32le_sha256"]:
            raise ValueError("predicted bands differ")
        shapes = lpc_shapes(target.pcm)
        waves, errors = render(bands, shapes, i)
        scores, wave_hashes = {}, {}
        for label, wave in waves.items():
            if len(wave) != len(target.pcm) or not np.isfinite(wave).all():
                raise ValueError("invalid wave")
            wave_hashes[label] = digest(wave, "<f8")
            np.random.seed(20261201 + i)
            scores[label] = float(stoi(target.pcm.astype(np.float64), wave, original.RATE, extended=True))
        if wave_hashes["predicted"] != registered["predicted"]["baseline_f64le_sha256"]:
            raise ValueError("original random-phase waveform differs")
        if abs(scores["predicted"] - registered["predicted"]["baseline_estoi"]) > 1e-8:
            raise ValueError("original score differs")
        delta = {label: scores["aligned"] - scores[label] for label in ("predicted", "shifted")}
        folds.append(dict(target=target.name, donors=[d.name for d in donors], **target.hashes,
                          frames=len(bands), samples=len(target.pcm), roll_frames=len(bands)//2,
                          band_f32le_sha256=band_hash, lpc_shape_f64le_sha256=digest(shapes, "<f8"),
                          wave_f64le_sha256=wave_hashes, max_relative_power_error=errors, estoi=scores,
                          aligned_minus=delta))
        print(target.name, scores, delta, flush=True)
    medians = {field: {k: float(np.median([r[field][k] for r in folds])) for k in folds[0][field]}
               for field in ("estoi", "aligned_minus")}
    material = (min(medians["aligned_minus"].values()) >= .02
                and all(min(f["aligned_minus"].values()) > 0 for f in folds))
    tracked = [Path(__file__), HERE / "protocol.md", prior_path, PREDICTOR / "evaluate.py", original.HERE / "score.py",
               original.PREPARER, original.ROOT / "scripts/evs_direct_acoustics.py", stock / "EVS_cod", stock / "EVS_dec"]
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x") as out:
        json.dump(dict(folds=folds, medians=medians, meets_registered_materiality=material,
                       low_frequency_range_hz=[0, 6000], retained_mel_bands=len(BAND_IDS),
                       sha256={str(f.relative_to(original.ROOT)): hash_file(f) for f in tracked}), out,
                  indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
