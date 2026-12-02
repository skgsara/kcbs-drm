"""Correct 19 low frequency speech bands using nearest donor acoustic states."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
DURATION = HERE.parent / 'speech-donor-duration'
sys.path.insert(0, str(DURATION))
import train_duration as train
import later_ridge as ridge
from inputs import SEOUL_PINS

CENTERS = np.arange(2410, 11990, 2)
ARMS = ('baseline', 'constant', 'linear', 'neighbors', 'shuffled')


def spectral_state(base, physical, net):
    x = train.standardize(base, physical, net['mean'], net['scale'])
    h = np.tanh(x @ net['candidate_0'] + net['candidate_1'])
    output = np.clip(base + 2 * np.tanh((h @ net['candidate_2'] + net['candidate_3']) / 2), 0, 20)
    centers = np.arange(len(output))
    diff = output[np.minimum(centers + 2, len(output)-1), :19] - output[np.maximum(centers - 2, 0), :19]
    return output, np.column_stack([h, output[:, :19], diff])


def donor_table(fold, net, ridge_weights):
    rows, residuals, shuffled, provenance = [], [], [], {}
    for i, name in enumerate(ridge.DONORS):
        path = train.ROOT / 'work/dec01-iq/seoul-temporal/features' / (name + '.npz')
        pin = SEOUL_PINS[name]
        train.checked(path, pin['sha256'])
        stream = ridge.BEFORE / name / 'speech.192'
        train.checked(stream, pin['stream_sha256'])
        words = train.direct_words(stream)
        base = ridge.predict(words, ridge_weights)
        with np.load(path, allow_pickle=False) as z:
            np.testing.assert_array_equal(words[:,0], z['octets'][:,0])
            current, state = spectral_state(base, z['continuous'], net)
            labels = z['bands'][CENTERS,:19] - current[CENTERS,:19]
        original = train.OLDER / 'ridge' / f'fold-{fold}' / (name + '.npy')
        np.testing.assert_array_equal(base[:2400], np.load(original, allow_pickle=False))
        modes = words[CENTERS,0]
        rng = np.random.default_rng([20261202, 1127, i])
        order = np.arange(len(labels))
        for mode in np.unique(modes):
            group = np.flatnonzero(modes == mode)
            order[group] = rng.permutation(group)
        rows.append(state[CENTERS])
        residuals.append(labels)
        shuffled.append(labels[order])
        provenance[name] = dict(encoded_sha256=pin['stream_sha256'], labels_features_sha256=pin['sha256'])
    x = np.vstack(rows).astype(float)
    residuals, shuffled = np.vstack(residuals), np.vstack(shuffled)
    center = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), .1)
    x = (x-center)/scale
    e, v = np.linalg.eigh(x.T @ x / len(x))
    basis = v[:,-16:] / np.sqrt(e[-16:])
    embedding = x @ basis
    linear = np.linalg.solve(embedding.T @ embedding + .01 * len(x) * np.eye(16), embedding.T @ residuals)
    arrays = dict(center=center, scale=scale, basis=basis, embedding=embedding, residuals=residuals,
                  shuffled=shuffled, bias=residuals.mean(axis=0), linear=linear)
    return arrays, provenance


def correct(base, state, params, tree):
    query = ((state - params['center'])/params['scale']) @ params['basis']
    _, indices = tree.query(query, k=32, workers=2)
    updates = dict(constant=params['bias'], linear=query @ params['linear'] + params['bias'],
                   neighbors=params['residuals'][indices].mean(axis=1), shuffled=params['shuffled'][indices].mean(axis=1))
    result = dict(baseline=base)
    for name, update in updates.items():
        bands = base.copy()
        bands[:,:19] = np.clip(base[:,:19] + np.clip(.5 * update,-1,1),0,20)
        result[name] = bands
    return result


def fit(fold, out):
    registry = json.loads((ridge.OLD / 'manifest.json').read_bytes())
    if ridge.digest(ridge.OLD / 'manifest.json') != ridge.REGISTERED:
        raise ValueError('different original training inventory')
    weights, _ = ridge.fit_or_load(fold, out, registry)
    training = json.loads((DURATION/'training.json').read_bytes())['folds'][fold]
    if set(ridge.DONORS) & set(train.WITHHELD) or not set(ridge.DONORS).issubset(training['donor_ids']):
        raise ValueError('donor or withheld cohort differs')
    fit_path = train.WORK / 'out' / f'weights-{fold}.npz'
    train.checked(fit_path, training['continued_weights_sha256'])
    result = dict(fold=fold, model_sha256=train.digest(fit_path), protocol_sha256=train.digest(HERE/'protocol.md'),
                  generator_sha256=train.digest(Path(__file__)), centers_per_donor=len(CENTERS), predictions={})
    with np.load(fit_path, allow_pickle=False) as net:
        params, result['donors'] = donor_table(fold, net, weights)
        table = out / f'table-{fold}.npz'
        with table.open('xb') as f:
            np.savez_compressed(f, **params)
        result['table_sha256'] = train.digest(table)
        tree = cKDTree(params['embedding'])
        targets = [training['target']] + (list(train.WITHHELD) if fold == 0 else [])
        for name in targets:
            base = np.load(train.OLDER/'ridge'/f'fold-{fold}'/(name+'.npy'),allow_pickle=False)
            physical = train.direct_input(name,len(base),train.SEOUL_IQ)
            starting, state = spectral_state(base, physical, net)
            candidate = train.WORK/'out'/(name+'.npz')
            with np.load(candidate, allow_pickle=False) as z:
                np.testing.assert_array_equal(z['candidate'], starting)
            predictions = correct(starting,state,params,tree)
            path=out/(name+'.npz')
            with path.open('xb') as f:
                np.savez_compressed(f, **predictions)
            result['predictions'][name] = dict(frames=len(base),sha256=train.digest(path),baseline_sha256=train.digest(candidate))
    with (out/f'fold-{fold}.json').open('x') as f:
        f.write(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fold', type=int, choices=range(4))
    parser.add_argument('output', type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=1):
        fit(args.fold,args.output)
