"""Seal complete music estimates using received words and fixed donor coefficients."""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import common as c
import model


def input_for(name):
    if name.startswith('montage-'):
        variant = name[-1]
        seal = c.read(c.checked(c.MONTAGE/'seal.json', 'd3a38bb2619c470e7f717e27347cdaf0c16e3539d470299748356969306f8ac7'))
        r = seal['variants'][variant]
        base = c.MONTAGE/variant
        c.checked(base/'challenge.wav', r['iq_sha256'])
        source = c.checked(base/'rx/direct-slots.npz', r['native_direct_sha256'])
        c.checked(base/'rx/signalling.json', r['native_signalling_sha256'])
        with np.load(source, allow_pickle=False) as z:
            ticks = z['ticks']
            guards = (ticks//3) >> 16
            if not all(np.any(guards == k) for k in (0x0f80, 0x0f81)):
                raise ValueError('Missing authored transport guards')
            good = ~np.isin(guards, [0x0f80, 0x0f81])
            mask = z['direct_octet_mask'][good]
            words = np.where(mask, z['direct_octets'][good], np.uint8(0)).reshape(-1, 33)
            if not z['packet_ok'][good].all() or not np.array_equal(mask, np.broadcast_to(c.VISIBLE, mask.shape)):
                raise ValueError('Incomplete programme reception')
            coords = (20*ticks[good, None] + np.arange(20)).ravel().astype('<i8')
        if np.any(np.diff(coords) != 1) or c.raw(words) != r['arrays_sha256']['words'] or c.raw(coords) != r['arrays_sha256']['coords']:
            raise ValueError('Authored native timeline changed')
        bands = c.released._predict_bands(words, c.released.load_model())[1]
        sel = np.ones(len(coords), bool)
        return coords, words, bands, sel, r['arrays_sha256']['music'], dict(iq_sha256=r['iq_sha256'], native_sha256=r['native_direct_sha256'])

    fold = str(c.A1.index(name)) if name in c.A1 else 'rf'
    original = c.read(c.checked(c.PRIOR/'input/manifest.json', c.old.INPUT_SHA))
    entry = next(e for e in original['predictions'] if e['source'] == name and e['fold'] == fold)
    with np.load(c.checked(c.PRIOR/'input'/entry['file'], entry['sha256']), allow_pickle=False) as z:
        words, coords, sel = z['words'], z['coords'], z['score_mask']
    scope = dict(known_input_sha256=entry['sha256'])
    if name not in c.A1:
        dirname = c.PRIOR/'input/radio-reproduction'/f'rf-{name}/transport'
        iq_pin, native_pin = c.old.receiver.PROJECTIONS[name]
        c.checked(c.ROOT/f'work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_{name}kHz_IQ.wav', iq_pin)
        with np.load(c.checked(dirname/'direct-slots.npz', native_pin), allow_pickle=False) as z:
            valid = z['direct_octet_mask'][:, :, c.VISIBLE].all(axis=2)
            rx = np.where(c.VISIBLE, z['direct_octets'][valid], np.uint8(0))
            ids = (20*z['ticks'][:, None] + np.arange(20))[valid]
        np.testing.assert_array_equal(words, rx)
        np.testing.assert_array_equal(coords, ids)
        words, coords = rx, ids
        scope.update(iq_sha256=iq_pin, native_sha256=native_pin)
    prior_fit = c.read(c.checked(c.AC/'music-waveform-training/training.json', c.old.TRAINING_SHA))
    pin = prior_fit['byte_identical_model_and_prediction_files'][f'{name}.npz']
    with np.load(c.checked(c.PRIOR/'models'/(name+'.npz'), pin), allow_pickle=False) as z:
        np.testing.assert_array_equal(coords, z['coordinates'])
        bands = z['candidate']
    old_seal = c.read(c.checked(c.SPECTRUM/'music-error-budget/estimator/manifest.json', '5efc31ef2b1b7d91174c4504c583d13ea8869281355e773ff6b17fd8c9471685'))
    baseline = old_seal['sources'][name]['signed_scored_pcm_sha256']['coarse']
    return coords, words, bands, sel, baseline, dict(**scope, prior_bands_sha256=pin)


def estimate(name, out, model_dir, registry):
    fold = c.A1.index(name) if name in c.A1 else 3
    coords, words, bands, sel, expected, scope = input_for(name)
    native_runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    weights = {}
    fits = {}
    for arm, roster in [('three', c.A1), ('candidate', c.ALL)]:
        key = f'{fold}-{arm}'
        meta = registry['fits'][key]
        if set(meta['donors']) != set(roster) - {name}:
            raise ValueError('Incorrect source-disjoint weights')
        with np.load(c.checked(model_dir/(key+'.npz'), meta['sha256']), allow_pickle=False) as z:
            weights[arm] = {k: z[k] for k in z.files}
        fits[arm] = meta
    arrays = {k: np.empty((len(coords), 640), '<i2') for k in ('baseline', 'three', 'candidate', 'shuffle')}
    clips = {k: np.empty(len(coords), '<i4') for k in arrays}
    delta = {k: np.zeros((len(coords), 159)) for k in arrays}
    priors = []
    for rows in native_runs:
        cat, dense = model.features(words[rows])
        prior = c.old.receiver.synthesize(bands[rows], coords[rows])
        priors.append(prior)
        coarse = np.log1p(np.abs(c.old.analysis(prior.ravel()))[1::2, 1:160]) @ c.old.COARSE
        for arm in weights:
            predicted = model.predict(cat, dense, weights[arm])
            delta[arm][rows] = .65 * (np.clip(predicted - coarse, -np.log(4.), np.log(4.)) @ c.old.COARSE)
    for mode in np.unique(words[:, 0]):
        ids = np.flatnonzero(words[:, 0] == mode)
        permuted = np.random.default_rng([20261202, 367, int(mode)]).permutation(ids)
        delta['shuffle'][ids] = delta['candidate'][permuted]
    for rows, prior in zip(native_runs, priors, strict=True):
        for arm, wave in c.old.run_wave(prior, {k: v[rows] for k, v in delta.items()}):
            rounded = np.rint(wave)
            if not np.isfinite(rounded).all():
                raise ValueError('Nonfinite PCM')
            clips[arm][rows] = np.count_nonzero((rounded < -32768) | (rounded > 32767), axis=1)
            arrays[arm][rows] = np.clip(rounded, -32768, 32767).astype('<i2')
    if c.raw(arrays['baseline'][sel]) != expected:
        raise ValueError(f'Released coarse baseline did not reproduce at {name}')
    file = out/(name+'.npz')
    with file.open('xb') as handle:
        np.savez_compressed(handle, coordinates=coords, score_mask=sel, **arrays,
                            **{k+'_clip_count': v for k, v in clips.items()})
    return dict(file=file.name, sha256=c.digest(file), words_sha256=c.raw(words), fold=fold,
                donors=fits['candidate']['donors'], three_donors=fits['three']['donors'],
                weights_sha256=fits['candidate']['sha256'], three_weights_sha256=fits['three']['sha256'],
                signed_scored_pcm_sha256={k: c.raw(v[sel]) for k, v in arrays.items()}, rows=len(coords),
                scored_rows=int(sel.sum()), runs=len(native_runs), **scope)


def run(out, model_dir):
    c.registrations()
    registry = c.read(model_dir/'manifest.json')
    if registry['protocol_sha256'] != c.PROTOCOL or registry['code_sha256'] != c.digest(Path(model.__file__)):
        raise ValueError('Unexpected fitted predictor')
    out.mkdir(parents=True, exist_ok=True)
    rows = {}
    for name in c.TEST:
        rows[name] = estimate(name, out, model_dir, registry)
        print('Forecast sealed', name, flush=True)
    c.save(out/'seal.json', dict(protocol_sha256=c.PROTOCOL, fit_manifest_sha256=c.digest(model_dir/'manifest.json'),
                                 forecast_sha256=c.digest(Path(__file__)), sources=rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=c.WORK/'forecasts')
    parser.add_argument('--models', type=Path, default=c.WORK/'models')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.out, args.models)
