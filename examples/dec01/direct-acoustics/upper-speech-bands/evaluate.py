"""Seal and score the three-band corrections using the original IQ clocks."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from fit import HERE, PROTOCOL, SELECT, WORK, corrected, data, original, prior


def module(name, path):
    spec = spec_from_file_location(name,path)
    result = module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


sources = module('edge_speech_fixtures',prior.HERE/'evaluate.py')
metric = module('edge_score_channels',prior.OLD/'band-contributions/measure.py')
ARMS = ('prior','equal','weighted','shuffled')


def seal(name):
    model, calibration = prior.frozen(0)
    modes, base, carrier, eligible, source, pin = sources.inputs(name,0)
    x = original.design(data.context(base),modes,model['mean'],model['scale'],np.float32)
    initial = original.corrected(x,base,model['waveform'])[0]
    if data.raw(initial)!=pin['bands']:
        raise ValueError('different released band estimates')
    fit = data.read(WORK/'fit.json')
    with np.load(data.check(WORK/'weights.npz',fit['model_sha256'])) as z:
        spectra = {arm:corrected(x,initial,z[arm])[0] for arm in ('equal','weighted')}
    spectra['prior'] = initial
    rng = np.random.default_rng([20261202,1251,93])
    indices = np.arange(len(modes))
    for m in np.unique(modes):
        ids = np.flatnonzero(modes==m)
        indices[ids] = rng.permutation(ids)
    spectra['shuffled'] = initial.copy()
    increment = (spectra['weighted']-initial)[:,SELECT]
    spectra['shuffled'][:,SELECT] = np.clip(initial[:,SELECT]+increment[indices],0,20)
    folder = WORK/name
    folder.mkdir(exist_ok=True,parents=True)
    rows = {}
    for arm in ARMS:
        raw = data.published.fusion.synthesize(spectra[arm],carrier,eligible,0)[0]['normalized']
        level = raw*calibration['gain']
        pcm = sources.to_pcm(raw,calibration['gain'])
        if arm=='prior' and data.raw(pcm)!=pin['pcm']:
            raise ValueError('different packaged waveform')
        path = folder/(arm+'.wav')
        with path.open('xb') as f:
            wavfile.write(f,32000,pcm)
        rows[arm] = dict(wav_sha256=data.digest(path),samples=len(pcm),
                         raw_rms=float(np.sqrt(np.mean(level**2))),preclip_fraction=float(np.mean(np.abs(level)>32767)))
    print('sealed',name,flush=True)
    return name,dict(input=source,arms=rows)


def score(name):
    frozen = data.read(WORK/'sealed.json')['sources'][name]
    pcm,seed,published = sources.reference(name)
    ref = pcm.astype(float)
    rms = np.sqrt(np.mean(ref**2))
    result = {}
    for arm,row in frozen['arms'].items():
        rate,wave = wavfile.read(data.check(WORK/name/(arm+'.wav'),row['wav_sha256']))
        if rate!=32000 or wave.shape!=pcm.shape:
            raise ValueError('incorrect sample grid')
        wave = wave.astype(float)
        scores = metric.contributions(ref,wave,seed,published if arm=='prior' else None)
        result[arm] = dict(estoi=scores['whole'],top_channel=scores['by_center'][-1],
                           contributions=scores['by_center'],raw_rms_db=float(20*np.log10(row['raw_rms']/rms)),
                           delivered_rms_db=float(20*np.log10(np.sqrt(np.mean(wave**2))/rms)),**row)
    return name,dict(arms=result,reference_sha256=data.raw(pcm))


def evaluate(rows):
    names = sources.HELD
    pairs = {}
    passes = []
    for reference in ('prior','shuffled','equal'):
        top = np.array([rows[n]['arms']['weighted']['top_channel']-rows[n]['arms'][reference]['top_channel'] for n in names])
        total = [rows[n]['arms']['weighted']['estoi']-rows[n]['arms'][reference]['estoi'] for n in names]
        pairs[reference] = dict(median_top_change=float(np.median(top)),positive=int(np.sum(top>0)),median_estoi_change=float(np.median(total)))
        if reference in ('prior','shuffled'):
            passes.extend((np.median(top)>=.001,np.sum(top>0)>=6))
    hyun = rows[sources.A1[0]]['arms']
    passes.extend((pairs['prior']['median_estoi_change']>=-.001,
                   hyun['weighted']['estoi']>=hyun['prior']['estoi']-.001,
                   hyun['weighted']['top_channel']>max(hyun[k]['top_channel'] for k in ('prior','shuffled'))))
    passes.append(all(abs(r['arms']['weighted']['raw_rms_db'])<=6 and abs(r['arms']['weighted']['delivered_rms_db'])<=6
                      and r['arms']['weighted']['preclip_fraction']<.01 for r in rows.values()))
    return dict(paired= pairs,passes_development=bool(all(passes)))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('seal','score'))
    parser.add_argument('--workers',type=int,default=2)
    a = parser.parse_args()
    data.check(HERE/'protocol.md',PROTOCOL)
    names = sources.subjects(0)
    if a.action=='score' and set(data.read(WORK/'sealed.json')['sources'])!=set(names):
        raise ValueError('incomplete forecast freeze')
    with threadpool_limits(limits=1), ProcessPoolExecutor(max_workers=a.workers) as pool:
        rows = dict(pool.map(seal if a.action=='seal' else score,names))
    result = dict(protocol_sha256=PROTOCOL,training_sha256=data.digest(WORK/'fit.json'),sources=rows)
    if a.action=='score':
        result.update(**evaluate(rows),seal_sha256=data.digest(WORK/'sealed.json'))
    data.write(WORK/('sealed.json' if a.action=='seal' else 'results.json'),result)
