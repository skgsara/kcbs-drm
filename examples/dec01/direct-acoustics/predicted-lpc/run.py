"""Predict only the continuous low-band LPC shape used in the adjacent speech diagnostic."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from pystoi import stoi
from scipy.linalg import solve
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
NEURAL = HERE.parent / "speech-generalization"
LPC = HERE.parent / "lpc-envelope"
sys.path[:0] = [str(NEURAL), str(HERE.parents[3] / "scripts")]
# The sibling LPC diagnostic itself imports the pulse study's evaluate module.
spec = importlib.util.spec_from_file_location("shape_diagnostic", LPC / "evaluate.py")
lpc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lpc)
import neural_spectrum as neural

prior = neural.prior
digest = prior.envelope.sha256


def response(pcm):
    bands = lpc.lpc_shapes(pcm)
    return bands - bands.mean(axis=1, keepdims=True)


def supplement(manifest, ordinal, pinned):
    corpus = json.loads(manifest.read_bytes())
    entries = corpus["sources"]
    total = sum(entry["frames"] for entry in entries)
    if digest(manifest) != pinned["manifest_sha256"] or total != pinned["frames"]:
        raise ValueError("public corpus manifest changed")
    rng = np.random.default_rng([neural.SEED, ordinal])
    centers = np.sort(rng.choice(total, min(total, 18000), replace=False))
    if lpc.digest(centers, "<i8") != pinned["centers_sha256"]:
        raise ValueError("training centers changed")
    x, y = [], []
    offset = 0
    for entry in entries:
        size = entry["frames"]
        sample = centers[(centers >= offset) & (centers < offset + size)] - offset
        offset += size
        if not len(sample):
            continue
        path = manifest.parent / entry["npz"]
        if digest(path) != entry["sha256"]:
            raise ValueError(f"training record mismatch in {path}")
        with np.load(path, allow_pickle=False) as archive:
            words, pcm = archive["direct_octets"], archive["pcm"]
        if len(words) != size or len(pcm) != size * prior.HOP or np.any(words[:, ~neural.VISIBLE]):
            raise ValueError("invalid public record")
        x.append(neural.context(words)[sample])
        y.append(response(pcm)[sample])
    return np.concatenate(x), np.concatenate(y)


def a1_sources(cache, folds):
    sources, features, labels, modes = [], [], [], []
    for fold in folds:
        folder = cache / fold["target"]
        stream, signal = folder / "speech.192", folder / "clean.pcm"
        if digest(stream) != fold["stream_sha256"] or digest(signal) != fold["pcm_sha256"]:
            raise ValueError("cached local A1 source does not match its pinned identity")
        words = neural.direct_words(stream)
        pcm = np.fromfile(signal, "<i2")
        if len(words) != fold["frames"] or len(pcm) != len(words) * prior.HOP or np.any(words[:, ~neural.VISIBLE]):
            raise ValueError("invalid A1 source")
        source = prior.Source(fold["target"], prior.acoustic_features(words, np.broadcast_to(neural.VISIBLE, words.shape)),
                              prior.spectral_labels(pcm), pcm, {k: fold[k] for k in ("source_sha256", "stream_sha256", "pcm_sha256")})
        sources.append(source)
        features.append(neural.context(words))
        labels.append(response(pcm))
        modes.append(words[:, 0])
    return sources, features, labels, modes


def moments(x, y, mean, scale):
    # Sufficient statistics let all four folds reuse their external training data.
    cols = x.shape[1]
    gram = np.zeros((cols, cols))
    cross = np.zeros((cols, y.shape[1]))
    summed = np.zeros(cols)
    for start in range(0, len(x), 512):
        batch = np.clip((x[start:start+512].astype(np.float64) - mean) / scale, -8, 8)
        gram += batch.T @ batch
        cross += batch.T @ y[start:start+512]
        summed += batch.sum(axis=0)
    return (gram, cross, summed, y.sum(axis=0), len(x))


def prediction(parts, x, mean, scale, minimum, maximum):
    gram, cross, sx, sy, n = [sum(v) for v in zip(*parts, strict=True)]
    gram -= np.outer(sx, sx) / n
    cross -= np.outer(sx, sy) / n
    gram.flat[::len(gram)+1] += 500.
    coef = solve(gram, cross, assume_a="pos")
    batch = np.clip((x.astype(np.float64) - mean) / scale, -8, 8)
    return np.clip((batch - sx / n) @ coef + sy / n, minimum, maximum)


def evaluate(args):
    registered = json.loads((NEURAL / "neural-result.json").read_bytes())
    checks = (NEURAL / "neural_spectrum.py", NEURAL / "physical_features.py", NEURAL / "prepare_korean.py")
    if any(digest(path) != registered["hashes"][str(path.relative_to(prior.ROOT))] for path in checks):
        raise ValueError("frozen physical feature preparation changed")
    corpora = [supplement(path, i, registered[key])
               for i,(path,key) in enumerate(((args.english,"english"), (args.korean,"korean")))]
    public_x = np.concatenate([x for x, _ in corpora])
    public_y = np.concatenate([y for _, y in corpora])
    del corpora
    mean = public_x.mean(axis=0, dtype=np.float64)
    scale = np.maximum(public_x.std(axis=0, dtype=np.float64), .05)
    external = moments(public_x, public_y, mean, scale)
    del public_x
    previous = json.loads((HERE.parent / "band-resynthesis/result.json").read_bytes())["folds"]
    oracle = json.loads((LPC / "result.json").read_bytes())["folds"]
    sources, feats, targets, modes = a1_sources(args.development, previous)
    stats = [moments(x,y,mean,scale) for x,y in zip(feats,targets,strict=True)]
    records = []
    for i,(fold,diagnostic) in enumerate(zip(previous, oracle, strict=True)):
        target = sources[i]
        if target.name != diagnostic["target"] or any(target.hashes[k] != diagnostic[k] for k in target.hashes):
            raise ValueError("oracle diagnostic uses a different reference")
        others = [j for j in range(len(sources)) if j != i]
        bands = lpc.predict_spectra([sources[j] for j in others], target.inputs)
        band_hash = lpc.digest(bands,"<f4")
        if band_hash != fold["predicted"]["band_f32le_sha256"]:
            raise ValueError("original predicted spectra changed")
        donor_y = [public_y] + [targets[j] for j in others]
        lo = np.min([y.min(axis=0) for y in donor_y],axis=0)
        hi = np.max([y.max(axis=0) for y in donor_y],axis=0)
        predicted = prediction([external] + [stats[j] for j in others], feats[i], mean, scale, lo, hi)
        # Only the ordered shape is permuted. Energy, high bins and noise phases retain their frame indices.
        shuffled = predicted.copy()
        for mode in np.unique(modes[i]):
            positions = np.flatnonzero(modes[i] == mode)
            rng = np.random.default_rng([neural.SEED,3,i,int(mode)])
            shuffled[positions] = predicted[rng.permutation(positions)]
        info = {}
        for name, shapes in (("ordered", predicted), ("within_mode_shuffle", shuffled)):
            waves, errors = lpc.render(bands, shapes, i)
            baseline_wave = lpc.digest(waves["predicted"],"<f8")
            if baseline_wave != fold["predicted"]["baseline_f64le_sha256"]:
                raise ValueError("baseline waveform changed")
            np.random.seed(20261201 + i)
            score = float(stoi(target.pcm.astype(np.float64), waves["aligned"], prior.RATE, extended=True))
            info[name] = dict(estoi=score, shape_sha256=lpc.digest(shapes,"<f8"), waveform_sha256=lpc.digest(waves["aligned"],"<f8"),
                              max_relative_power_error=errors["aligned"])
            del waves
        base = diagnostic["estoi"]["predicted"]
        true_shape = diagnostic["estoi"]["aligned"]
        records.append(dict(target=target.name, donors=[sources[j].name for j in others], **target.hashes,
                            frames=len(bands), public_training_frames=len(public_y),
                            donor_frames=sum(len(targets[j]) for j in others), band_sha256=band_hash,
                            baseline_wave_sha256=baseline_wave, baseline_estoi=base, true_shape_estoi=true_shape,
                            **info, gain_over_baseline=info["ordered"]["estoi"]-base,
                            gain_over_shuffle=info["ordered"]["estoi"]-info["within_mode_shuffle"]["estoi"]))
        print(target.name, base, info["ordered"]["estoi"], info["within_mode_shuffle"]["estoi"], true_shape, flush=True)
    ordered = [r["ordered"]["estoi"] for r in records]
    med = float(np.median(ordered))
    advantage = float(np.median([r["gain_over_shuffle"] for r in records]))
    eligible = med >= .60 and ordered[0] >= .60 and advantage >= .05 and all(
        r["gain_over_baseline"] > 0 and r["gain_over_shuffle"] > 0 for r in records)
    files = [Path(__file__), HERE/"protocol.md", LPC/"evaluate.py", LPC/"result.json", *checks,
             NEURAL/"neural-result.json", HERE.parent/"band-resynthesis/result.json"]
    result = dict(raw_features=neural.FEATURE_DIM, context_columns=len(mean), shape_bands=len(lpc.BAND_IDS),
                  english=registered["english"], korean=registered["korean"], folds=records,
                  median_ordered_estoi=med, median_shuffle_estoi=float(np.median([r["within_mode_shuffle"]["estoi"] for r in records])),
                  median_paired_gain_over_shuffle=advantage, broadcast_demonstration_eligible=eligible,
                  hashes={str(f.relative_to(prior.ROOT)):digest(f) for f in files})
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with args.output.open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    work = prior.ROOT / "work/dec01-iq"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--english", type=Path, default=work/"speech-generalization/extra/manifest.json")
    parser.add_argument("--korean", type=Path, default=work/"speech-generalization/fleurs/training/manifest.json")
    parser.add_argument("--development", type=Path, default=work/"issue4-acelp/run1")
    parser.add_argument("--output", type=Path, required=True)
    with threadpool_limits(limits=1):
        evaluate(parser.parse_args())
