"""Gate and seal the blind six-arm Korean word test before reference scoring."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.io import wavfile


HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
AC = STUDY.parent
ROOT = AC.parents[2]
FIELD = ROOT / 'work/dec02-spectrum'
WORK = FIELD / 'acoustic-posterior'
PROTOCOL = 'af89aa6e9101f4c28241348466418818cb11b8fc7f878776b62603ae6268a267'
FORECAST = '946693b6d634939e82797df251cf570d659ef6a505672090c184153d7d8099b2'
PARENT = '23320420feda04932207ac27d5f008f1791e313dc6b9231ad22a5b0568ca52a1'
PRIOR = AC / 'contextual-speech/waveform-objective/headroom/recognition'
READINGS = '08f100885a3c7ab37ee495ad9f0c13393ecb9e27f40b3ba4194012019be5b9fe'
LEXICAL = 'd8e723b790d28398f3dc04a0cb5db782a8d38099650323f553b343b7c97a5eaf'
RADIO = 'eaa1582aa81aa8a951df57196711c8d2c29c402b1870a1c6bf1289c861d9d6d8'
RADIO_PATH = AC / 'neural-vocoder/recognition/broadcast.py'
ASR = 'f03e2a8166953c25ba274ce6481a762cfa33007ec1c70a68888f0f9f21697d68'
MODEL = 'eea36124087fed26c59996a4761519458e3bd185e8ea9d9865ad8760c4a1d989'
COHORTS = ('kss', 'fleurs', 'nov28')
ARMS = ('source', 'small', 'acoustic', 'candidate', 'shifted')


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Checksum differs: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path, document):
    with NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(document, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def immutable(path, document):
    if path.exists():
        if read(path) != document:
            raise ValueError(f'Previous stage differs at {path}')
    else:
        save(path, document)


def module(name, path):
    spec = spec_from_file_location(name, path)
    obj = module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def evaluate_gate(forecast, acoustic, phonetic):
    checked(HERE / 'protocol.md', PROTOCOL)
    checked(STUDY / 'protocol.md', PARENT)
    pin = digest(checked(forecast, FORECAST))
    score, classes = read(acoustic), read(phonetic)
    assert pin == score['forecasts_sha256'] == classes['forecast_sha256']
    assert PARENT == score['protocol_sha256'] == classes['protocol_sha256']
    checked(STUDY / 'score.py', score['scorer_sha256'])
    checked(STUDY / 'phonetic_score.py', classes['scorer_sha256'])
    checked(STUDY / 'phonetic-metric.md', classes['method_sha256'])
    predictions = read(forecast)
    assert predictions['protocol_sha256'] == PARENT
    assert len(predictions['sources']) == 11 and all(
        set(row) == set(ARMS) | {'fixed'} for row in predictions['sources'].values())
    assert set(COHORTS).issubset(predictions['sources'])
    improvements = {}
    readable = {}
    for name, expected in [('kss', 32), ('fleurs', 24)]:
        group = score['groups'][name]
        assert len(group) == expected
        improvements[name] = median(v['candidate']['estoi'] - v['source']['estoi'] for v in group.values())
        readable[name] = improvements[name] >= .01
    class_checks = {}
    for key in ('kss', 'fleurs', 'nov28-57-76', 'nov28-95-114'):
        cohort = classes['results'][key]
        rows = cohort['utterances']
        scores = {arm: median(row[arm]['native']['matched']['three_family'] for row in rows)
                  for arm in ('candidate', 'source', 'acoustic')}
        assert all(abs(v - cohort['medians'][arm]['matched']['three_family']) < 1e-10
                   for arm, v in scores.items())
        comparators = ('source', 'acoustic') if key in readable else ('source',)
        class_checks[key] = all(scores['candidate'] < scores[arm] for arm in comparators)
    assert class_checks == classes['phonetic_criteria']
    acoustic_trigger, phonetic_trigger = any(readable.values()), all(class_checks.values())
    assert acoustic_trigger == score['recognition']['readback_estoi_trigger']
    assert phonetic_trigger == classes['phonetic_recognition_trigger']
    radio = {key: arm['candidate']['fixed'] - arm['source']['fixed'] for key, arm in score['radio'].items()}
    assert set(radio) == {'57-76', '95-114'}
    assert (all(v > 0 for v in radio.values()) == score['recognition']['radio_both_matched_estoi_gain'])
    return dict(protocol_sha256=PROTOCOL, parent_protocol_sha256=PARENT,
                forecasts_sha256=pin, acoustic_sha256=digest(acoustic), phonetic_sha256=digest(phonetic),
                readback_paired_median_estoi=improvements, matched_broadcast_estoi_change=radio,
                phonetic_comparisons=class_checks, acoustic_trigger=acoustic_trigger,
                phonetic_trigger=phonetic_trigger, trigger=acoustic_trigger or phonetic_trigger)


def rms(pcm):
    return float(np.sqrt(np.mean(np.square(pcm, dtype=np.float64))))


def level_only(source, candidate, windows):
    result = source.copy()
    measures = []
    for start, stop in windows:
        base, model = source[start:stop], candidate[start:stop]
        source_level, model_level = rms(base), rms(model)
        if not source_level:
            raise ValueError('No nonzero samples for registered level condition')
        ratio = model_level / source_level
        raw = np.rint(base.astype(float) * ratio)
        saturated = np.count_nonzero((raw < -32768) | (raw > 32767))
        result[start:stop] = np.clip(raw, -32768, 32767).astype('<i2')
        measures.append(dict(start_sample=start, stop_sample=stop, gain=ratio,
                             clipped=int(saturated), source_rms=source_level,
                             candidate_rms=model_level, achieved_rms=rms(result[start:stop])))
    return result, measures


def inventory(forecast, folder):
    sources = read(forecast)['sources']
    previous = read(checked(FIELD / 'spectrum-trajectory/sealed.json',
                            'f7ca98d6b7a8851c829bf2da5c925ea28b4adff6f63e3bbf527aa2a97b5511a6'))['sources']
    jobs, levels = {}, {}
    for name in COHORTS:
        rows = sources[name]
        expected = previous[name]['words'] * 640
        assert rows['source']['sha256'] == previous[name]['shipped_wav_sha256']
        jobs[name] = {}
        for arm in ARMS:
            path = checked(ROOT / rows[arm]['path'], rows[arm]['sha256'])
            rate, wave = wavfile.read(path, mmap=True)
            assert rate == 32000 and wave.shape == (expected,) and wave.dtype == np.int16
            jobs[name][arm] = dict(path=str(path), sha256=rows[arm]['sha256'], samples=expected)
        waves = [wavfile.read(jobs[name][arm]['path'], mmap=True)[1] for arm in ('source', 'candidate')]
        windows = [(0, expected)] if name != 'nov28' else [(s * 32000, (s + 19) * 32000) for s in (57, 95)]
        adjusted, levels[name] = level_only(*waves, windows)
        target = folder / (name + '-level.wav')
        if target.exists():
            rate, prior = wavfile.read(target, mmap=True)
            assert rate == 32000 and prior.dtype == np.int16 and np.array_equal(prior, adjusted)
        else:
            wavfile.write(target, 32000, adjusted)
        jobs[name]['level'] = dict(path=str(target), samples=expected, sha256=digest(target))
    return dict(sources=jobs, level_control=levels, forecasts_sha256=digest(forecast))


def recognize(args):
    name, arm = args.name, args.arm
    gate = read(checked(args.out / 'gate.json', args.gate_pin))
    if not gate['trigger']:
        raise ValueError('Closed word-recognition trigger')
    jobs = read(checked(args.out / 'input.json', args.input_pin))
    row = jobs['sources'][name][arm]
    path = checked(Path(row['path']), row['sha256'])
    checked(AC / 'open-korean-recognition/recognize.py', ASR)
    checked(AC / 'korean-readback/lexical.py', LEXICAL)
    sys.path.insert(0, str(FIELD / 'open-speech/python'))
    if name == 'nov28':
        previous = module('previous_radio', checked(RADIO_PATH, RADIO))
        assert previous.ZIP_SHA == MODEL
        previous.model_check(previous.readback.MODEL)
        _, result = previous.listen((arm, path, row['sha256']))
    else:
        readings = module('previous_readings', checked(PRIOR / 'readings.py', READINGS))
        assert readings.lexical.ZIP_SHA == MODEL
        readings.lexical.model_check(readings.lexical.MODEL)
        _, result = readings.lexical.listen((arm, path, row['sha256'], row['samples']))
    assert result['wav_sha256'] == row['sha256']
    save(args.out / f'{name}-{arm}-tokens.json',
         dict(gate_sha256=args.gate_pin, input_sha256=args.input_pin,
              recognizer_sha256=ASR, model_sha256=MODEL, lexical_sha256=LEXICAL,
              wrapper_sha256=digest(Path(__file__)), listener_sha256=RADIO if name == 'nov28' else READINGS,
              result=result))


def main(args):
    if args.action == '_recognize':
        recognize(args)
        return
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    gate = evaluate_gate(args.forecasts, args.acoustic, args.phonetic)
    immutable(out / 'gate.json', gate)
    if not gate['trigger'] or args.action == 'gate':
        print('Lexical trigger:', gate['trigger'])
        return
    jobs = inventory(args.forecasts, out)
    immutable(out / 'input.json', jobs)
    gate_pin, input_pin = (digest(out / filename) for filename in ('gate.json', 'input.json'))
    names = [(n, a) for n in COHORTS for a in (*ARMS, 'level')]
    def child(pair):
        name, arm = pair
        saved = out / f'{name}-{arm}-tokens.json'
        if saved.exists():
            previous = read(saved)
            assert previous['gate_sha256'] == gate_pin and previous['input_sha256'] == input_pin
            assert previous['model_sha256'] == MODEL and previous['recognizer_sha256'] == ASR
            assert previous['wrapper_sha256'] == digest(Path(__file__))
            assert previous['lexical_sha256'] == digest(checked(AC / 'korean-readback/lexical.py', LEXICAL))
            listener = checked(RADIO_PATH, RADIO) if name == 'nov28' else checked(PRIOR / 'readings.py', READINGS)
            assert previous['listener_sha256'] == digest(listener)
            assert previous['result']['wav_sha256'] == jobs['sources'][name][arm]['sha256']
            return
        subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '_recognize', '--out', str(out),
                        '--name', name, '--arm', arm, '--gate-pin', gate_pin, '--input-pin', input_pin],
                       env=dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1'), check=True)
    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(child, names))
    records = {name: {} for name in COHORTS}
    for name, arm in names:
        result = read(out / f'{name}-{arm}-tokens.json')['result']
        assert result['wav_sha256'] == jobs['sources'][name][arm]['sha256']
        records[name][arm] = result
    token = out / 'tokens.json'
    immutable(token, dict(arms=records))
    combined = out / 'combined-seal.json'
    immutable(combined, dict(protocol_sha256=PROTOCOL, code_sha256=digest(Path(__file__)), recognizer_sha256=ASR,
                        model_sha256=MODEL, gate_sha256=gate_pin, input_sha256=input_pin,
                        forecasts_sha256=digest(args.forecasts), tokens_sha256=digest(token),
                        authored_listener_sha256=READINGS, radio_listener_sha256=RADIO, lexical_sha256=LEXICAL,
                        measure_sha256=digest(HERE / 'measure.py')))
    scoring = module('acoustic_posterior_lexical_measures', HERE / 'measure.py')
    immutable(out / 'results.json', scoring.score(token, jobs['sources'], digest(combined)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('gate', 'run', '_recognize'))
    parser.add_argument('--out', type=Path, default=WORK / 'recognition')
    parser.add_argument('--forecasts', type=Path, default=WORK / 'forecasts.json')
    parser.add_argument('--acoustic', type=Path, default=STUDY / 'results.json')
    parser.add_argument('--phonetic', type=Path, default=STUDY / 'phonetic-results.json')
    parser.add_argument('--name', choices=COHORTS)
    parser.add_argument('--arm', choices=(*ARMS, 'level'))
    parser.add_argument('--gate-pin')
    parser.add_argument('--input-pin')
    main(parser.parse_args())
