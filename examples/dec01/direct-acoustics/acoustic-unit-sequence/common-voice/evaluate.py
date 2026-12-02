"""Verify both complete sealed deliveries before scoring against registered stock PCM."""
import argparse
import json
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from forecast import AC, ARMS, CV, HERE, PROTOCOL, REGISTRY, check, digest, registry, save

SEED = 2026120381


def verify_delivery(directory, seal, registered):
    if set(seal['sources']) != set(registered) or seal['protocol_sha256'] != PROTOCOL or seal['registry_sha256'] != REGISTRY:
        raise ValueError('Different test roster or protocol')
    for name, row in seal['sources'].items():
        if set(row['files']) != set(ARMS) or row['files']['source']['sha256'] != registered[name]['waveform_sha256']:
            raise ValueError(f'Incomplete arm set or different released audio at {name}')
        check(directory/row['projection_path'], row['projection_sha256'])
        check(directory/row['posterior_path'], row['posterior_sha256'])
        for arm, piece in row['files'].items():
            check(directory/piece['path'], piece['sha256'])
            if piece['samples'] != registered[name]['programme_samples']:
                raise ValueError(f'Clock differs for {name}/{arm}')


def summarize(rows):
    draws = np.random.default_rng(SEED).integers(len(rows), size=(10000, len(rows)))
    scores = {arm: np.array([source['arms'][arm]['estoi'] for source in rows.values()]) for arm in ARMS}
    paired = {}
    for arm in ARMS:
        if arm != 'candidate':
            delta = scores['candidate'] - scores[arm]
            interval = np.quantile(np.median(delta[draws], axis=1), [.025, .975])
            paired[arm] = dict(median=float(np.median(delta)), positive_speakers=int(np.sum(delta > 0)),
                               bootstrap_95=interval.tolist())
    criteria = dict(paired_gain_001_over_release=paired['source']['median'] >= .010,
                    beats_three_structural_controls=all(paired[arm]['median'] > 0 for arm in ('independent', 'waveform', 'shuffled')),
                    all_candidate_levels_within_six_db=all(abs(s['arms']['candidate']['level_db']) <= 6 for s in rows.values()),
                    all_candidate_clip_fractions_below_one_pct=all(s['arms']['candidate']['clipped_fraction'] < .01 for s in rows.values()),
                    every_full_sample_clock_matches=True)
    return dict(median_estoi={a:float(np.median(v)) for a,v in scores.items()},
                at_least_060={a:int((v >= .60).sum()) for a,v in scores.items()},
                candidate_minus=paired, criteria=criteria, passes_all=all(criteria.values()))


def evaluate(primary, replay, out):
    data = registry()
    seal_path = primary/'sealed.json'
    seal_pin = digest(seal_path)
    check(replay/'sealed.json', seal_pin)
    delivery = json.loads(seal_path.read_bytes())
    for directory in (primary, replay):
        verify_delivery(directory, delivery, data['speakers'])
    # Stock references first enter here, after every projected delivery and independent replay matched.
    provenance = json.loads(check(CV/'prepared/manifest.json', data['prepared_sha256']).read_bytes())
    source_info = json.loads(check(CV/'donors/sources.json', data['source_sha256']).read_bytes())
    check(AC/'broadband-korean/streams.json', data['prepared_sha256'])
    check(AC/'broadband-korean/sources.json', data['source_sha256'])
    rows = {}
    for i, (name, entry) in enumerate(sorted(delivery['sources'].items())):
        origin = data['speakers'][name]
        stock_meta = provenance['sources'][name]
        if (stock_meta['input_sha256'] != origin['original_pcm_sha256'] or stock_meta['stock_sha256'] != origin['stock_pcm_sha256']
                or stock_meta['observed_sha256'] != entry['visible_columns_sha256']):
            raise ValueError(f'Inconsistent source or stock pin at {name}')
        directory = CV/'prepared'/name
        samples = origin['programme_samples']
        if check(directory/'input.pcm', origin['original_pcm_sha256']).stat().st_size != samples*2:
            raise ValueError(f'Original source clock differs at {name}')
        target = np.fromfile(check(directory/'stock.pcm', origin['stock_pcm_sha256']), dtype='<i2').astype(float)
        if len(target) != samples or entry['words']*640 != samples:
            raise ValueError(f'Stock clock differs at {name}')
        arms = {}
        reference_rms = np.sqrt(np.mean(target**2))
        if reference_rms <= 0:
            raise ValueError(f'Empty reference at {name}')
        seed = 2026120281+i
        for a in ARMS:
            record = entry['files'][a]
            rate, wave = wavfile.read(primary/record['path'])
            if rate != 32000 or wave.dtype != np.int16 or wave.shape != (samples,):
                raise ValueError(f'Unexpected PCM at {name}/{a}')
            rails = int(np.count_nonzero((wave == -32768) | (wave == 32767)))
            clip = entry['shipped_preclip'] if a == 'source' else record['clipped']
            # The released writer saturates symmetrically at ±32767. The HMM uses the full int16 range.
            limiting_samples = int(np.count_nonzero((wave == -32767) | (wave == 32767))) if a == 'source' else rails
            if rails != record['rail_samples'] or not 0 <= clip <= limiting_samples:
                raise ValueError(f'Invalid clip count at {name}/{a}')
            x = wave.astype(float)
            np.random.seed(seed)
            value = float(stoi(target, x, 32000, extended=True))
            level = float(20*np.log10(np.sqrt(np.mean(x**2))/reference_rms))
            arms[a] = dict(estoi=value, level_db=level, rail_samples=rails, clipped=clip, clipped_fraction=clip/samples)
        rows[name] = dict(words=entry['words'], samples=samples, seconds=samples/32000,
                          programme_clips=len(source_info['speakers'][name]), natural_bandwidth=stock_meta['natural_bandwidth'],
                          estoi_seed=seed, original_pcm_sha256=origin['original_pcm_sha256'],
                          stock_pcm_sha256=origin['stock_pcm_sha256'], arms=arms)
        print(name, round(arms['candidate']['estoi'],6), flush=True)
    save(out, dict(protocol_sha256=PROTOCOL, scorer_sha256=digest(Path(__file__)),
                   registered_source_sha256=data['source_sha256'], registered_stream_sha256=data['prepared_sha256'],
                   sealed_sha256=seal_pin, independent_seal_identical=True, replayed_wavs=8*len(ARMS),
                   stock_bandwidth_forced=provenance['forced'], bootstrap_seed=SEED,
                   sources=rows, summary=summarize(rows)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('primary', type=Path)
    parser.add_argument('replay', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        evaluate(args.primary, args.replay, args.output)
