"""A source-balanced, closed-form regression of the observable coarse spectrum."""
from pathlib import Path

import numpy as np
from scipy import linalg, sparse

import common as c


def features(words):
    if (words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8 or words[:, ~c.VISIBLE].any()):
        raise ValueError('Expected a contiguous stream of direct-only words')
    n = len(words)
    row = np.arange(n)
    ids = [words[:, 0].astype(np.int32)]
    width = 256
    for j in np.flatnonzero(c.VISIBLE)[1:]:
        for val in (words[:, j] >> 4, words[:, j] & 15):
            ids.append(width + val.astype(np.int32))
            width += 16
    columns = np.column_stack(ids)
    hot = sparse.csr_matrix((np.ones(columns.size), columns.ravel(), np.arange(n + 1) * len(ids)), shape=(n, width))
    around = .5 * (hot[np.maximum(row - 1, 0)] + hot[np.minimum(row + 1, n - 1)])
    cats = sparse.hstack((hot, around), format='csr')
    _, physical = c.classifier.frames(words)
    ok = np.isfinite(physical)
    values = np.where(ok, physical, 0.)
    first, stop = np.maximum(row - 2, 0), np.minimum(row + 3, n)
    number = c.classifier.window_sum(ok, first, stop)
    local = c.classifier.ratio(c.classifier.window_sum(values, first, stop), number)
    dense = np.column_stack((c.classifier.features(words), values, ok, local, number / (stop - first)[:, None]))
    if not np.isfinite(dense).all() or dense.shape != (n, 386):
        raise ValueError('Bad direct feature width or value')
    return cats, dense


def transform(dense, model):
    z = np.clip((dense - model['mean']) / model['scale'], -5., 5.)
    hidden = np.tanh(z @ model['random_coeff'] + model['random_bias'])
    return np.column_stack((z, hidden))


def training_rows(path):
    with np.load(path, allow_pickle=False) as z:
        words, stock = z['words'], z['stock']
    active = np.mean((stock.astype(float) / 32768.) ** 2, axis=1) > 1.e-6
    cats, continuous = features(words)
    mag = np.abs(np.fft.rfft(stock[active] * c.old.WINDOW, axis=1))[:, 1:160]
    target = np.log1p(mag) @ c.old.U
    return cats[active], continuous[active], target


def fit(arrays, donors):
    nsrc = len(donors)
    zmean = sum(arrays[name][1].mean(axis=0) for name in donors) / nsrc
    zvar = sum(((arrays[name][1] - zmean) ** 2).mean(axis=0) for name in donors) / nsrc
    rng = np.random.default_rng(2026120267)
    p = len(zmean)
    weights = dict(mean=zmean, scale=np.maximum(.1, np.sqrt(zvar)),
                   random_coeff=rng.standard_normal((p, 256)) / np.sqrt(p), random_bias=.5 * rng.standard_normal(256))
    width = arrays[donors[0]][0].shape[1]
    full = width + p + 256
    gram = np.zeros((full, full))
    cross = np.zeros((full, c.old.U.shape[1]))
    s_x, s_y = np.zeros(full), np.zeros(c.old.U.shape[1])
    for name in donors:
        cat, continuous, target = arrays[name]
        dense = transform(continuous, weights)
        w = 1200. / len(target)
        gram[:width, :width] += w * (cat.T @ cat).toarray()
        gram[:width, width:] += w * (cat.T @ dense)
        gram[width:, width:] += w * (dense.T @ dense)
        cross[:width] += w * (cat.T @ target)
        cross[width:] += w * (dense.T @ target)
        s_x[:width] += w * np.asarray(cat.sum(axis=0)).ravel()
        s_x[width:] += w * dense.sum(axis=0)
        s_y += w * target.sum(axis=0)
    total_weight = 1200 * nsrc
    gram[width:, :width] = gram[:width, width:].T
    gram -= np.outer(s_x, s_x / total_weight)
    cross -= np.outer(s_x, s_y / total_weight)
    gram.flat[::full + 1] += 64.
    weights['coeff'] = linalg.solve(gram, cross, assume_a='pos')
    weights['intercept'] = (s_y - s_x @ weights['coeff']) / total_weight
    if not np.isfinite(weights['coeff']).all():
        raise ValueError('Nonfinite model')
    return weights


def predict(cat, continuous, weights):
    end_cat = cat.shape[1]
    projected = (cat @ weights['coeff'][:end_cat] + transform(continuous, weights) @ weights['coeff'][end_cat:]
                 + weights['intercept'])
    return projected @ c.old.U.T


def train(out, donor_dir):
    c.registrations()
    registry = c.read(donor_dir / 'manifest.json')
    if set(registry['sources']) != set(c.ALL) or registry['protocol_sha256'] != c.PROTOCOL:
        raise ValueError('Unregistered donor cohort')
    arrays = {}
    for name in c.ALL:
        entry = registry['sources'][name]
        arrays[name] = training_rows(c.checked(donor_dir / entry['file'], entry['sha256']))
    out.mkdir(parents=True, exist_ok=True)
    fits = {}
    for fold in range(4):
        omitted = c.A1[fold] if fold < 3 else None
        for arm, roster in [('three', c.A1), ('candidate', c.ALL)]:
            donors = [name for name in roster if name != omitted]
            weights = fit(arrays, donors)
            file = out / f'{fold}-{arm}.npz'
            with file.open('xb') as handle:
                np.savez_compressed(handle, **weights)
            fits[file.stem] = dict(sha256=c.digest(file), donors=donors, active_word_counts={name: len(arrays[name][2]) for name in donors})
            print('Fitted', file.stem, flush=True)
    c.save(out/'manifest.json', dict(protocol_sha256=c.PROTOCOL, code_sha256=c.digest(Path(__file__)),
           common_sha256=c.digest(Path(c.__file__)), input_sha256=c.digest(donor_dir/'manifest.json'), fits=fits))


if __name__ == '__main__':
    import argparse
    from threadpoolctl import threadpool_limits
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=c.WORK/'models')
    parser.add_argument('--donors', type=Path, default=c.WORK/'donors')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        train(args.out, args.donors)
