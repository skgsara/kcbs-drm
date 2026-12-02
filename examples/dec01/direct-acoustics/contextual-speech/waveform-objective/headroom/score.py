"""Score the six signed treatments on the external Korean voices and earlier independent panels."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
PROTOCOL = '5e704ad8930a060ba48ba7cd45bc01c1d3f4d0a1417e38f1b1c65b45e5338f67'
PRIOR_CODE = 'd1596d3e91d8bed4d508f2efcc5dc1eff98036c18414fec96ebf6590d0249a35'
PRIOR_OUTPUTS = '229ab8c2b2373c3db946b9e5386ed72ac65c6791dc3667ce094f4f1a64cc2e79'
PRIOR_SCORE = 'a73531c79d9d811fc14c456c87a261c8b26b31182d94196d8622f74b7a7528f5'
CV_REGISTRY = '075c83cad3fbe82930c6234be6b831e1fba434817e2d1304cea9368fa054ad73'
CV_PREPARED = 'f4b4db543b685daace29ca27bc4950ec45e1e4ba2df164902b0e8eea980b2bd7'
spec = spec_from_file_location('published_fir_score', HERE.parent / 'score.py')
former = module_from_spec(spec)
spec.loader.exec_module(former)
ACOUSTICS, ROOT, FIELD = former.ACOUSTICS, former.ROOT, former.FIELD
read, checked, digest = former.read, former.checked, former.digest
WORK = former.WORK / 'headroom'
CV = FIELD / 'broadband-korean'
ARMS = ('source', 'prior', 'level', 'prior_limited', 'candidate', 'shifted')


def inventory(seal_path, engine):
    checked(Path(former.__file__), PRIOR_CODE)
    checked(HERE / 'protocol.md', PROTOCOL)
    seal = read(seal_path)
    prior = read(checked(former.WORK / 'forecasts.json', PRIOR_OUTPUTS))['sources']
    registry = read(checked(CV / 'donor-waveforms/registry.json', CV_REGISTRY))
    prepared = read(checked(CV / 'prepared/manifest.json', CV_PREPARED))['sources']
    voices = registry['speakers']
    if (len(voices) != 8 or set(prepared) != set(voices) or registry['prepared_sha256'] != CV_PREPARED
            or set(prior) != {'kss', 'fleurs', 'nov28', *former.HOLDOUTS} or set(prior) & set(voices)):
        raise ValueError('Different registered cohorts')
    sources = seal['sources']
    if seal['protocol_sha256'] != PROTOCOL or set(sources) != set(prior) | set(voices):
        raise ValueError('Different study protocol or source list')
    levels = {}
    for name, arms in sources.items():
        if set(arms) != set(ARMS):
            raise ValueError(f'Incomplete treatment at {name}')
        if name in prior:
            count = prior[name]['source']['samples']
            if (arms['source']['sha256'] != prior[name]['source']['sha256']
                    or arms['prior']['sha256'] != prior[name]['contextual']['sha256']):
                raise ValueError(f'Published source or FIR missing at {name}')
        else:
            cv = voices[name]
            count = cv['programme_samples']
            if (arms['source']['sha256'] != cv['waveform_sha256'] or cv['rate_hz'] != 32000
                    or cv['stock_pcm_sha256'] != prepared[name]['stock_sha256']):
                raise ValueError(f'Different source received from authored programme at {name}')
        baseline = engine.load_wave(checked(ROOT / arms['source']['path'], arms['source']['sha256']))
        zero_words = ~np.any(baseline.reshape(-1, 640), axis=1)
        levels[name] = {}
        for arm, row in arms.items():
            path = checked(ROOT / row['path'], row['sha256'])
            info = sf.info(path)
            if (info.frames, row['samples'], info.channels, info.samplerate, info.subtype) != (count, count, 1, 32000, 'PCM_16'):
                raise ValueError(f'Invalid signed PCM or incomplete sample clock at {name}/{arm}')
            samples = engine.load_wave(path)
            if np.any(samples.reshape(-1, 640)[zero_words]):
                raise ValueError(f'Originally silent words changed at {name}/{arm}')
            rails = int(np.count_nonzero((samples == -32768) | (samples == 32767)))
            peak = max(abs(int(samples.min())), abs(int(samples.max())))
            if arm in ('level', 'prior_limited', 'candidate', 'shifted') and peak > round(0.96 * 32767):
                raise ValueError(f'Lookahead ceiling exceeded at {name}/{arm}')
            clipped = row.get('clipped')
            if (rails != row['rail_samples'] or (arm != 'source' and clipped is None)
                    or (clipped is not None and not 0 <= clipped <= rails)):
                raise ValueError(f'Inconsistent raw clipping and rail counts at {name}/{arm}')
            levels[name][arm] = dict(samples=count, original_zero_words=int(zero_words.sum()), peak_pcm16=peak,
                    rms_dbfs=float(20 * np.log10(np.sqrt(np.mean((samples.astype(float) / 32768.) ** 2)))),
                    rail_samples=rails, rail_fraction=rails / count, clipped=clipped,
                    clipped_fraction=clipped / count if clipped is not None else None)
    return sources, levels, voices


def verify_prior(row, old, fields):
    for new, prior in [('source', 'source'), ('prior', 'contextual')]:
        for field in fields:
            if abs(row[new][field] - old[prior][field]) > 1e-10:
                raise ValueError(f'Published {prior} changed for {field}')

def summarize(rows, seed):
    values = {arm: np.array([item[arm]['estoi'] for item in rows.values()]) for arm in ARMS}
    draws = np.random.default_rng(seed).integers(0, len(rows), size=(10000, len(rows)))
    contrasts = {}
    for arm in ('source', 'prior', 'level', 'prior_limited', 'shifted'):
        differences = values['candidate'] - values[arm]
        low, high = np.quantile(np.median(differences[draws], axis=1), [0.025, 0.975])
        contrasts[arm] = dict(paired_median=float(np.median(differences)), positive=int((differences > 0).sum()),
                              paired_bootstrap_95=[float(low), float(high)])
    return dict(observations=len(rows), medians={a: float(np.median(v)) for a, v in values.items()},
                at_060={a: int((v >= 0.60).sum()) for a, v in values.items()}, candidate_minus=contrasts)


def score(seal_path):
    engine = former.shared_metric()
    sources, levels, voices = inventory(seal_path, engine)
    metric = engine.prior_scorer()
    historical = read(checked(HERE.parent / 'results.json', PRIOR_SCORE))
    def tracks(name):
        return {a: engine.load_wave(ROOT / r['path']) for a, r in sources[name].items()}
    groups = {}
    for name, (subdir, pin, count) in former.READINGS.items():
        folder = FIELD / subdir
        meta = read(checked(folder / 'frozen.json', pin))
        if len(meta['utterances']) != count:
            raise ValueError(f'Wrong number of coded readings for {name}')
        row = meta['files']['stock']
        stock = engine.load_wave(checked(folder / row['path'], row['sha256']))
        row = meta['files']['clean']
        clean = engine.load_wave(checked(folder / row['path'], row['sha256']))
        waves = tracks(name)
        result = {}
        for i, reading in enumerate(meta['utterances']):
            key = reading['filename']
            span = slice(reading['start_sample'], reading['end_sample'])
            scores = {}
            for arm, wav in waves.items():
                scores[arm] = metric.quality(stock[span], wav[span], 20261202 + i)
                scores[arm]['clean_estoi'] = metric.quality(clean[span], wav[span], 20261202 + i)['estoi']
            verify_prior(scores, historical['groups'][name][key], ('estoi', 'level_db', 'rail_fraction', 'clean_estoi'))
            result[key] = scores
        groups[name] = result
    known = read(checked(ACOUSTICS / 'waveform-speech-objective/level-calibration/fresh-eight.json', former.SEOUL_STOCK))
    decoder = checked(ROOT / 'work/evs_gcc_independent/EVS_dec', known['decoder_sha256'])
    if {r['source'] for r in known['sources']} != set(former.HOLDOUTS):
        raise ValueError('Wrong Seoul speaker register')
    seoul = {}
    with TemporaryDirectory() as temp:
        for row in known['sources']:
            name = row['source']
            stream = checked(FIELD / 'speaker-diversity/holdouts' / name / 'speech.192', row['reference_stream_sha256'])
            pcm = Path(temp) / (name + '.pcm')
            subprocess.run([decoder, '-q', '32', stream, pcm], check=True, capture_output=True)
            target = np.fromfile(checked(pcm, row['reference_pcm_s16le_sha256']), '<i2')
            seoul[name] = {a: metric.quality(target, wav, row['estoi_seed']) for a, wav in tracks(name).items()}
            verify_prior(seoul[name], historical['groups']['seoul'][name], ('estoi', 'level_db', 'rail_fraction'))
    groups['seoul'] = seoul
    am_info = read(checked(ROOT / 'examples/receiver-control/estimated-speech/waveform-scores.json', former.RADIO))
    am, rate = sf.read(checked(FIELD / 'simulcast-validation/comparison/6100.wav', am_info['am_sha256']))
    if rate != 12000 or am.ndim != 1:
        raise ValueError('Different broadcast reference format')
    waves = tracks('nov28')
    radio = {}
    for a, b in ((57, 76), (95, 114)):
        key = f'{a}-{b}'
        radio[key] = {arm: metric.waveform_quality(wav[a * 32000:b * 32000], am, a * 50, 0, -326)
                      for arm, wav in waves.items()}
        verify_prior(radio[key], historical['radio'][key], ('fixed', 'shifted'))
    common_voice = {}
    stock_levels = {}
    for index, (name, meta) in enumerate(sorted(voices.items())):
        stock_file = checked(CV / 'prepared' / name / 'stock.pcm', meta['stock_pcm_sha256'])
        stock = np.fromfile(stock_file, '<i2')
        if len(stock) != meta['programme_samples']:
            raise ValueError(f'Different number of stock Common Voice samples for {name}')
        common_voice[name] = {arm: metric.quality(stock, wav, 2026120301 + index) for arm, wav in tracks(name).items()}
        rails = int(np.count_nonzero((stock == -32768) | (stock == 32767)))
        stock_levels[name] = dict(rms_dbfs=float(20 * np.log10(np.sqrt(np.mean((stock.astype(float) / 32768.) ** 2)))),
                                  rail_samples=rails, rail_fraction=rails / len(stock))
    groups['common_voice'] = common_voice
    summary = {name: summarize(group, 2026120301 if name == 'common_voice' else 2026120200 + i)
               for i, (name, group) in enumerate(groups.items())}
    contrast = summary['common_voice']['candidate_minus']
    radio_gain = {k: r['candidate']['fixed'] - r['source']['fixed'] for k, r in radio.items()}
    gates = {
        'new_speaker_median_gain_at_least_0005': contrast['source']['paired_median'] >= 0.005,
        'new_speaker_improvements_six_or_more': contrast['source']['positive'] >= 6,
        'new_speaker_median_above_limiter_only_and_shift': all(contrast[a]['paired_median'] > 0 for a in ('level', 'shifted')),
        'three_replication_paired_medians_positive': all(summary[name]['candidate_minus']['source']['paired_median'] > 0
                                                       for name in ('kss', 'fleurs', 'seoul')),
        'both_broadcasts_above_released_and_displaced_am': all(
            radio_gain[k] > 0 and row['candidate']['fixed'] > row['candidate']['shifted'] for k, row in radio.items()),
        'all_forecasts_preserve_sample_count_and_zero_words': True,
        'no_candidate_clipping_all_nineteen': all(v['candidate']['clipped'] == 0 for v in levels.values()),
    }
    return dict(protocol_sha256=PROTOCOL, scorer_sha256=digest(Path(__file__)), forecasts_sha256=digest(seal_path),
                prior_forecasts_sha256=PRIOR_OUTPUTS, prior_scores_sha256=PRIOR_SCORE, cv_registry_sha256=CV_REGISTRY,
                cv_prepared_sha256=CV_PREPARED, previous_controls_reproduced=True,
                candidate_equals_protected_prior_all_forecasts=all(v['candidate']['sha256'] == v['prior_limited']['sha256'] for v in sources.values()),
                groups=groups, summary=summary,
                external_speaker_stock_levels=stock_levels, levels=levels, radio=radio, radio_candidate_minus_source=radio_gain,
                candidate_minus_protected_prior_medians={k: v['candidate_minus']['prior_limited']['paired_median'] for k, v in summary.items()},
                gates=gates, trigger_research_replay_and_recognition=all(gates.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecasts', type=Path, default=WORK / 'forecasts.json')
    parser.add_argument('--output', type=Path, default=HERE / 'results.json')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        result = score(args.forecasts)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
