"""Freeze signed transition templates from a single previously replayed DRM IQ."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path[:0] = [str(ROOT / 'scripts'), str(HERE.parents[1] / 'intelligibility-training')]
from estimate_kcbs_speech import DIRECT, MODEL, MODEL_SHA, observed
from evs_transition_glottal import transition_glottal
from kcbs_glottal_waveform import RATE, SPAN, minimum_phase
from receiver import estimate

PROTOCOL = '58384bb004a05df9b87feea39759b0c45e65e216ebe7ff7b02769abd9f409288'
ORIGIN = 20 * 131742453
PLAYBACK = ROOT / 'examples/receiver-control/estimated-speech/glottal-replays.json'
BANDPASS = butter(4, (200,4000), btype='bandpass', fs=RATE, output='sos')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def template(prototype, bands):
    core = resample_poly(np.pad(prototype.astype(float), (0,64)), 5, 2)
    signal = np.convolve(core, minimum_phase(bands))[:SPAN]
    signal = sosfiltfilt(BANDPASS, np.pad(signal, 512))[512:512 + SPAN]
    norm = np.linalg.norm(signal)
    if not np.isfinite(norm) or norm <= 0:
        raise ValueError('invalid observed template')
    return signal / norm


def freeze(native, out):
    baseline = json.loads(PLAYBACK.read_bytes())['nov28']
    projection = native / 'transport/direct-slots.npz'
    pcm = native / 'estimated-speech/estimate-001.wav'
    if (digest(HERE / 'protocol.md') != PROTOCOL or digest(projection) != baseline['projection_sha256']
            or digest(pcm) != baseline['files'][0]['sha256'] or digest(MODEL) != MODEL_SHA):
        raise ValueError('different protocol, model or reception')
    coords, words = observed(projection)
    np.testing.assert_array_equal(coords, ORIGIN + np.arange(14840))
    data = transition_glottal(words, np.broadcast_to(DIRECT, words.shape))
    rows = data['source_row']
    signals = []
    for start in range(0, len(words), 6000):
        stop = min(start + 6000, len(words))
        left, right = max(0, start-50), min(len(words), stop+50)
        _, _, bands = estimate(words[left:right], MODEL, return_bands=True)
        for i in np.flatnonzero((rows >= start) & (rows < stop)):
            signals.append(template(data['prototype'][i], bands[rows[i] - left]))
    if len(signals) != baseline['glottal_onset_slots']:
        raise ValueError('missing template')
    out.mkdir(parents=True, exist_ok=False)
    path = out / 'observed.npz'
    np.savez_compressed(path, row=rows, mode=words[rows,0], sign=data['sign_bit'], templates=np.array(signals))
    result = dict(protocol_sha256=PROTOCOL, generator_sha256=digest(Path(__file__)), direct_projection_sha256=digest(projection),
                  model_sha256=MODEL_SHA, iq_sha256=baseline['source_sha256'], playback_wav_sha256=digest(pcm),
                  first_native_slot=ORIGIN, complete_slots=len(words), direct_templates=len(rows), observed_sha256=digest(path))
    with (out / 'manifest.json').open('x') as f:
        f.write(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receiver', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        freeze(args.receiver, args.output)
