"""Evaluate a nonlinear speech-spectrum estimator on the four known A1 sources."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import warnings

import numpy as np
from pystoi import stoi
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from threadpoolctl import threadpool_limits

from physical_features import FEATURE_DIM, physical_features
from prepare_korean import direct_words, VISIBLE

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis"))
import score as prior

SEED = 20261205


def context(words):
    raw = physical_features(words, np.broadcast_to(VISIBLE, words.shape))
    offsets = np.arange(len(words))[:, None] + np.arange(-2, 3)
    frames = raw[np.clip(offsets, 0, len(words) - 1)]
    return np.concatenate((frames[:, 0], frames[:, 2], frames[:, 4], frames.mean(axis=1)), axis=1)


def extra_examples(manifest, ordinal):
    corpus = json.loads(manifest.read_bytes())
    sizes = np.array([entry["frames"] for entry in corpus["sources"]])
    total = int(sizes.sum())
    rng = np.random.default_rng([SEED, ordinal])
    centers = np.sort(rng.choice(total, min(total, 18000), replace=False))
    features, targets = [], []
    start = 0
    for entry, size in zip(corpus["sources"], sizes, strict=True):
        indices = centers[(start <= centers) & (centers < start + size)] - start
        start += size
        if not indices.size:
            continue
        path = manifest.parent / entry["npz"]
        if prior.envelope.sha256(path) != entry["sha256"]:
            raise ValueError(f"training file does not match manifest: {path}")
        with np.load(path, allow_pickle=False) as archive:
            words, pcm = archive["direct_octets"], archive["pcm"]
        if len(words) != size or len(pcm) != len(words) * prior.HOP or np.any(words[:, ~VISIBLE]):
            raise ValueError(f"invalid projected training source in {path}")
        features.append(context(words)[indices])
        targets.append(prior.spectral_labels(pcm)[indices])
    receipt = dict(manifest_sha256=prior.envelope.sha256(manifest), utterances=len(sizes), frames=total,
                   selected_frames=len(centers), centers_sha256=hashlib.sha256(centers.astype("<i8").tobytes()).hexdigest())
    return np.concatenate(features), np.concatenate(targets), receipt


def development(cached, fold):
    """Read only pinned, clean local DEV streams and reference PCM from the issue-4 replay."""
    block = cached / fold["target"]
    stream, audio = block / "speech.192", block / "clean.pcm"
    if (prior.envelope.sha256(stream) != fold["stream_sha256"]
            or prior.envelope.sha256(audio) != fold["pcm_sha256"]):
        raise ValueError(f"A1 source differs from prior study: {block.name}")
    words = direct_words(stream)
    pcm = np.fromfile(audio, dtype="<i2")
    if len(words) != fold["frames"] or len(pcm) != len(words) * prior.HOP:
        raise ValueError(f"invalid A1 frame count: {block.name}")
    return context(words), prior.spectral_labels(pcm), pcm, words[:, 0]


def score_output(spectrum, target, pcm, ordinal):
    # The existing eSTOI implementation uses machine-epsilon noise. Reset it for paired evaluations.
    np.random.seed(SEED + ordinal)
    score = float(stoi(pcm, prior.synthesize(spectrum, ordinal), prior.RATE, extended=True))
    error = spectrum - target
    centered = error - error.mean(axis=1, keepdims=True)
    return dict(estoi=score, median_shape_rmse_db=float(20 / np.log(10) *
                np.median(np.sqrt((centered * centered).mean(axis=1)))))


def run(args):
    english = extra_examples(args.english, 0)
    korean = extra_examples(args.korean, 1)
    x = np.concatenate([english[0], korean[0]])
    y = np.concatenate([english[1], korean[1]])
    x_mean, x_std = x.mean(axis=0), np.maximum(x.std(axis=0), .05)
    y_mean, y_std = y.mean(axis=0), np.maximum(y.std(axis=0), .001)
    lo, hi = y.min(axis=0), y.max(axis=0)

    def inputs(v):
        return np.clip((v - x_mean) / x_std, -8, 8)

    def targets(v):
        return (v - y_mean) / y_std

    def predict(model, v):
        return np.clip(model.predict(v) * y_std + y_mean, lo, hi)

    x, y = inputs(x), targets(y)
    model = MLPRegressor(hidden_layer_sizes=(128, 64), activation="relu", solver="adam", alpha=.01,
                         batch_size=256, learning_rate_init=.001, random_state=SEED, max_iter=12,
                         warm_start=True, n_iter_no_change=500)
    model.fit(x, y)
    if model.n_iter_ != 12:
        raise ValueError("unexpected pretraining duration")
    sizes = [len(english[0]), len(korean[0])]
    replay_rng = np.random.default_rng([SEED, 2])
    replay = np.r_[replay_rng.choice(sizes[0], 3000, replace=False),
                   sizes[0] + replay_rng.choice(sizes[1], 3000, replace=False)]
    previous = json.loads((HERE.parent / "synthesis/receipt.json").read_bytes())["folds"]
    dev = [development(args.development, fold) for fold in previous]
    norm = [inputs(d[0]) for d in dev]
    records = []
    for i, fold in enumerate(previous):
        donors = [j for j in range(len(dev)) if j != i]
        net = deepcopy(model)
        net.set_params(max_iter=8, learning_rate_init=.00035, random_state=SEED + i + 1)
        # warm_start on a new fit preserves the weights and creates a fresh Adam optimizer.
        net.fit(np.concatenate([x[replay]] + [norm[j] for j in donors]),
                np.concatenate([y[replay]] + [targets(dev[j][1]) for j in donors]))
        if net.n_iter_ != 8:
            raise ValueError("unexpected adaptation duration")
        _, reference, pcm, modes = dev[i]
        predicted = predict(net, norm[i])
        shuffled = predicted.copy()
        for mode in np.unique(modes):
            where = np.flatnonzero(modes == mode)
            shuffler = np.random.default_rng([SEED, 3, i, int(mode)])
            shuffled[where] = predicted[shuffler.permutation(where)]
        scores = {key: score_output(value, reference, pcm, i) for key, value in
                  (("extra_only", predict(model, norm[i])), ("adapted", predicted), ("within_mode_shuffle", shuffled))}
        records.append(dict(target=fold["target"], donors=[previous[j]["target"] for j in donors],
                            frames=fold["frames"], pcm_sha256=fold["pcm_sha256"], stream_sha256=fold["stream_sha256"],
                            prior_ridge_estoi=fold["estoi"]["observed"], **scores))
        print(fold["target"], scores, flush=True)
    ordered = np.array([r["adapted"]["estoi"] for r in records])
    diffs = ordered - [r["within_mode_shuffle"]["estoi"] for r in records]
    scripts = prior.ROOT / "scripts"
    sources = [HERE / "neural-protocol.md", Path(__file__), HERE / "physical_features.py", HERE / "prepare_korean.py",
               HERE.parent / "synthesis/score.py", HERE.parent / "score.py"]
    sources.extend(scripts / name for name in ("evs_direct_tbe.py", "evs_direct_gains.py", "evs_direct_pulses.py",
                                               "evs_direct_subframe_pitch.py", "evs_direct_acoustics.py"))
    hashes = {str(p.relative_to(prior.ROOT)): prior.envelope.sha256(p) for p in sources}
    result = dict(hashes=hashes, raw_features=FEATURE_DIM, context_features=x.shape[1], english=english[2],
                  korean=korean[2], folds=records, median_adapted_estoi=float(np.median(ordered)),
                  median_paired_advantage=float(np.median(diffs)), broadcast_demonstration_eligible=bool(
                      np.median(ordered) >= .60 and ordered[0] >= .60 and np.all(diffs > 0) and np.median(diffs) >= .05))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    work = prior.ROOT / "work/dec01-iq"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--english", type=Path, default=work / "speech-generalization/extra/manifest.json")
    parser.add_argument("--korean", type=Path, default=work / "speech-generalization/fleurs/training/manifest.json")
    parser.add_argument("--development", type=Path, default=work / "issue4-acelp/run1")
    parser.add_argument("--output", type=Path, required=True)
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)  # epoch budgets are set in the protocol
        run(parser.parse_args())
