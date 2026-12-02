"""Train one limited-waveform intelligibility and syllabic-modulation adjustment on donors."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from protection import HERE, PROTO, Modulation, eq, protect, protection_adjoint
import model as preceding

WORK = eq.WORK / 'headroom'
OLD_WEIGHTS = 'c72dc086c4b7fb7aeff1632aa979d5a8b4d6f375636fb66d846bf34d5aa5aa45'
SEED = 2026120301
BLOCK = 160
DOSES = (.25, .50, .75, 1.)


def prior_parameters():
    with np.load(eq.checked(eq.WORK/'weights.npz', OLD_WEIGHTS)) as archive:
        return {key: archive[key] for key in archive.files}


@dataclass
class Block:
    name: str
    pcm: np.ndarray
    bands: np.ndarray
    knots: np.ndarray
    metric: object
    modulation: Modulation


def donor_blocks(params):
    registry = preceding.read(eq.checked(eq.FIELD/'spectrum-trajectory/donors/manifest.json', preceding.REGISTRY))
    observed = preceding.read(eq.checked(preceding.BASE/'donor-features.json', preceding.DONOR_FEATURES))
    training, calibration, counts = [], [], {}
    for index, (name, source) in enumerate(sorted(registry['sources'].items())):
        info = observed['sources']['donor-'+name]
        waveform = source['waveform']
        if waveform['sha256'] != info['wav_sha256'] or info['samples'] != 52*eq.RATE:
            raise ValueError('different donor waveform '+name)
        rate, complete = wavfile.read(eq.checked(eq.ROOT/waveform['path'], waveform['sha256']), mmap=True)
        assert rate == eq.RATE and complete.dtype == np.int16
        pcm = complete[:info['samples']]
        stock = np.memmap(eq.checked(eq.ROOT/source['stock']['path'], source['stock']['sha256']), dtype='<i2', mode='r')
        z = preceding.design(eq.local_features(pcm), preceding.states('donor-'+name, info), params)
        bands = eq.filtered(pcm)
        counts[name] = {}
        for dest, label, begin, end, extra in [(training, 'fit', 200, 1800, 0), (calibration, 'calibration', 2200, 2520, 50)]:
            usable = 0
            for offset, first in enumerate(range(begin, end, BLOCK)):
                stop = first + BLOCK
                extended = slice((first-1)*eq.HOP, (stop+1)*eq.HOP)
                truth = stock[first*eq.HOP:stop*eq.HOP]
                metric = eq.estoi.Estoi(truth, SEED + 100*index + extra + offset)
                if metric.usable:
                    block = Block(name, pcm[extended], bands[extended], eq.extended_knots(z, first-1, stop+1),
                                  metric, Modulation(truth))
                    dest.append(block)
                    usable += 1
            counts[name][label] = usable
    assert len(counts) == 16 and all(c['fit'] and c['calibration'] for c in counts.values())
    return training, calibration, counts


def gradient(block, weights):
    raw, cache = eq.render_block(block.pcm, block.bands, block.knots, weights, 1.)
    waveform, guard = protect(raw)
    central = slice(eq.HOP, -eq.HOP)
    score, derivative = block.metric.score_gradient(waveform[central])
    slow, modulation_derivative = block.modulation.score_gradient(waveform[central])
    dy = np.pad(-derivative - .15*modulation_derivative, (eq.HOP, eq.HOP))
    gx = protection_adjoint(guard, dy)
    dw = eq.backward(cache, gx, block.knots, weights, 1.)
    state = cache[0][2:-2]
    log_gain = np.log(2)*state
    dw += block.knots[2:-2].T @ (.02/log_gain.size * log_gain * (1-state**2)*np.log(2))
    return dw, score, slow


def donor_scores(block, old, new):
    metrics = []
    for weights, dose in [(old, .75)] + [(new, d) for d in DOSES]:
        raw, _ = eq.render_block(block.pcm, block.bands, block.knots, weights, dose)
        guarded, _ = protect(raw)
        delivered = eq.deliver(guarded[eq.HOP:-eq.HOP])
        metrics.append(preceding.score_wave(block.metric, delivered))
    return block.name, metrics


def fit(workers):
    eq.checked(HERE/'protocol.md', PROTO)
    check = preceding.read(HERE/'gradient.json')
    if check['implementation_sha256'] != eq.digest(HERE/'protection.py'):
        raise ValueError('Gradient check predates final limiter')
    params = prior_parameters()
    training, calibration, counts = donor_blocks(params)
    previous = params['contextual_weights']
    assert params['contextual_strength'] == .75
    weights = previous.copy()
    first_moment = np.zeros_like(weights)
    second_moment = np.zeros_like(weights)
    steps = 0
    history = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for epoch in range(3):
            order = np.random.default_rng(SEED+epoch).permutation(len(training))
            estoi, modulation = [], []
            for start in range(0, len(training), 4):
                batch = [training[i] for i in order[start:start+4]]
                values = list(pool.map(lambda b: gradient(b, weights), batch))
                grad = np.mean([v[0] for v in values], axis=0)
                estoi.extend(v[1] for v in values)
                modulation.extend(v[2] for v in values)
                steps += 1
                first_moment = .9*first_moment + .1*grad
                second_moment = .999*second_moment + .001*grad**2
                weights -= .004*(first_moment/(1-.9**steps))/(np.sqrt(second_moment/(1-.999**steps))+1e-8)
            history.append(dict(mean_estoi=float(np.mean(estoi)), mean_modulation=float(np.mean(modulation))))
            print('Pass', epoch+1, history[-1], flush=True)
        by_speaker = {}
        for name, scores in pool.map(lambda b: donor_scores(b, previous, weights), calibration):
            by_speaker.setdefault(name, []).append(scores)
    mean_scores = {k: np.mean(v, axis=0).tolist() for k, v in by_speaker.items()}
    summary = np.mean(list(mean_scores.values()), axis=0)
    chosen = int(np.argmax(summary))
    model = 'previous' if chosen == 0 else 'phrase'
    dose = [.75, *DOSES][chosen]
    path = WORK/'weights.npz'
    with path.open('xb') as f:
        np.savez_compressed(f, phrase=weights, selected_model=model, selected_strength=dose)
    eq.save(WORK/'fit.json', dict(protocol_sha256=PROTO, previous_weights_sha256=OLD_WEIGHTS, weights_sha256=eq.digest(path),
            fit_code_sha256=eq.digest(HERE/'fit.py'), protection_code_sha256=eq.digest(HERE/'protection.py'),
            optimizer_steps=steps, counts=counts, history=history, calibration=dict(arms=['previous_75', 'phrase_25', 'phrase_50',
            'phrase_75', 'phrase_100'], by_speaker=mean_scores, means=summary.tolist(), selected_model=model, selected_strength=dose)))
    print('Calibration', summary.tolist(), 'Selected', model, dose, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workers', type=int, default=3)
    args = p.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=1):
        fit(args.workers)
