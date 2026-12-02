"""Freeze acoustic band estimates from held-out direct-word projections."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from fit import DURATION, HERE, PROTOCOL, RESERVED, prior_weights, read, ridge, ridge_weights, save, training
from physical_features import physical_features

HOLDOUTS_SHA = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'


def get_words(name, work, fold):
    if name in RESERVED:
        folder = work / 'holdouts'
        registry = read(training.checked(folder/'manifest.json', HOLDOUTS_SHA))
        receipt = read(training.checked(folder/name/'manifest.json', registry['receipts'][name]))
        path = folder/name/'projected.npz'
        with np.load(training.checked(path, receipt['files'][path.name]), allow_pickle=False) as z:
            words = z['words']
            np.testing.assert_array_equal(z['observed'], np.broadcast_to(ridge.VISIBLE, (3000,33)))
        return words, dict(projection_sha256=training.digest(path), input_iq_sha256=receipt['files']['challenge.wav'])
    if name in training.WITHHELD:
        folder = training.SEOUL_IQ / name
        path = folder / 'rx/native/direct-slots.npz'
        info, = [r for r in read(training.PRIOR/'seoul-waveform.json')['folds'] if r['speaker']==name]
        training.checked(path, info['projection_sha256'])
        with np.load(path, allow_pickle=False) as z:
            selected = ~np.isin((z['ticks']//3)>>16, [0x0f80,0x0f81])
            if not z['packet_ok'][selected].all() or np.any(np.diff(z['ticks'][selected]) != 1):
                raise ValueError('incomplete original held-out native IQ')
            np.testing.assert_array_equal(z['direct_octet_mask'][selected], np.broadcast_to(ridge.VISIBLE,(600,20,33)))
            words = np.where(ridge.VISIBLE, z['direct_octets'][selected], np.uint8(0)).reshape(-1,33)[:3000]
        return words, dict(projection_sha256=training.digest(path), input_iq_sha256=info['iq_sha256'])
    path = training.A1 / name / 'speech.192'
    training.checked(path, training.A1_PINS[name]['encoded_sha256'])
    return training.direct_words(path), dict(source_stream_sha256=training.digest(path))


def predict(work, out, fold):
    training.checked(HERE/'protocol.md', PROTOCOL)
    fit = read(out/'fit.json')
    if fit['protocol_sha256'] != PROTOCOL or fit['fold'] != fold:
        raise ValueError('unexpected fit')
    initial, mean, scale, reference = prior_weights(fold)
    models = dict(prior=training.params(initial))
    path = out/'weights.npz'
    with np.load(training.checked(path, fit['weights_sha256']), allow_pickle=False) as z:
        np.testing.assert_array_equal(z['mean'], mean)
        np.testing.assert_array_equal(z['scale'], scale)
        for name in ('familiar','diverse'):
            models[name] = training.params({f'intelligibility_{i}':z[f'{name}_{i}'] for i in range(4)})
    weights = ridge_weights(fold, out)
    names = [reference['target']]
    if fold == 0:
        names.extend([*training.WITHHELD,*RESERVED])
    meta = dict(fit_sha256=training.digest(out/'fit.json'), protocol_sha256=PROTOCOL,
                generator_sha256=training.digest(Path(__file__)), sources={})
    for name in names:
        words, source = get_words(name, work, fold)
        if words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8 or words[:,~ridge.VISIBLE].any():
            raise ValueError('invalid blinded word projection')
        base = ridge.predict(words, weights)
        physical = physical_features(words, np.broadcast_to(ridge.VISIBLE, words.shape))
        if name not in RESERVED:
            # Published older 60s Seoul test features contain the original 240s right neighbour.
            path = training.OLDER/'ridge'/f'fold-{fold}'/(name+'.npy')
            original = np.load(path, allow_pickle=False)
            np.testing.assert_array_equal(base[:-1], original[:-1])
            base = original
        x = training.standardize(base, physical, mean, scale)
        bands = {arm:model.forward(x, base)[0] for arm, model in models.items()}
        if name not in RESERVED:
            with np.load(training.WORK/'out'/(name+'.npz'), allow_pickle=False) as old:
                np.testing.assert_array_equal(bands['prior'], old['candidate'])
        mode = words[:,0]
        order = np.arange(len(words))
        rng = np.random.default_rng([20261202,1199,93,fold])
        for k in np.unique(mode):
            group = np.flatnonzero(mode == k)
            order[group] = rng.permutation(group)
        residual = bands['diverse'] - bands['prior']
        bands['shuffled'] = np.clip(bands['prior'] + residual[order], 0, 20)
        target = out/(name+'.npz')
        with target.open('xb') as f:
            np.savez_compressed(f, **bands)
        meta['sources'][name] = dict(frames=len(words), file_sha256=training.digest(target),
                                     direct_words_sha256=sha256(np.ascontiguousarray(words[:,ridge.VISIBLE]).tobytes()).hexdigest(),
                                     **source)
    save(out/'predictions.json', meta)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--fold',type=int,choices=range(4),default=0)
    a = p.parse_args()
    with threadpool_limits(limits=1):
        predict(a.work, a.output, a.fold)
