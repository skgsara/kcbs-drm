"""Validate six sealed EnCodec waveforms and compare them on the fixed Korean study panel."""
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
AC = HERE.parent
ROOT = AC.parents[2]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'acoustic-codec'
SPEC = spec_from_file_location('validated_speech_measures', AC/'contextual-speech/waveform-objective/score.py')
old = module_from_spec(SPEC)
SPEC.loader.exec_module(old)
PROTO = 'b5abe6c34e0726aa0386c7d5137542b677d3e82063a27b413319ea283aff7ffc'
ARMS = ('source', 'roundtrip', 'spectral', 'candidate', 'pure', 'shuffled')
checked, read, digest = old.checked, old.read, old.digest


def inventory(path, engine):
    checked(HERE/'protocol.md', PROTO)
    seal = read(path)
    if seal['protocol_sha256'] != PROTO:
        raise ValueError('Invalid study forecast')
    former = read(checked(FIELD/'spectrum-trajectory/sealed.json', old.SOURCE_MANIFEST))['sources']
    if set(seal['sources']) != {'kss', 'fleurs', 'nov28', *old.HOLDOUTS} or set(seal['sources']) != set(former):
        raise ValueError('Different registered forecast cases')
    levels = {}
    for name, arms in seal['sources'].items():
        if set(arms) != set(ARMS) or arms['source']['sha256'] != former[name]['shipped_wav_sha256']:
            raise ValueError('Baseline or comparison changed on '+name)
        base = engine.load_wave(checked(ROOT/arms['source']['path'], arms['source']['sha256']))
        zeros = ~np.any(base.reshape(-1, 640), axis=1)
        levels[name] = {}
        for arm in ARMS:
            row = arms[arm]
            wav = checked(ROOT/row['path'], row['sha256'])
            info = sf.info(wav)
            pcm = engine.load_wave(wav)
            expected = former[name]['words']*640
            if info.subtype != 'PCM_16' or info.samplerate != 32000 or info.channels != 1 or row['samples'] != len(pcm) or len(pcm) != expected:
                raise ValueError(f'Wrong signed wave clock for {name}/{arm}')
            rails = np.count_nonzero((pcm == -32768) | (pcm == 32767))
            clipped = row['clipped']
            if rails != row['rail_samples'] or (arm != 'source' and not (0 <= clipped <= rails)):
                raise ValueError(f'Incorrect level counters for {name}/{arm}')
            if np.any(pcm.reshape(-1, 640)[zeros]):
                raise ValueError(f'Silent words changed for {name}/{arm}')
            rms_dbfs = float(10 * np.log10(np.mean((pcm.astype(float)/32768.)**2)))
            levels[name][arm] = dict(samples=len(pcm), rms_dbfs=rms_dbfs, zeros_preserved=int(zeros.sum()), rail_samples=int(rails), clipped=clipped,
                                     clipped_fraction=clipped/len(pcm) if clipped is not None else None)
        for row in levels[name].values():
            row['gain_db_from_source'] = row['rms_dbfs'] - levels[name]['source']['rms_dbfs']
    return seal['sources'], levels


def summaries(rows, seed):
    values = {a: np.array([r[a]['estoi'] for r in rows.values()]) for a in ARMS}
    which = np.random.default_rng(seed).integers(len(rows), size=(10000, len(rows)))
    paired = {}
    for a, v in values.items():
        if a == 'candidate':
            continue
        difference = values['candidate']-v
        paired[a] = dict(paired_median=float(np.median(difference)), positive=int(np.sum(difference > 0)),
                         paired_bootstrap_95=np.quantile(np.median(difference[which], axis=1), [.025,.975]).tolist())
    return dict(medians={a: float(np.median(v)) for a, v in values.items()}, candidate_minus=paired,
                at_060={a: int((v >= .6).sum()) for a, v in values.items()})



def wrong_clock(samples, am, start):
    from pystoi import stoi

    grid = start*12000 - 63120 - 326*15/16 + np.arange(len(samples))*(3/8)
    lo, hi = int(np.floor(grid[0])), int(np.ceil(grid[-1])) + 1
    reference = np.interp(grid, np.arange(lo, hi), am[lo:hi])
    state = np.random.get_state()
    try:
        np.random.seed(20261202)
        return float(stoi(np.roll(reference, 4*32000), samples.astype(float)/32768, 32000, extended=True))
    finally:
        np.random.set_state(state)


