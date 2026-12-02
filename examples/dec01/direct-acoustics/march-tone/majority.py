"""Validate frequency-bin decisions supported by a majority of the fixed forest."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from levels import broadcast, describe, score, trained_models
from score import HERE, LABELS, ROOT, TONES, bank_pass, fingerprint, stock_words


def decision(row):
    return row['label'] if row['label'].isdigit() and row['label_votes'] > .5 else None


def source_results(path, pin, models):
    if fingerprint(path) != pin:
        raise ValueError(f"unexpected natural control {path}")
    words = stock_words(path)
    descriptions = [describe(words[i:i + 100]) for i in range(0, len(words) - 99, 100)]
    rows = score(descriptions, models)
    return dict(stream_sha256=pin, windows=len(rows),
                frequency_calls=dict(Counter(decision(r) for r in rows if decision(r) is not None)),
                decisions=[decision(r) for r in rows])


def natural(encoder, temp, models):
    sources = {}
    for pin in json.loads((HERE.parent / 'issue4-acelp/result.json').read_text())['sources']:
        name = pin['name']
        path = ROOT / 'work/dec01-iq/issue4-acelp/run1' / name / 'speech.192'
        sources[name] = source_results(path, pin['stream_sha256'], models)
    music = (('librosa-brahms', 'Hungarian_Dance_number_5_-_Allegro_in_F_sharp_minor_(string_orchestra).hq.ogg'),
             ('librosa-fishin', 'Karissa_Hobbs_-_Lets_Go_Fishin.hq.ogg'),
             ('librosa-vibeace', 'Kevin_MacLeod_-_Vibe_Ace.hq.ogg'))
    spec = importlib.util.spec_from_file_location('reference_encoder', HERE.parent / 'score.py')
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    cache = ROOT / 'work/dec01-iq/a1-baseline'
    for name, filename in music:
        pin = json.loads((cache / (name + '.json')).read_text())
        source = cache / 'sources' / name / filename
        if fingerprint(source) != pin['input_sha256']:
            raise ValueError(f"unexpected input audio for {name}")
        path = reference.create_stream(source, 90, encoder, temp)
        sources[name] = source_results(path, pin['encoder_stream_sha256'], models)
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projection', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    protocol = fingerprint(HERE / 'majority-protocol.md')
    if protocol != 'cd30a8d251a2d357468ad006ebf80729a85453f807cdf0d5c86484c32f5d49b3':
        raise ValueError('unexpected majority protocol')
    encoder = ROOT / 'work/evs_gcc_independent/EVS_cod'
    trials = []
    with TemporaryDirectory() as work:
        temp = Path(work)
        models = trained_models(encoder, temp)
        for i, db in enumerate((-7, -10, -15, -19, -24, -28, -33, -39)):
            for j, (offset, background) in enumerate(((0, None), (3, -51), (-3, -55))):
                for k, shift in enumerate((0, 85)):
                    data = bank_pass(encoder, temp, db, shift + offset, 400 + 6*i + 2*j + k, background, describe)
                    for label, row in zip(LABELS, score(data, models), strict=True):
                        actual = int(label) + offset + shift if label.isdigit() else None
                        expected = str(min(TONES, key=lambda f: abs(f - actual))) if actual else label
                        trials.append(dict(level=db, offset=offset, off_grid=bool(shift), actual_hz=actual,
                                           expected=expected, reported=decision(row), votes=row['label_votes']))
        controls = natural(encoder, temp, models)
    radio = broadcast(args.projection, models)
    cases = [r for r in trials if r['actual_hz'] is not None]
    grid = [r for r in cases if not r['off_grid']]
    called = [r for r in grid if r['reported'] is not None]
    outside = [r for r in cases if r['off_grid'] and r['expected'] != '1000']
    calls = [[decision(r) if 'label' in r else None for r in segment] for segment in radio.values()]
    correct = sum(r['reported'] == r['expected'] for r in called)
    gates = dict(selective_accuracy=bool(called) and correct >= .95 * len(called),
                 coverage=len(called) >= .2 * len(grid),
                 target_sensitivity=sum(r['reported'] == r['expected'] == '1000' for r in grid) >= 8,
                 grid_specificity=not any(r['reported'] == '1000' and r['expected'] != '1000' for r in grid),
                 offgrid_specificity=sum(r['reported'] == '1000' for r in outside) <= .01 * len(outside),
                 natural_specificity=sum(r['frequency_calls'].get('1000', 0) for r in controls.values()) <
                     .01 * sum(r['windows'] for r in controls.values()),
                 broadcast_tone=calls[0].count('1000') >= 24, broadcast_quiet=calls[1].count('1000') <= 1)
    result = dict(protocol_sha256=protocol, scorer_sha256=fingerprint(Path(__file__)),
                  model_sha256=fingerprint(HERE/'levels.py'), generator_sha256=fingerprint(HERE/'score.py'),
                  encoder_sha256=fingerprint(encoder), projection_sha256=fingerprint(args.projection),
                  gates=gates, grid_trials=len(grid), grid_calls=len(called), grid_correct=correct,
                  controls=controls, trials=trials, broadcast=radio)
    with args.output.open('x') as out:
        out.write(json.dumps(result, separators=(',', ':'), allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
