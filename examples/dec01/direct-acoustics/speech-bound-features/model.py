"""Fit nested linear speech-band residual predictors on preassigned source groups."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / 'intelligibility-training'))
from correction_features import feature_matrix
from fields import feature_extractor, FEATURE_NAMES, GROUPS
from inputs import A1, load_input, fold_sources, donor_mel

PROTOCOL = '05a48ca53d0869093352426b3a9897f2453a7b13e57c99e6dd5e81486b919ae8'
OLD_WIDTH = 315 + 7 * 32
PENALTY = .03


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def array_hash(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


@dataclass
class Source:
    coordinates: np.ndarray
    modes: np.ndarray
    initial: np.ndarray
    design: np.ndarray


def load_source(fold, name, cache):
    row = load_input(fold, name)
    words, coords = row['words'], row['coords']
    # Keep one target-independent acoustic transform per distinct source input and
    # physical state history. A cache hit must match both timelines and the reader.
    key = sha256((array_hash(words) + array_hash(coords) + digest(HERE/'fields.py')).encode()).hexdigest()
    path = cache / (key + '.npy')
    if path.is_file():
        extra = np.load(path, allow_pickle=False)
    else:
        extra = feature_extractor(words, coordinates=coords)
        with path.open('xb') as stream:
            np.save(stream, extra, allow_pickle=False)
    if extra.shape != (len(words), len(FEATURE_NAMES)) or extra.dtype != np.float32 or not np.isfinite(extra).all():
        raise ValueError(f'{name} has invalid direct acoustic features')
    x = np.empty((len(words), OLD_WIDTH + extra.shape[1]), np.float32)
    for lo, hi in row['runs']:
        x[lo:hi, :OLD_WIDTH] = feature_matrix(row['ridge'][lo:hi], row['physical'][lo:hi])
    x[:, OLD_WIDTH:] = extra
    return Source(coords, words[:, 0].copy(), row['ridge'], x)


def selections():
    full = np.arange(OLD_WIDTH + len(FEATURE_NAMES))
    old = full[:OLD_WIDTH]
    extra = full[OLD_WIDTH:]
    arms = dict(baseline=old, augmented=full)
    if set(GROUPS) != {'pitch', 'gain', 'lsf', 'residual'}:
        raise ValueError('unexpected registered ACELP field groups')
    groups = [extra[g] for g in GROUPS.values()]
    np.testing.assert_array_equal(np.sort(np.concatenate(groups)), extra)
    for k, which in GROUPS.items():
        arms[k] = np.r_[old, extra[which]]
    return arms


def normalize(x, mean, scale):
    return np.clip((x.astype(np.float64) - mean) / scale, -6, 6)


def within_mode(modes):
    order = np.arange(len(modes))
    rng = np.random.default_rng([20261204, 231])
    for value in np.unique(modes):
        ix = np.flatnonzero(modes == value)
        order[ix] = rng.permutation(ix)
    np.testing.assert_array_equal(modes, modes[order])
    return order


def fit(work, fold):
    if digest(HERE/'protocol.md') != PROTOCOL:
        raise ValueError('study protocol changed')
    work.mkdir(parents=True, exist_ok=True)
    cache = work/'fields'
    cache.mkdir(exist_ok=True)
    donors, tests = fold_sources(fold)
    source_weight = {s: .5 / sum((t in A1) == (s in A1) for t in donors) for s in donors}
    sources = {s: load_source(fold, s, cache) for s in donors}
    d = OLD_WIDTH + len(FEATURE_NAMES)
    mean = np.zeros(d)
    second = np.zeros(d)
    for name, src in sources.items():
        x = src.design.astype(np.float64)
        mean += source_weight[name] * x.mean(axis=0)
        second += source_weight[name] * np.mean(x*x, axis=0)
    scale = np.maximum(np.sqrt(np.maximum(0, second - mean*mean)), .1)
    gram = np.zeros((d, d))
    cross = np.zeros((d, 32))
    center = np.zeros(d)
    intercept = np.zeros(32)
    provenance = {}
    for name, src in sources.items():
        weight = source_weight[name] / len(src.initial)
        x = normalize(src.design, mean, scale)
        target = donor_mel(fold, name)
        if target.shape != src.initial.shape or not np.isfinite(target).all():
            raise ValueError(f'{name} bad donor mel reference')
        y = target.astype(np.float64) - src.initial
        gram += weight * (x.T @ x)
        cross += weight * (x.T @ y)
        center += weight * x.sum(axis=0)
        intercept += weight * y.sum(axis=0)
        provenance[name] = dict(frames=len(y), source_weight=source_weight[name], design_sha256=array_hash(src.design),
                                ridge_sha256=array_hash(src.initial), target_sha256=array_hash(target))
    del sources
    gram -= np.outer(center, center)
    cross -= np.outer(center, intercept)
    gram.flat[::d+1] += PENALTY
    arms = selections()
    weights = {k: solve(gram[np.ix_(ix, ix)], cross[ix], assume_a='pos') for k, ix in arms.items()}
    out = work / f'fold-{fold}'
    out.mkdir(exist_ok=False)
    np.savez_compressed(out/'weights.npz', mean=mean, scale=scale, center=center, intercept=intercept, **weights)
    predictions = {}
    for name in tests:
        src = load_source(fold, name, cache)
        x = normalize(src.design, mean, scale) - center
        def predict(features, beta):
            return np.clip(src.initial + intercept + features @ beta, 0, 20).astype(np.float32)
        bands = {k: predict(x[:, ix], weights[k]) for k, ix in arms.items()}
        order = within_mode(src.modes)
        x[:, OLD_WIDTH:] = x[order, OLD_WIDTH:]
        bands['shuffle'] = predict(x, weights['augmented'])
        path = out/(name+'.npz')
        np.savez_compressed(path, coordinates=src.coordinates, mode=src.modes, ridge=src.initial, **bands)
        predictions[name] = dict(frames=len(x), rows_shuffled=int(np.sum(order!=np.arange(len(x)))), design_sha256=array_hash(src.design), prediction_file_sha256=digest(path))
    report = dict(fold=fold, donors=provenance, test=predictions, weights_sha256=digest(out/'weights.npz'),
                  columns={k:len(ix) for k,ix in arms.items()}, protocol_sha256=PROTOCOL,
                  code_sha256={k:digest(HERE/k) for k in ('model.py','fields.py','inputs.py')})
    (out/'fit.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(f'Fold {fold} saved frozen held-out predictions for {", ".join(tests)}', flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--fold', type=int, choices=range(4), required=True)
    a=p.parse_args()
    fit(a.work, a.fold)
