"""Score speech synthesis-filter endpoint oracles and a visible-only pupil on open A1 recordings."""
import argparse
from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

import trace_filters

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
spec = importlib.util.spec_from_file_location("shape_diagnostic", HERE.parent / "lpc-envelope/evaluate.py")
lpc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lpc)
original = lpc.original
sys.path.insert(0, str(HERE.parent / "speech-generalization"))
from prepare_korean import direct_words, VISIBLE

PROTOCOL_HASH = "8971bfa3df2b3cc9be9c7de1d4aa8c5821db14cb1d6f3b2c65d0b447d0e60ceb"
TRACE_DTYPE = np.dtype([("slot", "<i4"), ("filter", "<f4", (6, 17))])
HASH = original.envelope.sha256
ARMS = ("untouched", "old", "new", "four", "four_shuffle", "pupil", "pupil_shuffle")


@dataclass
class Annotated:
    source: original.Source
    slots: np.ndarray
    modes: np.ndarray
    shapes: dict


def band_shapes(filters):
    count = len(filters)
    labels = {k: np.zeros((count, len(lpc.BAND_IDS))) for k in ("old", "new", "four")}
    n_bins = len(lpc.WEIGHTS)
    deemphasis = np.abs(np.fft.rfft([1., -.68], n=512))[:n_bins]
    for start in range(0, count, 128):
        block = slice(start, start + 128)
        denominator = np.abs(np.fft.rfft(filters[block], n=512, axis=-1))[:, :, :n_bins]
        power = 1. / (denominator * deemphasis) ** 2
        responses = (power[:, 0], power[:, 1], power[:, 2:].mean(axis=1))
        for label, response in zip(labels, responses, strict=True):
            by_band = np.stack([response[:, lpc.LOW_BANDS == j].mean(axis=1) for j in lpc.BAND_IDS], axis=1)
            logamp = .5 * np.log(by_band)
            labels[label][block] = logamp - logamp.mean(axis=1, keepdims=True)
    return labels


def source(fold, decoder, work, cache):
    name = fold["target"]
    stream, audio = cache / name / "speech.192", cache / name / "clean.pcm"
    if HASH(stream) != fold["stream_sha256"] or HASH(audio) != fold["pcm_sha256"]:
        raise ValueError(f"public development input changed for {name}")
    trace, trace_pcm = trace_filters.run(decoder, name, stream.resolve(), work)
    if HASH(trace_pcm) != fold["pcm_sha256"]:
        raise ValueError(f"instrumented stock decoder PCM changed for {name}")

    words = direct_words(stream)
    pcm = np.fromfile(audio, "<i2")
    if len(words) != fold["frames"] or len(pcm) != len(words) * original.HOP:
        raise ValueError("development timeline mismatch")
    mode = words[:, 0]
    slots = np.flatnonzero(np.isin(mode & 0xfc, (0x50, 0x58, 0x98)))
    traced = np.fromfile(trace, dtype=TRACE_DTYPE)
    if ((np.diff(traced["slot"]) <= 0).any() or (traced["slot"] < 0).any() or
            (traced["slot"] >= len(words)).any()):
        raise ValueError("invalid trace coordinates")
    chosen = traced[np.isin(traced["slot"], slots)]
    np.testing.assert_array_equal(chosen["slot"], slots)
    if not np.isfinite(chosen["filter"]).all() or not np.all(chosen["filter"][:, :, 0] == 1):
        raise ValueError("invalid stock acoustic synthesis filters")
    mask = np.broadcast_to(VISIBLE, words.shape)
    acoustic = original.Source(name, original.acoustic_features(words, mask), original.spectral_labels(pcm), pcm,
                               {k: fold[k] for k in ("source_sha256", "stream_sha256", "pcm_sha256")})
    return Annotated(acoustic, slots, mode[slots], band_shapes(chosen["filter"].astype(np.float64)))


