"""Score the packaged waveform-trained receiver at the two frozen broadcast timings."""
import argparse
import json
from pathlib import Path

import soundfile as sf

from score_onsets import HERE, SIMULCAST, digest, waveform_quality


def score(folder):
    prior = json.loads((SIMULCAST / 'waveform-objective/result.json').read_bytes())
    ledger = HERE / 'waveform-replays.json'
    entry = json.loads(ledger.read_bytes())['nov28']
    file, = entry['files']
    am_path = folder / 'comparison/6100.wav'
    estimate = folder / 'receiver-waveform/estimated-speech' / file['file']
    if (digest(am_path) != prior['reference_am_sha256'] or digest(estimate) != file['sha256']
            or entry['source_sha256'] != prior['source_iq_sha256']
            or entry['projection_sha256'] != prior['full_capture']['projection_sha256']
            or file['first_slot'] or entry['silence_samples']):
        raise ValueError('different receiver PCM, IQ, reference or timeline')
    am, am_rate = sf.read(am_path)
    pcm, rate = sf.read(estimate, dtype='int16')
    if am_rate != 12000 or rate != 32000 or pcm.shape != (entry['estimated_samples'],):
        raise ValueError('different sample grid')
    origin = 20 * file['first_tick']
    if origin != prior['full_capture']['first_slot']:
        raise ValueError('different counter alignment')
    intervals = []
    for old in prior['windows']:
        start, end = old['seconds']
        timing = waveform_quality(pcm[start * rate:end * rate], am, origin + start * 50, origin, -326)
        delta = {name: timing['fixed'] - row['fixed'] for name, row in old['arms'].items()}
        intervals.append(dict(seconds=[start, end], primary=old['primary'], fixed_estoi=timing['fixed'],
                              shifted_estoi=timing['shifted'], frames=timing['frames'], gain_over_previous_conditions=delta))
    return dict(iq_sha256=entry['source_sha256'], wav_sha256=file['sha256'], am_sha256=digest(am_path),
                replay_ledger_sha256=digest(ledger), previous_scores_sha256=digest(SIMULCAST / 'waveform-objective/result.json'),
                profile_sha256=entry['waveform_profile_sha256'], fixed_gain=entry['gain'],
                saturated_samples=entry['saturated_samples'], samples=pcm.size, intervals=intervals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('simulcast_folder', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = score(args.simulcast_folder)
    with args.output.open('x') as f:
        f.write(json.dumps(result,indent=2,allow_nan=False) + '\n')
