"""Generate headroom-protected full-length signed audio using only source-local acoustic inputs."""
import os
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from fit import OLD_WEIGHTS, WORK, eq, preceding, prior_parameters
from protection import CEILING, HERE, PROTO, protect

OLD_FORECAST = '229ab8c2b2373c3db946b9e5386ed72ac65c6791dc3667ce094f4f1a64cc2e79'
CV_REGISTRY = '075c83cad3fbe82930c6234be6b831e1fba434817e2d1304cea9368fa054ad73'


def selected_parameters():
    fit = preceding.read(WORK/'fit.json')
    if fit['protocol_sha256'] != PROTO or fit['previous_weights_sha256'] != OLD_WEIGHTS:
        raise ValueError('Different donor fit')
    with np.load(eq.checked(WORK/'weights.npz', fit['weights_sha256'])) as z:
        return z['selected_model'].item(), float(z['selected_strength']), z['phrase']


def filenames(path, samples):
    return dict(path=str(path.relative_to(eq.ROOT)), sha256=eq.digest(path), samples=len(samples),
                rail_samples=int(np.count_nonzero((samples == -32768) | (samples == 32767))))


def render(source, hidden, params, selected, folder, arms):
    model_name, strength, learned = selected
    chosen = params['contextual_weights'] if model_name == 'previous' else learned
    prior = params['contextual_weights']
    pcm = np.asarray(source)
    if pcm.ndim != 1 or pcm.dtype != np.int16 or len(pcm) % eq.HOP:
        raise ValueError('Input must occupy complete signed PCM16 words')
    n = len(pcm)//eq.HOP
    if hidden.shape != (n-1, 256):
        raise ValueError('Incorrect acoustic-state clock')
    hidden = eq.align(hidden, n)
    local = eq.local_features(pcm)
    ordered = preceding.design(local, hidden, params)
    shifted = preceding.design(local, hidden, params, True) if 'shifted' in arms else None
    bands = eq.filtered(pcm)
    masks = ~np.any(pcm.reshape(-1, eq.HOP), axis=1)
    records = {}
    folder.mkdir(parents=True, exist_ok=True)
    for arm in arms:
        path = folder / (arm+'.wav')
        if (arm == 'candidate' and model_name == 'previous' and strength == .75
                and 'prior_limited' in records):
            os.link(eq.ROOT/records['prior_limited']['path'], path)
            records[arm] = {**records['prior_limited'], 'path': str(path.relative_to(eq.ROOT))}
            continue
        weights = prior if arm in ('prior', 'prior_limited') else chosen
        dose = .75 if arm in ('prior', 'prior_limited') else strength
        features = shifted if arm == 'shifted' else ordered
        out = np.empty_like(pcm)
        clipped = 0
        peak = 0.
        affected = 0
        for first in range(0, n, 256):
            stop = min(n, first+256)
            left, right = max(0, first-1), min(n, stop+1)
            span = slice(left*eq.HOP, right*eq.HOP)
            if arm == 'level':
                raw = pcm[span].astype(float)
            else:
                raw, _ = eq.render_block(pcm[span], bands[span], eq.extended_knots(features, left, right), weights, dose)
            y = raw if arm == 'prior' else protect(raw)[0]
            crop = slice((first-left)*eq.HOP, (stop-left)*eq.HOP)
            block = y[crop]
            out[first*eq.HOP:stop*eq.HOP] = eq.deliver(block)
            clipped += int(np.count_nonzero((np.rint(block) < -32768) | (np.rint(block) > 32767)))
            peak = max(peak, float(np.abs(block).max()))
            affected += int(np.count_nonzero(np.abs(block-raw[crop]) > 1e-8))
        if np.any(out.reshape(-1, eq.HOP)[masks]) or (arm != 'prior' and (clipped or peak > CEILING+1e-7)):
            raise ValueError('Protected output failed duration, peak or source silence guard')
        with path.open('xb') as f:
            wavfile.write(f, eq.RATE, out)
        records[arm] = dict(**filenames(path, out), clipped=clipped, raw_peak_pcm_units=peak,
                            samples_modified_by_limiter=affected, preserved_zero_words=int(masks.sum()))
    return records


def main():
    eq.checked(HERE/'protocol.md', PROTO)
    past = preceding.read(eq.checked(eq.WORK/'forecasts.json', OLD_FORECAST))['sources']
    features = preceding.read(eq.checked(preceding.BASE/'features.json', preceding.ALL_FEATURES))['sources']
    cv = preceding.read(WORK/'cv-features.json')
    if cv['input_sha256'] != CV_REGISTRY:
        raise ValueError('Different external panel')
    params, selected = prior_parameters(), selected_parameters()
    jobs = {}
    for name, arms in past.items():
        state = features[name]
        jobs[name] = (arms['source'], preceding.BASE/'features'/(name+'.npy'), state['features_sha256'])
    for name, row in cv['sources'].items():
        file = dict(path=row['waves'], sha256=row['wav_sha256'], samples=row['samples'])
        jobs[name] = (file, eq.ROOT/row['path'], row['features_sha256'])
    if len(jobs) != 19:
        raise ValueError('Incorrect cohort size')
    result = {}
    for name, (wav, path, pin) in jobs.items():
        source = eq.checked(eq.ROOT/wav['path'], wav['sha256'])
        rate, pcm = wavfile.read(source, mmap=True)
        if rate != eq.RATE or len(pcm) != wav['samples']:
            raise ValueError('Incorrect source timeline')
        state = np.load(eq.checked(path, pin), mmap_mode='r')
        result[name] = {'source': dict(**filenames(source, pcm), clipped=wav.get('clipped'))}
        result[name].update(render(pcm, state, params, selected, WORK/'out'/name,
                                   ('prior', 'level', 'prior_limited', 'candidate', 'shifted')))
        if name in past and result[name]['prior']['sha256'] != past[name]['contextual']['sha256']:
            raise ValueError('Earlier complete output changed for '+name)
        print('Sealed', name, flush=True)
    eq.save(WORK/'forecasts.json', dict(protocol_sha256=PROTO, original_forecasts_sha256=OLD_FORECAST,
            weights_sha256=eq.digest(WORK/'weights.npz'), fit_sha256=eq.digest(WORK/'fit.json'),
            cv_feature_manifest_sha256=eq.digest(WORK/'cv-features.json'), source_code_sha256=eq.digest(Path(__file__)), sources=result))


if __name__ == '__main__':
    with threadpool_limits(limits=1):
        main()
