"""Fit matched continuations on fresh recordings of familiar and new interviewees."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
DURATION = HERE.parent / 'speech-donor-duration'
sys.path.insert(0, str(DURATION))
import train_duration as training
import later_ridge as ridge

PROTOCOL = '272ae7f38db831c8e4369604b00f1a32fb9330830353d9e9bc87b5796d699682'
FAMILIAR = ('s01','s06','s12','s16','s21','s26','s31','s37')
DIVERSE = ('s03','s08','s13','s18','s23','s28','s33','s38')
RESERVED = ('s05','s10','s15','s20','s25','s30','s35','s40')


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open('x') as f:
        f.write(json.dumps(data, indent=2, allow_nan=False) + '\n')


def prior_weights(fold):
    path = training.WORK / 'out' / f'weights-{fold}.npz'
    info = read(DURATION / 'training.json')['folds'][fold]
    training.checked(path, info['continued_weights_sha256'])
    with np.load(path, allow_pickle=False) as z:
        tensors = {f'intelligibility_{i}':z[f'candidate_{i}'] for i in range(4)}
        return tensors, z['mean'], z['scale'], info


def ridge_weights(fold, out):
    path = ridge.OLD / 'manifest.json'
    training.checked(path, ridge.REGISTERED)
    weights, _ = ridge.fit_or_load(fold, out, read(path))
    return weights


def anchors(fold, target, mean, scale):
    fit = read(training.OLDER / 'models' / f'fold-{fold}.json')
    donors = [name for name in training.A1_PINS if name != target]
    if fit['target'] != target or len(donors) != 3:
        raise ValueError('different A1 fold')
    result = []
    for name in donors:
        path = training.OLDER / 'ridge' / f'fold-{fold}' / (name + '.npy')
        base = np.load(training.checked(path, fit['donors'][name]['ridge_sha256']), allow_pickle=False)
        mel, octave = training.donor_targets(name, len(base))
        x = training.standardize(base, training.direct_input(name), mean, scale)
        result.append(training.make_donor(x, base, mel, octave))
    return donors, result


def interviews(work, names, weights, mean, scale):
    result, provenance = [], {}
    for name in names:
        directory = work / 'donors' / name
        manifest = directory / 'manifest.json'
        data = read(manifest)
        path = directory / 'features.npz'
        training.checked(path, data['files']['features.npz'])
        with np.load(path, allow_pickle=False) as z:
            words = z['words']
            np.testing.assert_array_equal(z['coords'], np.arange(12000, 24000))
            if words.shape != (12000,33) or words[:,~ridge.VISIBLE].any():
                raise ValueError('incomplete training excerpt or incorrect visible columns')
            base = ridge.predict(words, weights)
            x = training.standardize(base, z['physical'], mean, scale)
            result.append(training.make_donor(x, base, z['mel'], z['octave']))
        provenance[name] = dict(manifest_sha256=training.digest(manifest), feature_file_sha256=training.digest(path))
    return result, provenance


def schedules(english, fold):
    block = training.BLOCK
    korean = [(i, start) for i in range(8) for start in range(0, 12000, block)]
    original = [(8+i, start) for i, rec in enumerate(english) for start in range(0, len(rec.x)-block+1, block)]
    for epoch in range(6):
        rng = np.random.default_rng([20261202, 1199, fold, epoch])
        blocks = korean + [original[i] for i in rng.integers(len(original), size=500)]
        rng.shuffle(blocks)
        yield blocks


def fit(work, out, fold):
    training.checked(HERE / 'protocol.md', PROTOCOL)
    independent = set(training.WITHHELD) | set(RESERVED)
    if (independent & (set(FAMILIAR)|set(DIVERSE)) or not set(FAMILIAR) <= set(training.SEOUL_DONORS)
            or set(DIVERSE) & set(training.SEOUL_DONORS)):
        raise ValueError('training and withheld speaker identities overlap')
    out.mkdir(parents=True, exist_ok=False)
    initial, mean, scale, previous = prior_weights(fold)
    weights = ridge_weights(fold, out)
    names, english = anchors(fold, previous['target'], mean, scale)
    arrays = dict(mean=mean, scale=scale)
    receipt = dict(fold=fold, target=previous['target'], protocol_sha256=PROTOCOL, generator_sha256=training.digest(Path(__file__)),
                   starting_weights_sha256=previous['continued_weights_sha256'], shared_original_donors=names, arms={})
    for arm, ids in (('familiar',FAMILIAR), ('diverse',DIVERSE)):
        korean, inputs = interviews(work, ids, weights, mean, scale)
        records = korean + english
        model = training.params(initial)
        epochs = []
        for epoch, blocks in enumerate(schedules(english, fold)):
            rate = .00025 if epoch < 4 else .00010
            loss = 0.
            for start in range(0,len(blocks),16):
                selected = [(records[i], first) for i, first in blocks[start:start+16]]
                loss += len(selected) * training.update(model, selected, rate)
            epochs.append(dict(epoch=epoch+1, blocks=len(blocks), mean_loss=loss/len(blocks),
                               order_sha256=sha256(np.array(blocks,dtype='<i4').tobytes()).hexdigest()))
            print(f'{arm} fold {fold} epoch {epoch+1} loss {loss/len(blocks):.5f}', flush=True)
        if model.step != 6*157:
            raise ValueError('unexpected update budget')
        arrays.update({f'{arm}_{i}':v for i,v in enumerate(model.weights)})
        receipt['arms'][arm] = dict(donors=list(ids), receipts=inputs, epochs=epochs, updates=model.step)
        del records, korean
    path = out / 'weights.npz'
    with path.open('xb') as f:
        np.savez_compressed(f, **arrays)
    receipt['weights_sha256'] = training.digest(path)
    save(out / 'fit.json', receipt)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--fold', type=int, choices=range(4), default=0)
    a = p.parse_args()
    with threadpool_limits(limits=1):
        fit(a.work, a.output, a.fold)
