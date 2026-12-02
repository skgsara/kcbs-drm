"""Retrieve a sealed IQ-only period sequence across the full comparison album."""
import argparse
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.signal import resample_poly

from get_tracks import valid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from predict import digest, periods, write_json

STEP = .02
LENGTH = 600
BLOCK = 20
CATALOGUE_CONTROL = (9, 1860)


def track_periods(path):
    samples, rate = sf.read(path, always_2d=True)
    ratio = gcd(rate, 32000)
    mono = resample_poly(samples.mean(axis=1), 32000 // ratio, rate // ratio)
    freq, strength, rms = periods(mono[:len(mono) // 640 * 640], 32000)
    reliable = (strength >= .55) & (rms > rms.max() * 10 ** (-50 / 20))
    return freq, reliable


def blocks(query, mask, reference, reliable):
    """Score each query block at every possible start within one catalogue track."""
    if len(query) != LENGTH or len(mask) != LENGTH or not np.any(mask):
        raise ValueError('query must supply at least one observation over 600 words')
    count = len(reference) - BLOCK + 1
    sims = np.zeros((LENGTH // BLOCK, count))
    positive = reliable & (reference > 0)
    for frequency in np.unique(query[mask]):
        if frequency <= 0:
            raise ValueError('nonpositive query frequency')
        weights = np.zeros(len(reference))
        cents = 1200 * np.log2(reference[positive] / frequency)
        weights[positive] = np.exp(-.5 * (cents / 75) ** 2)
        for i in np.flatnonzero(mask & (query == frequency)):
            offset = i % BLOCK
            sims[i // BLOCK] += weights[offset:offset + count]
    return sims / np.count_nonzero(mask)


def place(sims, order):
    count = sims.shape[1] - (LENGTH - BLOCK)
    scores = np.zeros(count)
    for i, block in enumerate(order):
        start = i * BLOCK
        scores += sims[block, start:start + count]
    return scores


def best(scores, track):
    index = int(scores.argmax())
    eligible = np.abs(np.arange(len(scores)) - index) > round(4 / STEP)
    other = int(np.argmax(np.where(eligible, scores, -np.inf)))
    return dict(track=track, frame=index, seconds=index * STEP, score=float(scores[index]),
                second_passage=dict(seconds=other * STEP, score=float(scores[other])))


def check_kernel():
    rng = np.random.default_rng(9102026)
    ref = rng.choice([90., 110., 130., 200.], LENGTH + 85)
    valid_ref = rng.random(len(ref)) > .14
    query = ref[61:61 + LENGTH]
    mask = valid_ref[61:61 + LENGTH]
    scores = place(blocks(query, mask, ref, valid_ref), np.arange(30))
    for j in (0, 11, 61, 85):
        differences = 1200 * np.log2(ref[j:j + LENGTH][mask] / query[mask])
        direct = np.mean(np.exp(-.5 * (differences / 75) ** 2) * valid_ref[j:j + LENGTH][mask])
        np.testing.assert_allclose(scores[j], direct, atol=1e-13, rtol=0)
    if scores.argmax() != 61:
        raise ValueError('known kernel location failed')


def run(audio, seal, signed, output, expected_seconds=127.2531875, protocol=HERE / 'protocol.md'):
    check_kernel()
    rows = json.loads((HERE / 'sources.json').read_bytes())
    if [r['track'] for r in rows] != list(range(1, 19)):
        raise ValueError('incomplete catalogue')
    archive = {}
    for r in rows:
        path = audio / f"track-{r['track']:02d}.mp3"
        if not valid(path, r):
            raise ValueError(f'unverified catalogue item {path.name}')
        archive[r['track']] = track_periods(path)
    forecast = json.loads(seal.read_bytes())['forecasts']
    record = forecast['3205']
    data = seal.parent / record['file']
    if digest(data) != record['sha256'] or record['sha256'] != forecast['6140']['sha256']:
        raise ValueError('IQ projection differs between frequencies')
    with np.load(data) as src:
        freq, mask, wave = src['sequence'], src['support'], src['waveform']
    rate, samples = wavfile.read(signed)
    if rate != 32000 or not np.array_equal(wave, samples):
        raise ValueError('unexpected signed IQ estimate')
    measured = periods(samples, rate)[0]
    control_track, start = CATALOGUE_CONTROL
    control_freq, control_valid = archive[control_track]
    queries = {
        'native': (freq, mask),
        'audible': (measured, mask & (measured > 0)),
        'all_native': (freq, np.ones_like(mask)),
        'all_audible': (measured, measured > 0),
        'reversed_native': (freq[::-1], mask[::-1]),
        'positive': (control_freq[start:start + LENGTH], control_valid[start:start + LENGTH]),
    }
    order = np.arange(LENGTH // BLOCK)
    rng = np.random.default_rng(283761)
    draws = []
    while len(draws) < 99:
        p = rng.permutation(order)
        if not np.array_equal(p, order):
            draws.append(p)
    rankings = {}
    null = np.full(99, -1.)
    known = {}
    for name, (query, supported) in queries.items():
        ranking = []
        for track, (reference, reliable) in archive.items():
            sims = blocks(query, supported, reference, reliable)
            scores = place(sims, order)
            ranking.append(best(scores, track))
            if name == 'native':
                for i, perm in enumerate(draws):
                    null[i] = max(null[i], place(sims, perm).max())
            if track == 1:
                known[name] = float(scores[round(expected_seconds / STEP)])
        rankings[name] = sorted(ranking, key=lambda row: -row['score'])
        print(name, rankings[name][0], flush=True)
    positive = rankings['positive'][0]
    if (positive['track'], positive['frame']) != CATALOGUE_CONTROL or positive['score'] < .99999:
        raise ValueError('album control did not retrieve its source excerpt')
    aligned = all(rankings[k][0]['track'] == 1 and abs(rankings[k][0]['seconds'] - expected_seconds) <= .3
                  for k in ('native', 'audible'))
    native = rankings['native']
    maximum = native[0]['score']
    q99 = float(np.quantile(null, .99))
    write_json(output, dict(protocol_sha256=digest(protocol), code_sha256=digest(Path(__file__)),
                            sources_sha256=digest(HERE/'sources.json'), query_sha256=record['sha256'],
                            signed_wav_sha256=digest(signed), verified_catalogue_tracks=len(archive),
                            catalogue_words={k:len(v[0]) for k,v in archive.items()},
                            query_words={k:int(v[1].sum()) for k,v in queries.items()},
                            registrations=dict(track=1,seconds=expected_seconds,positive=CATALOGUE_CONTROL),
                            scores_at_registered_clock=known, ranking=rankings,
                            null=dict(full_album_maxima=null.tolist(),q99=q99,maximum=float(null.max()),
                                      tail_fraction=(1+int(sum(null>=maximum)))/100),
                            passes=bool(aligned and maximum>native[1]['score'] and maximum>q99)))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('audio', type=Path)
    p.add_argument('forecast_json', type=Path)
    p.add_argument('signed_wav', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    run(a.audio, a.forecast_json, a.signed_wav, a.output)
