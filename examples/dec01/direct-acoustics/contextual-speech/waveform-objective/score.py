"""Independently score the received-only FIR estimates after all eleven sources are frozen."""
import argparse
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
FIELD = ROOT / 'work/dec02-spectrum'
WORK = FIELD / 'contextual-speech/waveform-objective'
PROTOCOL = '44a2ffa120b11ed5087fa2b14fa963f60f123df0f6d8cce33738a6361d9fe2a1'
TRAJECTORY = 'ff5bcf574c8737f82fabe78b9a8cde3b731fa4d7f673417cc9c44edffb06d472'
SOURCE_MANIFEST = 'f7ca98d6b7a8851c829bf2da5c925ea28b4adff6f63e3bbf527aa2a97b5511a6'
SEOUL_STOCK = 'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'
RADIO = '1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'
READINGS = {
    'kss': ('kss-readback-labelled', '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d', 32),
    'fleurs': ('korean-readback/bandwidth-control', '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59', 24),
}
HOLDOUTS = ('s05', 's10', 's15', 's20', 's25', 's30', 's35', 's40')
ARMS = ('source', 'local', 'contextual', 'shifted')


def digest(path):
    with path.open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Hash mismatch for {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def shared_metric():
    path = checked(ACOUSTICS / 'vocoder-spectrum/evaluate.py', '55a22288845c2380b341b5424a351d3ad816f67101ebe4c2640b3a34689f8dbf')
    spec = spec_from_file_location('canonical_vocoder_evaluator', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inventory(seal_path, metric):
    checked(HERE / 'protocol.md', PROTOCOL)
    seal = read(seal_path)
    previous = read(checked(FIELD / 'spectrum-trajectory/sealed.json', SOURCE_MANIFEST))['sources']
    sources = seal['sources']
    if seal['protocol_sha256'] != PROTOCOL or set(sources) != {'kss', 'fleurs', 'nov28', *HOLDOUTS}:
        raise ValueError('Wrong registered protocol or evaluation panel')
    levels = {}
    for name, arms in sources.items():
        former = previous[name]
        if set(arms) != set(ARMS):
            raise ValueError(f'Incomplete treatment at {name}')
        expected = former['words'] * 640
        levels[name] = {}
        baseline = metric.load_wave(checked(ROOT / former['shipped_file'], former['shipped_wav_sha256']))
        zero_words = ~np.any(baseline.reshape(-1, 640), axis=1)
        for arm, row in arms.items():
            wav = checked(ROOT / row['path'], row['sha256'])
            info = sf.info(wav)
            if (row['samples'], info.frames, info.samplerate, info.channels, info.subtype) != (expected, expected, 32000, 1, 'PCM_16'):
                raise ValueError(f'Invalid PCM clock or representation for {name}/{arm}')
            samples = metric.load_wave(wav)
            rail = int(np.count_nonzero((samples == -32768) | (samples == 32767)))
            if 'rail_samples' in row and rail != row['rail_samples']:
                raise ValueError(f'Different number of PCM rail samples at {name}/{arm}')
            if arm == 'source':
                if row['sha256'] != former['shipped_wav_sha256']:
                    raise ValueError(f'Shipped waveform hash differs at {name}')
                np.testing.assert_array_equal(samples, baseline)
            if np.any(samples.reshape(-1, 640)[zero_words]):
                raise ValueError(f'Introduced audio in an originally silent word at {name}/{arm}')
            if arm != 'source' and 'clipped' not in row:
                raise ValueError(f'Missing preclip count at {name}/{arm}')
            clipped = row.get('clipped')
            if clipped is not None and not (0 <= clipped <= rail):
                raise ValueError(f'Inconsistent preclip and rail counts at {name}/{arm}')
            rms = np.sqrt(np.mean((samples.astype(float) / 32768.) ** 2))
            levels[name][arm] = dict(samples=expected, original_zero_words_preserved=int(zero_words.sum()), rms_dbfs=float(20 * np.log10(rms)), rail_samples=rail,
                                     clipped=clipped, clipped_fraction=clipped / expected if clipped is not None else None)
    return sources, levels


def compare_source(row, old, fields):
    for field in fields:
        if abs(row['source'][field] - old['source'][field]) > 1e-10:
            raise ValueError(f'Published receiver baseline {field} failed to reproduce')


def summarize(rows, seed):
    values = {arm: np.array([item[arm]['estoi'] for item in rows.values()]) for arm in ARMS}
    draws = np.random.default_rng(seed).integers(0, len(rows), size=(10000, len(rows)))
    contrasts = {}
    for arm in ('source', 'local', 'shifted'):
        differences = values['contextual'] - values[arm]
        low, high = np.quantile(np.median(differences[draws], axis=1), [0.025, 0.975])
        contrasts[arm] = dict(paired_median=float(np.median(differences)), positive=int((differences > 0).sum()),
                              paired_bootstrap_95=[float(low), float(high)])
    return dict(observations=len(rows), medians={a: float(np.median(v)) for a, v in values.items()},
                at_060={a: int((v >= 0.60).sum()) for a, v in values.items()}, contextual_minus=contrasts)


def score(seal_path):
    engine = shared_metric()
    sources, levels = inventory(seal_path, engine)
    metric = engine.prior_scorer()
    historical = read(checked(ACOUSTICS / 'spectrum-trajectory/acoustic.json', TRAJECTORY))
    def tracks(name):
        return {a: engine.load_wave(ROOT / r['path']) for a, r in sources[name].items()}
    groups = {}
    for name, (subdir, pin, count) in READINGS.items():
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
            compare_source(scores, historical['sources'][name][key], ('estoi', 'level_db', 'rail_fraction', 'clean_estoi'))
            result[key] = scores
        groups[name] = result
    known = read(checked(ACOUSTICS / 'waveform-speech-objective/level-calibration/fresh-eight.json', SEOUL_STOCK))
    decoder = checked(ROOT / 'work/evs_gcc_independent/EVS_dec', known['decoder_sha256'])
    if {r['source'] for r in known['sources']} != set(HOLDOUTS):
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
            compare_source(seoul[name], historical['sources']['seoul'][name], ('estoi', 'level_db', 'rail_fraction'))
    groups['seoul'] = seoul
    am_info = read(checked(ROOT / 'examples/receiver-control/estimated-speech/waveform-scores.json', RADIO))
    am, rate = sf.read(checked(FIELD / 'simulcast-validation/comparison/6100.wav', am_info['am_sha256']))
    if rate != 12000 or am.ndim != 1:
        raise ValueError('Different broadcast reference format')
    waves = tracks('nov28')
    radio = {}
    for a, b in ((57, 76), (95, 114)):
        key = f'{a}-{b}'
        radio[key] = {arm: metric.waveform_quality(wav[a * 32000:b * 32000], am, a * 50, 0, -326)
                      for arm, wav in waves.items()}
        compare_source(radio[key], historical['radio'][key], ('fixed', 'shifted'))
    summary = {name: summarize(rows, 2026120200 + i) for i, (name, rows) in enumerate(groups.items())}
    gain = {name: item['contextual_minus']['source']['paired_median'] for name, item in summary.items()}
    radio_gain = {key: row['contextual']['fixed'] - row['source']['fixed'] for key, row in radio.items()}
    two_controls = [name for name, item in summary.items() if all(item['contextual_minus'][a]['paired_median'] > 0 for a in ('local', 'shifted'))]
    gates = {
        'authored_gain_001_each': all(v >= 0.01 for v in gain.values()),
        'broadcast_gain_0005_both': all(v >= 0.005 for v in radio_gain.values()),
        'correct_broadcast_above_five_second_shift_both': all(v['contextual']['fixed'] > v['contextual']['shifted'] for v in radio.values()),
        'both_input_controls_beaten_in_two_cohorts': len(two_controls) >= 2,
        'all_eight_seoul_levels': all(abs(r['contextual']['level_db']) <= 6 for r in seoul.values()),
        'candidate_all_saturation_under_one_percent': all(r['contextual']['clipped_fraction'] < 0.01 for r in levels.values()),
    }
    return dict(protocol_sha256=PROTOCOL, scorer_sha256=digest(Path(__file__)), forecasts_sha256=digest(seal_path),
                published_scores_sha256=TRAJECTORY, published_forecasts_sha256=SOURCE_MANIFEST,
                released_baselines_reproduced=True, summary=summary, radio=radio, radio_contextual_minus_source=radio_gain,
                groups_beating_both_controls=two_controls, levels=levels, groups=groups, gates=gates, passes=all(gates.values()))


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
