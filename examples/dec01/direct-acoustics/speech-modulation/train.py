"""Evaluate the predeclared dynamic log-band and auxiliary LPC speech model."""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import warnings

import numpy as np
from pystoi import stoi
from scipy.linalg import solveh_banded
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
GEN = HERE.parent / "speech-generalization"
sys.path.insert(0, str(GEN))
from physical_features import FEATURE_GROUPS, physical_features
from prepare_korean import direct_words, VISIBLE
import neural_spectrum as neural
prior = neural.prior

LPC_PATH = HERE.parent / "lpc-envelope/evaluate.py"
spec = importlib.util.spec_from_file_location("speech_modulation_lpc", LPC_PATH)
lpc = importlib.util.module_from_spec(spec)
affinity = os.sched_getaffinity(0) if hasattr(os, "sched_getaffinity") else None
spec.loader.exec_module(lpc)
if affinity is not None:
    os.sched_setaffinity(0, affinity)
SEED, BANDS = 20261208, prior.BANDS
OFFSETS = (-4, -2, -1, 1, 2, 4)
DELAYS = (1, 4)


def features(words):
    raw = physical_features(words, np.broadcast_to(VISIBLE, words.shape))
    mode_start = FEATURE_GROUPS["word_bits"] + FEATURE_GROUPS["octet_present"]
    positions = np.arange(len(raw))
    eye = np.eye(256, dtype=np.float32)
    short = np.eye(16, dtype=np.float32)
    blocks = [raw, eye[words[:, 2]], eye[words[:, 3]]]
    for col in (5, 6):
        blocks.extend([short[words[:, col] >> 4], short[words[:, col] & 15]])
    repeated = words[:, (0, 2, 3, 5)]
    for offset in OFFSETS:
        neighbor = np.clip(positions + offset, 0, len(raw) - 1)
        blocks.extend([raw[neighbor, mode_start:], repeated == repeated[neighbor]])
    return np.concatenate(blocks, axis=1)


def acoustic_targets(pcm):
    bands = prior.spectral_labels(pcm)
    positions = np.arange(len(bands))
    dynamic = [bands - bands[np.maximum(0, positions - d)] for d in DELAYS]
    shape = lpc.lpc_shapes(pcm)
    shape -= shape.mean(axis=1, keepdims=True)
    return np.concatenate([bands, *dynamic, shape.astype(np.float32)], axis=1)


def external(path, ordinal, expected):
    if prior.envelope.sha256(path) != expected:
        raise ValueError("unexpected external corpus manifest")
    records = json.loads(path.read_text())["sources"]
    count = sum(r["frames"] for r in records)
    n = min(30000, count)
    rng = np.random.default_rng([SEED, ordinal])
    centers = np.sort(rng.choice(count, n, replace=False))
    start = 0
    xs, ys = [], []
    for r in records:
        size = r["frames"]
        lo, hi = np.searchsorted(centers, [start, start + size])
        i = centers[lo:hi] - start
        start += size
        if not len(i):
            continue
        item = path.parent / r["npz"]
        if prior.envelope.sha256(item) != r["sha256"]:
            raise ValueError("external recording hash mismatch")
        with np.load(item, allow_pickle=False) as z:
            words, pcm = z["direct_octets"], z["pcm"]
        if len(words) != size or len(pcm) != size * prior.HOP or np.any(words[:, ~VISIBLE]):
            raise ValueError("invalid direct training projection or PCM")
        xs.append(features(words)[i]); ys.append(acoustic_targets(pcm)[i])
    info = dict(manifest_sha256=expected, recordings=len(records), available_frames=count, centers=n,
                centers_sha256=hashlib.sha256(centers.astype("<i8").tobytes()).hexdigest())
    return np.concatenate(xs), np.concatenate(ys), info


def development(root, fold):
    d = root / fold["target"]
    stream, raw = d / "speech.192", d / "clean.pcm"
    if prior.envelope.sha256(stream) != fold["stream_sha256"] or prior.envelope.sha256(raw) != fold["pcm_sha256"]:
        raise ValueError(f"incorrect development recording: {fold['target']}")
    words = direct_words(stream)
    pcm = np.fromfile(raw, dtype="<i2")
    if len(pcm) != len(words) * prior.HOP or len(words) != fold["frames"]:
        raise ValueError("development duration mismatch")
    return features(words), acoustic_targets(pcm), pcm, words[:, 0]


