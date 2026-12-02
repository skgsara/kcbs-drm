"""Write a compact receipt from the three complete March frequency experiments."""
import argparse
from collections import Counter
import json
from pathlib import Path

import sklearn

from score import fingerprint


def counts(values):
    return dict(sorted(Counter(values).items()))


def unrestricted(data, speech_field, mode_field):
    tones = [r for r in data['synthetic'] if r['truth'].isdigit()]
    return dict(synthetic_tones=len(tones), exact_bin=sum(r['label'] == r['truth'] for r in tones),
                exact_bin_mode_only=sum(r[mode_field] == r['truth'] for r in tones),
                predictions_at_1000=[r['label'] for r in tones if r['truth'] == '1000'],
                on_speech={name: counts(r['label'] for r in rows) for name, rows in data[speech_field].items()},
                on_air={key: dict(observed_frames=sum(r['observed'] for r in rows),
                                  frequencies=counts(r.get('label', 'unavailable') for r in rows),
                                  mode_only=counts(r.get(mode_field, 'unavailable') for r in rows))
                        for key, rows in data['broadcast'].items()}, gates=data['gates'])


def majority(data):
    trials = [r for r in data['trials'] if r['actual_hz'] is not None]
    conditions = {}
    for key, off_grid in (('grid', False), ('off_grid', True)):
        part = [r for r in trials if r['off_grid'] == off_grid]
        called = [r for r in part if r['reported'] is not None]
        conditions[key] = dict(trials=len(part), calls=len(called), correct=sum(r['reported'] == r['expected'] for r in called),
                               target_trials=sum(r['expected'] == '1000' for r in part),
                               actual_hz_for_1000_calls=counts(str(r['actual_hz']) for r in called if r['reported'] == '1000'),
                               correct_1000=sum(r['reported'] == r['expected'] == '1000' for r in part),
                               false_1000=sum(r['reported'] == '1000' and r['expected'] != '1000' for r in part))
    return dict(**conditions, natural={name: {k: source[k] for k in ('windows', 'frequency_calls', 'stream_sha256')}
                                       for name, source in data['controls'].items()},
                on_air={key: counts(r['label'] if r.get('label_votes', 0) > .5 and r['label'].isdigit() else 'no_call'
                                    for r in rows) for key, rows in data['broadcast'].items()}, gates=data['gates'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('receiver_dir', type=Path)
    p.add_argument('nearest', type=Path)
    p.add_argument('levels', type=Path)
    p.add_argument('majority', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    reports = [json.loads(path.read_bytes()) for path in (args.nearest, args.levels, args.majority)]
    rx = json.loads((args.receiver_dir / 'report.json').read_bytes())
    projection = fingerprint(args.receiver_dir / rx['direct_slots']['file'])
    if any(r['projection_sha256'] != projection for r in reports):
        raise ValueError('experiments and receiver use different native projections')
    summary = dict(source_sha256=fingerprint(Path(rx['source'])), projection_sha256=projection,
                   source_sample_pairs=rx['sample_pairs'], consumed_sample_pairs=rx['consumed_sample_pairs'],
                   service=rx['service_labels'], complete_groups=rx['unique_complete_counters'],
                   verified_words=rx['coverage']['supplied_audio_words'], sklearn=sklearn.__version__,
                   nearest=unrestricted(reports[0], 'speech', 'mode_only'),
                   levels=unrestricted(reports[1], 'natural_speech', 'mode'), majority=majority(reports[2]),
                   full_receipts={key: fingerprint(path) for key, path in
                                  (('nearest', args.nearest), ('levels', args.levels), ('majority', args.majority))})
    with args.output.open('x') as out:
        out.write(json.dumps(summary, indent=2, allow_nan=False) + '\n')
