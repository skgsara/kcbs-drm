"""Compare jointly sealed Korean timed hypotheses against authored and AM controls."""
from pathlib import Path
import sys

from run import (AC, ARMS, ASR, COHORTS, FIELD, HERE, LEXICAL, MODEL, PRIOR, PROTOCOL, RADIO,
                 RADIO_PATH, READINGS, checked, digest, module, read)


RADIO_REFERENCE = '6297c7a00b8830ae5f40561b7e6077b73efada8dbf07dc71954a34bb4bbc2701'
COMPARISONS = ('source', 'small', 'acoustic', 'shifted', 'level')


def better(candidate, other):
    return (candidate['edits'] < other['edits'] and
            candidate['exact_ordered_words'] > other['exact_ordered_words'])


def analyze_readings(name, arms, reader, metric):
    # The historical analyzer includes a secondary 'prior' comparison in addition
    # to its reproduced source, rotations and clean/stock checks. Supply the
    # level comparator in that slot and publish all five comparisons explicitly.
    names = {('prior' if key == 'level' else key): row for key, row in arms.items()}
    row = reader.analyze(name, names, metric)
    trials = row['arms']
    trials['level'] = trials.pop('prior')
    candidate = trials['candidate']
    tests = {arm: better(candidate['matched'], trials[arm]['matched']) for arm in COMPARISONS}
    tests['every_wrong_assignment'] = (candidate['wrong_at_least_as_many_words'] == 0 and
                                       candidate['wrong_at_most_as_many_edits'] == 0)
    row.update(comparisons=tests, criterion_passed=all(tests.values()))
    return row


def analyze_broadcast(arms, reader, metric):
    references, _, timing = reader.reference_controls()
    previous = reader.load_pinned(RADIO_PATH.parent / 'broadcast-result.json', RADIO_REFERENCE)
    rows = {}
    for name, item in arms.items():
        passages = {}
        for start, other in zip(reader.STARTS, reversed(reader.STARTS), strict=True):
            key = str(start)
            data = item['passages'][key]
            original = reader.ordered_words(data['tokens'], metric.hangul)
            rotated = reader.ordered_words(data['tokens'], metric.hangul, half_shift=True)
            target = references[key]
            passages[key] = dict(
                correct=reader.readback.compare(target, original, metric.distance),
                swapped_am=reader.readback.compare(references[str(other)], original, metric.distance),
                half_shifted_drm=reader.readback.compare(target, rotated, metric.distance),
                timed_tokens_sha256=data['timed_tokens_sha256'], hangul_sha256=reader.text_digest(original),
                half_shifted_hangul_sha256=reader.text_digest(rotated), am_hangul_sha256=reader.text_digest(target))
        rows[name] = dict(wav_sha256=item['wav_sha256'], passages=passages)
    if rows['source'] != previous['arms']['source']:
        raise ValueError('Changed previous receiver recognition or independent AM reference')
    gates = {}
    for key, trial in rows['candidate']['passages'].items():
        gates[key] = {arm: better(trial['correct'], rows[arm]['passages'][key]['correct'])
                      for arm in COMPARISONS}
        for control in ('swapped_am', 'half_shifted_drm'):
            gates[key][control] = better(trial['correct'], trial[control])
    return dict(arms=rows, gates=gates, passes=all(all(v.values()) for v in gates.values()),
                am_wav_sha256=timing['am_sha256'], iq_sha256=timing['programme_iq_sha256'],
                prior_am_and_source_receipt_sha256=RADIO_REFERENCE,
                drm_intervals_seconds=[[57, 76], [95, 114]], am_minus_drm_seconds=-5.26-326/12800)


def score(tokenfile, source_inventory, combined_seal_pin):
    folder = tokenfile.parent
    seal = read(checked(folder / 'combined-seal.json', combined_seal_pin))
    inputs = read(checked(folder / 'input.json', seal['input_sha256']))
    gate = read(checked(folder / 'gate.json', seal['gate_sha256']))
    assert inputs['sources'] == source_inventory and gate['trigger']
    assert seal['protocol_sha256'] == gate['protocol_sha256'] == PROTOCOL
    assert seal['model_sha256'] == MODEL and seal['recognizer_sha256'] == ASR
    assert seal['lexical_sha256'] == LEXICAL
    checked(AC / 'korean-readback/lexical.py', LEXICAL)
    assert seal['forecasts_sha256'] == gate['forecasts_sha256'] == inputs['forecasts_sha256']
    checked(HERE / 'run.py', seal['code_sha256'])
    checked(Path(__file__), seal['measure_sha256'])
    token = read(checked(tokenfile, seal['tokens_sha256']))['arms']
    assert set(token) == set(COHORTS)
    sys.path.insert(0, str(FIELD / 'open-speech/python'))
    readings = module('registered_readings_measure', checked(PRIOR / 'readings.py', READINGS))
    radio = module('registered_radio_measure', checked(RADIO_PATH, RADIO))
    for name, arms in token.items():
        assert set(arms) == set((*ARMS, 'level'))
        for arm, row in arms.items():
            assert row['wav_sha256'] == source_inventory[name][arm]['sha256']
            if name == 'nov28':
                assert set(row['passages']) == {'57', '95'}
                records = row['passages'].values()
            else:
                records = (row,)
            for data in records:
                assert data['timed_tokens_sha256'] == readings.lexical.hashed_json(data['tokens'])
                assert len(data['tokens']) == data.get('token_count', len(data['tokens']))
    metric = module('licensed_korean_edit_measure', checked(readings.lexical.OLD / 'score.py', readings.lexical.SCORER))
    authored = {k: analyze_readings(k, token[k], readings, metric) for k in ('kss', 'fleurs')}
    broadcast = analyze_broadcast(token['nov28'], radio, metric)
    return dict(protocol_sha256=PROTOCOL, combined_seal_sha256=combined_seal_pin,
                forecasts_sha256=seal['forecasts_sha256'], gate_sha256=seal['gate_sha256'],
                model_sha256=MODEL, recognizer_sha256=ASR, metric_sha256=readings.lexical.SCORER,
                level_controls=inputs['level_control'], authored=authored, broadcast=broadcast)