def score(path):
    engine = old.shared_metric()
    sources, levels = inventory(path, engine)
    historical = read(checked(AC/'spectrum-trajectory/acoustic.json', old.TRAJECTORY))
    canon = engine.prior_scorer()

    def waves(name):
        return {a: engine.load_wave(ROOT/q['path']) for a, q in sources[name].items()}

    groups = {}
    for name, (subdir, pin, count) in old.READINGS.items():
        folder = FIELD/subdir
        registry = read(checked(folder/'frozen.json', pin))
        if len(registry['utterances']) != count:
            raise ValueError('Changed author reading count')
        targets = {a: engine.load_wave(checked(folder/registry['files'][a]['path'], registry['files'][a]['sha256'])) for a in ('stock','clean')}
        candidates = waves(name)
        rows = {}
        for i, item in enumerate(registry['utterances']):
            key = item['filename']
            sl = slice(item['start_sample'], item['end_sample'])
            row = {}
            for a, wave in candidates.items():
                row[a] = canon.quality(targets['stock'][sl], wave[sl], 20261202+i)
                row[a]['clean_estoi'] = canon.quality(targets['clean'][sl], wave[sl], 20261202+i)['estoi']
            old.compare_source(row, historical['sources'][name][key], ('estoi', 'level_db', 'clean_estoi', 'rail_fraction'))
            rows[key] = row
        groups[name] = rows
    known = read(checked(AC/'waveform-speech-objective/level-calibration/fresh-eight.json', old.SEOUL_STOCK))
    decoder = checked(ROOT/'work/evs_gcc_independent/EVS_dec', known['decoder_sha256'])
    if {r['source'] for r in known['sources']} != set(old.HOLDOUTS):
        raise ValueError('Changed Seoul speaker registry')
    seoul = {}
    with TemporaryDirectory() as scratch:
        for item in known['sources']:
            name = item['source']
            source = checked(FIELD/'speaker-diversity/holdouts'/name/'speech.192', item['reference_stream_sha256'])
            dest = Path(scratch)/(name+'.pcm')
            subprocess.run([decoder, '-q', '32', source, dest], check=True, capture_output=True)
            target = np.fromfile(checked(dest, item['reference_pcm_s16le_sha256']), dtype='<i2')
            seoul[name] = {a: canon.quality(target, y, item['estoi_seed']) for a, y in waves(name).items()}
            old.compare_source(seoul[name], historical['sources']['seoul'][name], ('estoi','level_db','rail_fraction'))
    groups['seoul'] = seoul
    info = read(checked(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json', old.RADIO))
    am, rate = sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav', info['am_sha256']))
    if rate != 12000 or am.ndim != 1:
        raise ValueError('Changed AM sample rate')
    candidates = waves('nov28')
    radio = {}
    for a, b in ((57, 76), (95, 114)):
        span = slice(a*32000, b*32000)
        label = f'{a}-{b}'
        radio[label] = {key: canon.waveform_quality(y[span], am, a*50, 0, -326) for key, y in candidates.items()}
        for arm, wave in candidates.items():
            radio[label][arm]['wrong_four_seconds'] = wrong_clock(wave[span], am, a)
        old.compare_source(radio[label], historical['radio'][label], ('fixed','shifted'))
    summary = {k: summaries(v, 2026120200+i) for i, (k, v) in enumerate(groups.items())}
    changes = {k:r['candidate']['fixed']-r['source']['fixed'] for k, r in radio.items()}
    readings = [summary[k]['candidate_minus'] for k in old.READINGS]
    seoul_contrast = summary['seoul']['candidate_minus']['source']
    gates = dict(
        paired_readings_gain_at_least_001=all(item['source']['paired_median'] >= .01 for item in readings),
        positive_median_seoul_and_six_improved=seoul_contrast['paired_median'] > 0 and seoul_contrast['positive'] >= 6,
        both_fixed_radio_scores_increase=all(delta > 0 for delta in changes.values()),
        both_fixed_radio_above_registered_four_second_rotation=all(
            r['candidate']['fixed'] > r['candidate']['wrong_four_seconds'] for r in radio.values()),
        both_reading_cohorts_beat_spectral_and_shuffle=all(
            row[other]['paired_median'] > 0 for row in readings for other in ('spectral', 'shuffled')),
        all_whole_sources_within_one_db=all(abs(row['candidate']['gain_db_from_source']) <= 1 for row in levels.values()),
        all_candidate_clipping_at_most_0_1pct=all(row['candidate']['clipped_fraction'] <= .001 for row in levels.values()))
    return dict(protocol_sha256=PROTO, forecasts_sha256=digest(path), scorer_sha256=digest(Path(__file__)),
                historical_released_scores_sha256=old.TRAJECTORY, heldout_forecast_panel_sha256=old.SOURCE_MANIFEST,
                previous_baselines_reproduced=True, historical_radio_rotation_seconds=5, registered_radio_rotation_seconds=4,
                summary=summary, radio=radio, radio_candidate_minus_source=changes, levels=levels, groups=groups,
                at_060_broadcast={arm:sum(r[arm]['fixed'] >= .60 for r in radio.values()) for arm in ARMS},
                gates=gates, passes=all(gates.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecasts', type=Path, default=WORK/'forecasts.json')
    parser.add_argument('--output', type=Path, default=HERE/'results.json')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        result = score(args.forecasts)
    with args.output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
