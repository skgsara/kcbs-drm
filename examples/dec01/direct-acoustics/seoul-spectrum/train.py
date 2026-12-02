"""Four-source spectral evaluation with one nonlinear Seoul speech model and a matched linear comparator."""
import argparse
from dataclasses import dataclass
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from pystoi import stoi
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
GENERAL = HERE.parent / "speech-generalization"
sys.path.insert(0, str(GENERAL))
from physical_features import FEATURE_GROUPS, physical_features
from prepare_korean import VISIBLE, direct_words, prior
SEED = 20261214
SPEAKERS = ("s01", "s02", "s06", "s07", "s11", "s12", "s16", "s17",
            "s21", "s22", "s26", "s27", "s31", "s32", "s36", "s37")
OCTETS = (0, 2, 3, 5, 6, 8, 9)
OFFSETS = (-4, -1, 1, 4)
N_CENTERS = 4000


@dataclass
class Reading:
    name: str
    x: np.ndarray
    y: np.ndarray
    mode: np.ndarray
    pcm: np.ndarray
    stream_sha256: str
    pcm_sha256: str


def array_digest(a, dtype):
    return hashlib.sha256(np.ascontiguousarray(a, dtype=dtype).tobytes()).hexdigest()


def features(words):
    if np.any(words[:, ~VISIBLE]):
        raise ValueError("unavailable octets must be zero before feature extraction")
    raw = physical_features(words, np.broadcast_to(VISIBLE, words.shape))
    mode_start = FEATURE_GROUPS["word_bits"] + FEATURE_GROUPS["octet_present"]
    values = words[:, OCTETS]
    blocks = [raw, values, values >> 4, values & 15]
    for amount in (6, 4, 2, 0):
        blocks.append((values >> amount) & 3)
    center = np.arange(len(words))
    for offset in OFFSETS:
        neighbors = np.clip(center + offset, 0, len(words) - 1)
        blocks.extend((raw[neighbors, mode_start:], values == values[neighbors]))
    return np.concatenate(blocks, axis=1).astype(np.float32, copy=False)


def collect(root, decoder):
    matrices, bands, metadata = [], [], []
    for speaker in SPEAKERS:
        source = root / speaker
        stream = source / "speech.192"
        input_pcm = source / "input.pcm"
        manifest = json.loads((source / "manifest.json").read_text())
        input_digest = prior.envelope.sha256(input_pcm)
        stream_digest = prior.envelope.sha256(stream)
        if (manifest["files"]["input.pcm"] != input_digest
                or manifest["files"]["speech.192"] != stream_digest):
            raise ValueError(f"preparation digest mismatch for {speaker}")
        words = direct_words(stream)
        if len(words) != manifest["frames"] or len(words) < N_CENTERS:
            raise ValueError(f"invalid duration in {speaker}")
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "stock.pcm"
            subprocess.run([decoder, "-q", "32", stream, raw], check=True, capture_output=True)
            pcm = np.fromfile(raw, "<i2")
        if len(pcm) != len(words) * prior.HOP:
            raise ValueError(f"inconsistent duration in {speaker}")
        centers = (2 * np.arange(N_CENTERS, dtype=np.int64) + 1) * len(words) // (2 * N_CENTERS)
        # Bound intermediate FFT and context buffers while preserving both windows at every center.
        x_chunks, y_chunks = [], []
        for start in range(0, len(words), 1024):
            stop = min(start + 1024, len(words))
            left, right = max(0, start - 4), min(len(words), stop + 4)
            subset = centers[(centers >= start) & (centers < stop)] - left
            if len(subset):
                x_chunks.append(features(words[left:right])[subset])
                y_chunks.append(prior.spectral_labels(pcm[left * prior.HOP:right * prior.HOP])[subset])
        matrices.append(np.concatenate(x_chunks))
        bands.append(np.concatenate(y_chunks))
        metadata.append(dict(speaker=speaker, recording=manifest["recording"], frames=len(words), selected=len(centers),
                             source_sha256=manifest["source_sha256"], input_sha256=input_digest, stream_sha256=stream_digest,
                             decoded_pcm_sha256=array_digest(pcm, "<i2"), center_sha256=array_digest(centers, "<i8")))
        print(f"{speaker}: {len(centers)} centers", flush=True)
    return np.concatenate(matrices), np.concatenate(bands), metadata


def read_target(root, fold):
    folder = root / fold["target"]
    stream, audio = folder / "speech.192", folder / "clean.pcm"
    if prior.envelope.sha256(stream) != fold["stream_sha256"] or prior.envelope.sha256(audio) != fold["pcm_sha256"]:
        raise ValueError("A1 bitstream or reference mismatch")
    words, pcm = direct_words(stream), np.fromfile(audio, "<i2")
    if len(pcm) != len(words) * prior.HOP or len(words) != fold["frames"]:
        raise ValueError("A1 frame count mismatch")
    return Reading(fold["target"], features(words), prior.spectral_labels(pcm), words[:, 0], pcm,
                   fold["stream_sha256"], fold["pcm_sha256"])


def score(bands, item, fold):
    audio = prior.synthesize(bands, fold)
    if audio.shape != item.pcm.shape or not np.isfinite(audio).all():
        raise ValueError("synthesis length or values invalid")
    error = bands.astype(np.float64) - item.y.astype(np.float64)
    error -= error.mean(axis=1, keepdims=True)
    np.random.seed(SEED + fold)
    return dict(estoi=float(stoi(item.pcm.astype(np.float64), audio, prior.RATE, extended=True)),
                centered_shape_rmse_db=float(20 / np.log(10) * np.median(np.sqrt(np.mean(error ** 2, axis=1)))),
                spectrum_sha256=array_digest(bands, "<f4"), waveform_sha256=array_digest(audio, "<f8"))