def trajectory(heads, scales):
    n = len(heads)
    solved = np.zeros((n, BANDS))
    for band in range(BANDS):
        anchor = 1.0 / float(scales[band]) ** 2
        rhs = heads[:, band].astype(np.float64) * anchor
        ab = np.zeros((max(DELAYS) + 1, n))
        ab[0] = anchor
        for i, d in enumerate(DELAYS, start=1):
            k = BANDS * i + band
            weight = 0.75 / float(scales[k]) ** 2
            weighted_delta = heads[d:, k].astype(np.float64) * weight
            ab[0, d:] += weight
            ab[0, :-d] += weight
            ab[d, :-d] -= weight
            rhs[d:] += weighted_delta
            rhs[:-d] -= weighted_delta
        solved[:, band] = solveh_banded(ab, rhs, lower=True, check_finite=False)
    return solved


def centered_rmse_db(estimate, truth):
    error = estimate.astype(np.float64) - truth.astype(np.float64)
    error -= error.mean(axis=1, keepdims=True)
    return float(20. / np.log(10.) * np.median(np.sqrt(np.mean(error ** 2, axis=1))))


def measure(bands, shape, truth, pcm, fold):
    wave = prior.synthesize(bands, fold)
    if not np.isfinite(wave).all() or len(wave) != len(pcm):
        raise ValueError("invalid synthesis or duration")
    np.random.seed(SEED + fold)
    scores = dict(estoi=float(stoi(pcm.astype(np.float64), wave, prior.RATE, extended=True)),
                  centered_spectral_rmse_db=centered_rmse_db(bands, truth[:, :BANDS]),
                  centered_lpc_shape_rmse_db=centered_rmse_db(shape, truth[:, 3*BANDS:]))
    for d in DELAYS:
        obs = np.asarray(bands[d:] - bands[:-d], dtype=np.float64)
        ref = np.asarray(truth[d:, :BANDS] - truth[:-d, :BANDS], dtype=np.float64)
        scores[f"lag{d}_log_band_delta_cosine"] = float(np.sum(obs * ref) / (np.linalg.norm(obs) * np.linalg.norm(ref)))
    return scores