def render(bands, slots, shapes, ordinal):
    # Retain the baseline exactly where the direct mode does not describe the traced filter.
    frame_row = np.full(len(bands), -1)
    frame_row[slots] = np.arange(len(slots))
    width, hop = original.WIDTH, original.HOP
    wave = np.zeros((len(bands) + 1) * hop)
    norm = np.zeros_like(wave)
    phases = np.random.Generator(np.random.PCG64([20261202, ordinal]))
    power_error = 0.
    for i, row in enumerate(bands):
        mag = np.exp(np.interp(original.BIN_MEL, original.CENTERS, row))
        phase = phases.uniform(-np.pi, np.pi, len(mag))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0, np.pi)
        if shapes is not None and frame_row[i] >= 0:
            before = lpc.WEIGHTS @ np.square(mag[lpc.LOW])
            new = np.exp(np.interp(original.BIN_MEL[lpc.LOW], original.CENTERS[lpc.BAND_IDS],
                                   shapes[frame_row[i]]))
            mag[lpc.LOW] = new * np.sqrt(before / (lpc.WEIGHTS @ np.square(new)))
            power_error = max(power_error, abs(lpc.WEIGHTS @ np.square(mag[lpc.LOW]) / before - 1.))
        region = slice(i * hop, i * hop + width)
        wave[region] += np.fft.irfft(mag * np.exp(1j * phase)) * original.WINDOW
        norm[region] += original.WINDOW ** 2
    if power_error >= 1e-12:
        raise ValueError("low-band power changed")
    crop = slice(hop // 2, len(bands) * hop + hop // 2)
    return wave[crop] / norm[crop], power_error


def score_fold(target, others, fold, ordinal):
    base = target.source
    spectrum = lpc.predict_spectra([o.source for o in others], base.inputs)
    band_hash = lpc.digest(spectrum, "<f4")
    if band_hash != fold["predicted"]["band_f32le_sha256"]:
        raise ValueError("received-driven original spectra differ")
    donors = [original.Source(o.source.name, o.source.inputs[o.slots], o.shapes["four"].astype(np.float32),
                              None, {}) for o in others]
    shapes = dict(target.shapes)
    shapes["pupil"] = lpc.predict_spectra(donors, base.inputs[target.slots])
    order = np.arange(len(target.slots))
    for m in np.unique(target.modes):
        rng = np.random.default_rng([20261201, 443, ordinal, int(m)])
        cycle = rng.permutation(np.flatnonzero(target.modes == m))
        order[cycle] = np.roll(cycle, 1)
    for k in ("four", "pupil"):
        shapes[k + "_shuffle"] = shapes[k][order]

    scores = {}
    for k in ARMS:
        response = shapes.get(k)
        wave, power_error = render(spectrum, target.slots, response, ordinal)
        wave_hash = lpc.digest(wave, "<f8")
        np.random.seed(20261201 + ordinal)
        score = float(stoi(base.pcm.astype(np.float64), wave, original.RATE, extended=True))
        if k == "untouched" and (wave_hash != fold["predicted"]["baseline_f64le_sha256"] or
                                 abs(score - fold["predicted"]["baseline_estoi"]) > 1e-8):
            raise ValueError("baseline synthesis changed")
        scores[k] = dict(estoi=score, max_relative_power_error=power_error, waveform_sha256=wave_hash)
        if response is not None:
            centered = response - response.mean(axis=1, keepdims=True)
            errors = np.sqrt(np.mean((centered - shapes["four"]) ** 2, axis=1))
            scores[k]["median_centered_shape_rmse_db"] = float(20 / np.log(10) * np.median(errors))
            scores[k]["shape_sha256"] = lpc.digest(response, "<f8")
    runs = np.split(target.slots, np.flatnonzero(np.diff(target.slots) > 1) + 1)
    return dict(target=base.name, **base.hashes, frames=len(base.pcm) // original.HOP,
                eligible=len(target.slots), longest_run_frames=max(map(len, runs)),
                training_recordings=[o.source.name for o in others], training_frames=sum(len(o.slots) for o in others),
                predicted_band_sha256=band_hash, scores=scores)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path, help="fresh trace/build directory")
    p.add_argument("--stock", type=Path, default=ROOT / "work/ref/evs/src/c-code")
    p.add_argument("--cache", type=Path, default=ROOT / "work/dec01-iq/issue4-acelp/run1")
    args = p.parse_args()
    if HASH(HERE / "protocol.md") != PROTOCOL_HASH:
        raise ValueError("registered protocol changed")
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    decoder = trace_filters.build(args.stock, work)
    previous = HERE.parent / "band-resynthesis/result.json"
    folds = json.loads(previous.read_bytes())["folds"]
    data = [source(fold, decoder, work, args.cache) for fold in folds]
    results = []
    for i, fold in enumerate(folds):
        others = data[:i] + data[i+1:]
        result = score_fold(data[i], others, fold, i)
        results.append(result)
        print(fold["target"], {k: round(v["estoi"], 4) for k, v in result["scores"].items()}, flush=True)
    differences = {}
    for k, other in (("old", "new"), ("four", "untouched"), ("four", "four_shuffle"),
                     ("pupil", "untouched"), ("pupil", "pupil_shuffle")):
        deltas = [r["scores"][k]["estoi"] - r["scores"][other]["estoi"] for r in results]
        differences[k + "_minus_" + other] = dict(median=float(np.median(deltas)), every_source_positive=min(deltas) > 0)
    material = {}
    for k in ("four", "pupil"):
        comparisons = [differences[k + "_minus_" + v] for v in ("untouched", k + "_shuffle")]
        material[k] = all(c["every_source_positive"] and c["median"] >= .02 for c in comparisons)
    inputs = [HERE / "protocol.md", Path(__file__), HERE / "trace_filters.py", previous, args.stock / trace_filters.REL,
              args.stock / "lib_com/int_lsp.c", args.stock / "lib_com/lsf_tools.c", args.stock / "lib_com/cnst.h"]
    receipt = dict(folds=results, paired_estoi_differences=differences, material=material,
                   low_shape_band_count=len(lpc.BAND_IDS), sha256={str(f.resolve().relative_to(ROOT)): HASH(f) for f in inputs})
    (work / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