def evaluate(args):
    decoder = prior.ROOT / "work/evs_gcc_independent/EVS_dec"
    x, y, donors = collect(args.seoul, decoder)
    if len(x) != 64000 or len(y) != len(x):
        raise ValueError("training cohort incomplete")
    mean = x.mean(axis=0, dtype=np.float64).astype(np.float32)
    spread = np.maximum(x.std(axis=0, dtype=np.float64), .05).astype(np.float32)
    x -= mean
    x /= spread
    np.clip(x, -8, 8, out=x)
    low, high = y.min(axis=0), y.max(axis=0)
    n_features = x.shape[1]
    # Fit on exactly the same inputs and continuous acoustic output bands.
    forest = ExtraTreesRegressor(n_estimators=64, criterion="squared_error", max_depth=18,
                                 min_samples_leaf=8, max_features=24, bootstrap=False,
                                 random_state=SEED, n_jobs=2)
    forest.fit(x, y)
    forest.set_params(n_jobs=1)
    linear = Ridge(alpha=100., solver="cholesky").fit(x, y)
    del x, y
    baseline = json.loads((GENERAL / "receipt.json").read_text())["folds"]
    readings = [read_target(args.a1, row) for row in baseline]
    standardized = [np.clip((target.x - mean) / spread, -8, 8) for target in readings]
    # Derive source-only predictions for all recordings before any fold-specific adaptation.
    fixed = {label: [model.predict(xx).astype(np.float32) for xx in standardized]
             for label, model in (("nonlinear", forest), ("linear", linear))}
    results = []
    for i, item in enumerate(readings):
        others = [j for j in range(len(readings)) if j != i]
        x_donor = np.concatenate([standardized[j] for j in others])
        arms = {}
        for label, predictions in fixed.items():
            residual = np.concatenate([readings[j].y - predictions[j] for j in others])
            correction = Ridge(alpha=1000., solver="cholesky").fit(x_donor, residual)
            bands = np.clip(predictions[i] + .5 * correction.predict(standardized[i]), low, high)
            arms[label] = score(bands, item, i)
            if label == "nonlinear":
                shuffled = np.arange(len(item.mode))
                for mode in np.unique(item.mode):
                    selected = np.flatnonzero(item.mode == mode)
                    shuffled[selected] = np.random.default_rng([SEED, i, int(mode)]).permutation(selected)
                arms["within_mode_shuffle"] = score(bands[shuffled], item, i)
        reference = baseline[i]["augmented"]["ordered"]["estoi"]
        primary = arms["nonlinear"]["estoi"]
        results.append(dict(target=item.name, adaptation_donors=[readings[j].name for j in others],
                            frames=len(item.mode), stream_sha256=item.stream_sha256, pcm_sha256=item.pcm_sha256,
                            **arms, published_ridge_estoi=reference, gain_vs_previous_ridge=primary - reference,
                            gain_vs_matched_linear=primary - arms["linear"]["estoi"],
                            gain_vs_shuffle=primary - arms["within_mode_shuffle"]["estoi"]))
        print(item.name, "complete", flush=True)
    med = float(np.median([r["nonlinear"]["estoi"] for r in results]))
    gains = {k:float(np.median([r[k] for r in results])) for k in
             ("gain_vs_previous_ridge", "gain_vs_matched_linear", "gain_vs_shuffle")}
    improved = gains["gain_vs_previous_ridge"] >= .03 and gains["gain_vs_matched_linear"] > 0
    qualified = bool(improved and med >= .60 and results[0]["nonlinear"]["estoi"] >= .60 and
                     gains["gain_vs_shuffle"] >= .05 and all(r["gain_vs_shuffle"] > 0 for r in results))
    files = [Path(__file__), HERE / "protocol.md", GENERAL / "receipt.json", GENERAL / "physical_features.py",
             GENERAL / "prepare_korean.py", prior.HERE / "score.py", prior.PREPARER, decoder]
    files.extend(prior.ROOT / "scripts" / name for name in ("evs_direct_acoustics.py", "evs_direct_gains.py",
                 "evs_direct_pulses.py", "evs_direct_subframe_pitch.py", "evs_direct_tbe.py", "received_acoustic_fields.py"))
    record = dict(method="Seoul speech forest and donor-matched linear regression",
                  features=n_features, training_centers=64000, speakers=donors, folds=results,
                  median_primary_estoi=med, median_paired=gains, meaningful_improvement=improved,
                  broadcast_demonstration_eligible=qualified,
                  software={name:version(name) for name in ("numpy", "scipy", "scikit-learn", "pystoi")},
                  hashes={str(file.relative_to(prior.ROOT)):prior.envelope.sha256(file) for file in files})
    args.output.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    work = prior.ROOT / "work/dec01-iq"
    p.add_argument("--seoul", type=Path, default=work / "seoul-speech/prepared")
    p.add_argument("--a1", type=Path, default=work / "issue4-acelp/run1")
    p.add_argument("--output", type=Path, default=HERE / "receipt.json")
    with threadpool_limits(limits=1):
        evaluate(p.parse_args())
