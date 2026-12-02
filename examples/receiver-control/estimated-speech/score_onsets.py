"""Compare both single-command playback modes at the two independently measured AM timings."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from verify import digest

HERE = Path(__file__).resolve().parent
SIMULCAST = HERE.parents[1] / 'dec01/direct-acoustics/simulcast-validation'
sys.path.insert(0, str(SIMULCAST / 'extended'))
from check_pcm import waveform_quality


def measure(folder):
    prior = json.loads((SIMULCAST / 'donor-duration/result.json').read_bytes())
    am_path = folder / 'comparison/6100.wav'
    if digest(am_path) != prior['am_sha256']:
        raise ValueError('different comparison recording')
    am, rate = sf.read(am_path)
    if rate != 12000:
        raise ValueError('different AM sample rate')
    results = {}
    for name, ledger, output in (('baseline', 'replays.json', 'receiver-estimated'),
                                 ('glottal', 'glottal-replays.json', 'receiver-onsets')):
        entry = json.loads((HERE / ledger).read_bytes())['nov28']
        file, = entry['files']
        path = folder / output / 'estimated-speech' / file['file']
        if digest(path) != file['sha256'] or file['first_slot'] != 0 or entry['silence_samples']:
            raise ValueError('different playback WAV or timeline')
        wave, rate = sf.read(path, dtype='int16')
        if rate != 32000 or wave.shape != (entry['estimated_samples'],):
            raise ValueError('different PCM grid')
        origin = 20 * file['first_tick']
        scores = {}
        for start in (57, 95):
            samples = wave[start * rate:(start + 19) * rate]
            score = waveform_quality(samples, am, origin + start * 50, origin, -326)
            if name == 'baseline':
                for key in ('fixed', 'shifted'):
                    np.testing.assert_allclose(score[key], prior['rows'][str(start)]['arms']['deployed'][key], atol=1e-10, rtol=0)
            scores[str(start)] = score
        results[name] = dict(wav_sha256=file['sha256'], intervals=scores)
    return dict(am_sha256=prior['am_sha256'], arms=results)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('simulcast_folder', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    scores = measure(a.simulcast_folder)
    with a.output.open('x') as f:
        f.write(json.dumps(scores, indent=2, allow_nan=False) + '\n')
