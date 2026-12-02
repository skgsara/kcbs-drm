"""Check and score the frozen acoustic-state forecasts without loading the model or its fit."""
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
WORK = FIELD/'acoustic-unit-sequence'
SPEC = spec_from_file_location('validated_speech_measures', AC/'contextual-speech/waveform-objective/score.py')
old = module_from_spec(SPEC)
SPEC.loader.exec_module(old)
PROTO = 'eb518dc3604280dee369aed4b5d1bafab27742e17d1d25a8da57bb74f1735fec'
ARMS = ('source', 'candidate', 'independent', 'waveform', 'shuffled', 'prior', 'fixed')
STRUCTURE = ('independent', 'waveform', 'shuffled')
checked, read, digest = old.checked, old.read, old.digest


def inventory(path, engine):
    checked(HERE/'protocol.md', PROTO)
    seal = read(path)
    if seal['protocol_sha256'] != PROTO:
        raise ValueError('Invalid study forecast')
    former = read(checked(FIELD/'spectrum-trajectory/sealed.json', old.SOURCE_MANIFEST))['sources']
    if set(seal['sources']) != set(former):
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
            levels[name][arm] = dict(samples=len(pcm), zeros_preserved=int(zeros.sum()), rail_samples=int(rails), clipped=clipped,
                                     clipped_fraction=clipped/len(pcm) if clipped is not None else None)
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
        old.compare_source(radio[label], historical['radio'][label], ('fixed','shifted'))
    summary = {k: summaries(v, 2026120200+i) for i, (k, v) in enumerate(groups.items())}
    changes = {k:r['candidate']['fixed']-r['source']['fixed'] for k, r in radio.items()}
    structure = [k for k,v in summary.items() if all(v['candidate_minus'][a]['paired_median'] > 0 for a in STRUCTURE)]
    gates = dict(all_three_authored_medians_gain_001=all(v['candidate_minus']['source']['paired_median'] >= .01 for v in summary.values()),
                 gain_0005_on_both_matched_broadcasts=all(d >= .005 for d in changes.values()),
                 all_structural_controls_beaten_on_two_cohorts=len(structure) >= 2,
                 all_source_clocks_preserved=True, candidate_all_clipped_below_1pct=all(v['candidate']['clipped_fraction'] < .01 for v in levels.values()),
                 all_eight_seoul_levels=all(abs(r['candidate']['level_db']) <= 6 for r in seoul.values()))
    return dict(protocol_sha256=PROTO, forecasts_sha256=digest(path), scorer_sha256=digest(Path(__file__)),
                previous_baselines_reproduced=True, summary=summary, radio=radio, radio_candidate_minus_source=changes,
                both_match_displaced_by_five_seconds=all(r['candidate']['fixed'] > r['candidate']['shifted'] for r in radio.values()),
                cohorts_beating_all_structural_controls=structure, levels=levels, groups=groups, gates=gates, passes=all(gates.values()))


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
