"""Render and seal four receiver conditions, then compare with separately loaded stock speech."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from fit import HERE, PROTOCOL, WORK, data, original, previous
from features import features

prior_spec = spec_from_file_location('multispeaker_evaluation', previous.HERE/'evaluate.py')
prior = module_from_spec(prior_spec)
prior_spec.loader.exec_module(prior)

ARMS = ('prior', 'matched', 'candidate', 'shuffled')


def seal_one(task):
    name, work = task
    info = data.read(work/'fit.json')
    if info['protocol_sha256'] != PROTOCOL or name in info['donors']:
        raise ValueError('test speaker or protocol differs')
    modes, base, carrier, eligible, source, _ = prior.inputs(name, 0)
    old = data.read(previous.WORK/'fold-0/sealed.json')['sources'][name]
    with np.load(data.check(work/'weights.npz', info['coefficients_sha256']), allow_pickle=False) as z:
        x = original.design(data.context(base), modes, z['mean'], z['scale'], np.float32)
        bands = {k: original.corrected(x, base, z[k])[0] for k in ARMS[:3]}
    order = np.arange(len(modes))
    rng = np.random.default_rng([20261202, 1241])
    for mode in np.unique(modes):
        indices = np.flatnonzero(modes == mode)
        order[indices] = rng.permutation(indices)
    bands['shuffled'] = np.clip(bands['matched'] + (bands['candidate']-bands['matched'])[order], 0, 20)
    folder = work/'waves'/name
    folder.mkdir(parents=True, exist_ok=True)
    rows = {}
    for arm in ARMS:
        raw = data.published.fusion.synthesize(bands[arm], carrier, eligible, 0)[0]['normalized']
        level = raw * info['gain']
        pcm = prior.to_pcm(raw, info['gain'])
        fp = data.raw(pcm)
        if arm in ('prior','matched'):
            pinned = old['arms']['prior' if arm == 'prior' else 'candidate']
            if fp != pinned['pcm16_sha256'] or data.raw(bands[arm]) != pinned['bands_sha256']:
                raise ValueError('fixed reference model playback differs')
        path = folder/(arm+'.wav')
        with path.open('xb') as f:
            wavfile.write(f, 32000, pcm)
        rows[arm] = dict(wav_sha256=data.digest(path), pcm_sha256=fp, samples=len(pcm),
                         raw_rms=float(np.sqrt(np.mean(level**2))),
                         beyond_rails=float(np.mean(np.abs(level)>32767)))
    print('sealed',name,flush=True)
    return name, dict(input=source, carrier_sha256=data.raw(carrier), arms=rows)


def block_loss(ref, pred):
    x, y = features(ref), features(pred)
    centered = x-x.mean(axis=0)
    residual = (y-y.mean(axis=0)-centered)/np.maximum(1, np.sqrt(np.mean(centered**2, axis=0)))
    return float(np.mean(residual**2) + .5*np.mean(np.diff(residual, axis=0)**2))


def score_one(task):
    name, work = task
    receipt = data.read(work/'sealed.json')['sources'][name]
    ref, seed, expected = prior.reference(name)
    target = ref.astype(float)
    target_rms = np.sqrt(np.mean(target**2))
    rows = {}
    for arm, pin in receipt['arms'].items():
        path = data.check(work/'waves'/name/(arm+'.wav'), pin['wav_sha256'])
        rate, pcm = wavfile.read(path)
        if rate != 32000 or pcm.shape != ref.shape or data.raw(pcm) != pin['pcm_sha256']:
            raise ValueError('incorrect waveform samples')
        wave = pcm.astype(float)
        np.random.seed(seed)
        estoi = float(stoi(target,wave,rate,extended=True))
        if arm == 'prior' and abs(estoi-expected)>1e-10:
            raise ValueError('baseline eSTOI differs')
        block = 51200
        losses = [block_loss(target[i:i+block],wave[i:i+block]) for i in range(0,len(ref)-block+1,block)]
        rows[arm] = dict(estoi=estoi, cepstral_loss=float(np.mean(losses)), complete_blocks=len(losses),
                         raw_rms_db=float(20*np.log10(pin['raw_rms']/target_rms)),
                         pcm_rms_db=float(20*np.log10(np.sqrt(np.mean(wave**2))/target_rms)),
                         preclip_fraction=pin['beyond_rails'], pcm_sha256=pin['pcm_sha256'])
    return name, dict(stock_sha256=data.raw(ref), arms=rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('seal','score'))
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--workers', type=int, default=3)
    a = p.parse_args()
    data.check(HERE/'protocol.md', PROTOCOL)
    if a.action == 'score':
        seal = data.read(a.work/'sealed.json')
        if len(seal['sources']) != 9 or seal['protocol_sha256'] != PROTOCOL:
            raise ValueError('missing frozen forecasts')
    with threadpool_limits(limits=1), ProcessPoolExecutor(max_workers=a.workers) as workers:
        result = dict(workers.map(seal_one if a.action=='seal' else score_one,
                                  [(name,a.work) for name in prior.subjects(0)]))
    if a.action == 'seal':
        data.write(a.work/'sealed.json',dict(protocol_sha256=PROTOCOL,fit_sha256=data.digest(a.work/'fit.json'),
                                             sources=result))
    else:
        data.write(a.work/'acoustic.json',dict(protocol_sha256=PROTOCOL,seal_sha256=data.digest(a.work/'sealed.json'),
                                               sources=result))