def run(args):
    registered = json.loads((GEN / "neural-result.json").read_text())
    datasets = [external(path, i, registered[language]["manifest_sha256"]) for i,(path, language)
                in enumerate([(args.english, "english"), (args.korean, "korean")])]
    source_info = [d[2] for d in datasets]
    x = np.concatenate([d[0] for d in datasets])
    y = np.concatenate([d[1] for d in datasets])
    del datasets
    x_mean, x_scale = x.mean(axis=0), np.maximum(x.std(axis=0), .10)
    y_mean, y_scale = y.mean(axis=0), np.maximum(y.std(axis=0), .05)
    lo, hi = y[:, :BANDS].min(axis=0), y[:, :BANDS].max(axis=0)
    head_weight = np.ones(y.shape[1], np.float32)
    head_weight[3*BANDS:] = np.sqrt(.5)
    x -= x_mean
    x /= x_scale
    np.clip(x, -6, 6, out=x)
    y -= y_mean
    y /= y_scale
    y *= head_weight
    model = MLPRegressor(hidden_layer_sizes=(192, 96), activation="relu", solver="adam", alpha=.01,
                         batch_size=256, learning_rate_init=.001, random_state=SEED, max_iter=22,
                         warm_start=True, n_iter_no_change=500)
    model.fit(x, y)
    if model.n_iter_ != 22:
        raise ValueError("unexpected pretraining duration")
    print("Pretraining finished", flush=True)
    rng = np.random.default_rng([SEED, 2])
    replay = np.r_[rng.choice(source_info[0]["centers"], 6000, replace=False),
                   source_info[0]["centers"] + rng.choice(source_info[1]["centers"], 6000, replace=False)]
    x_replay, y_replay = x[replay], y[replay]
    del x,y
    prior_folds = json.loads((GEN / "receipt.json").read_text())["folds"]
    data = [development(args.development, r) for r in prior_folds]
    xs = [np.clip((d[0] - x_mean) / x_scale, -6, 6) for d in data]
    ys = [(d[1] - y_mean) / y_scale * head_weight for d in data]
    records = []
    for i,(row,d) in enumerate(zip(prior_folds, data, strict=True)):
        donors = [j for j in range(len(data)) if j != i]
        net = deepcopy(model)
        net.set_params(max_iter=12, learning_rate_init=.00035, random_state=SEED + i + 1)
        net.fit(np.concatenate([x_replay]+[xs[j] for j in donors]), np.concatenate([y_replay]+[ys[j] for j in donors]))
        if net.n_iter_ != 12:
            raise ValueError("unexpected adaptation duration")
        heads = (net.predict(xs[i]) / head_weight) * y_scale + y_mean
        dynamic = np.clip(trajectory(heads, y_scale), lo, hi)
        static = np.clip(heads[:, :BANDS], lo, hi)
        lpc_shape = heads[:, 3*BANDS:]
        order = np.arange(len(dynamic))
        for mode in np.unique(d[3]):
            where = np.flatnonzero(d[3] == mode)
            order[where] = np.random.default_rng([SEED, 3, i, int(mode)]).permutation(where)
        scores = {name:measure(bands, shape, d[1], d[2], i) for name,bands,shape in (
                  ("ordered", dynamic, lpc_shape), ("static_head", static, lpc_shape),
                  ("within_mode_shuffle", dynamic[order], lpc_shape[order]))}
        baseline = row["augmented"]["ordered"]["estoi"]
        records.append(dict(target=row["target"], donors=[prior_folds[j]["target"] for j in donors],
                            frames=row["frames"], pcm_sha256=row["pcm_sha256"], stream_sha256=row["stream_sha256"],
                            predicted_log_bands_sha256=hashlib.sha256(dynamic.astype("<f4").tobytes()).hexdigest(),
                            predicted_lpc_shape_sha256=hashlib.sha256(lpc_shape.astype("<f4").tobytes()).hexdigest(),
                            **scores, augmented_ridge_estoi=baseline, gain_vs_ridge=scores["ordered"]["estoi"]-baseline,
                            gain_vs_shuffle=scores["ordered"]["estoi"]-scores["within_mode_shuffle"]["estoi"]))
        print(row["target"], "complete", flush=True)
    med = float(np.median([r["ordered"]["estoi"] for r in records]))
    gain = float(np.median([r["gain_vs_ridge"] for r in records]))
    advantage = float(np.median([r["gain_vs_shuffle"] for r in records]))
    files=[Path(__file__), HERE/"protocol.md", LPC_PATH, GEN/"physical_features.py", GEN/"prepare_korean.py", GEN/"neural-result.json",
           GEN/"receipt.json", prior.HERE/"score.py", prior.PREPARER]
    files.extend(prior.ROOT/"scripts"/name for name in ("evs_direct_acoustics.py", "evs_direct_gains.py",
                 "evs_direct_pulses.py","evs_direct_subframe_pitch.py","evs_direct_tbe.py","received_acoustic_fields.py"))
    result=dict(english=source_info[0], korean=source_info[1], inputs=xs[0].shape[1], lpc_shape_bands=len(lpc.BAND_IDS),
                folds=records, median_estoi=med, median_paired_gain_over_ridge=gain, median_paired_gain_over_shuffle=advantage,
                meaningful_improvement=gain>=.03, broadcast_demonstration_eligible=bool(gain>=.03 and med>=.60 and
                records[0]["ordered"]["estoi"]>=.60 and advantage>=.05 and all(r["gain_vs_shuffle"]>0 for r in records)),
                hashes={str(f.relative_to(prior.ROOT)):prior.envelope.sha256(f) for f in files})
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    work=prior.ROOT/"work/dec01-iq"
    p.add_argument("--english",type=Path,default=work/"speech-generalization/extra/manifest.json")
    p.add_argument("--korean",type=Path,default=work/"speech-generalization/fleurs/training/manifest.json")
    p.add_argument("--development",type=Path,default=work/"issue4-acelp/run1")
    p.add_argument("--output",type=Path,default=HERE/"receipt.json")
    with threadpool_limits(limits=1),warnings.catch_warnings():
        warnings.simplefilter("ignore",ConvergenceWarning)
        run(p.parse_args())
