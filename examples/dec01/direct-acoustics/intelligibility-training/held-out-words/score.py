"""Evaluate two fixed IQ-only renderers on five known Korean words from four held-out speakers."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from sklearn.metrics import confusion_matrix
from pystoi import stoi

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
WORD = ACOUSTICS / 'korean-word-rf'
sys.path[:0] = [str(WORD / 'waveform'), str(WORD)]
from score_wave import mel_features
from lexical import fit, predict
from evaluate_words import balanced
from run import digest

SPEAKERS = ('s02', 's11', 's27', 's36')


def load_tokens(folder, original):
    result = {}
    for person, expected in original['prepared_sha256'].items():
        path = folder / (person + '.npz')
        if digest(path) != expected:
            raise ValueError('annotated token cache differs')
        with np.load(path, allow_pickle=False) as z:
            result[person] = {k:z[k] for k in ('frames', 'clean', 'duration', 'y')}
    return result


def guesses(model, features):
    return predict(model, features.reshape(len(features), -1)).argmax(axis=1)


def measure(new, base, token_folder):
    prior = json.loads((WORD / 'result.json').read_bytes())
    waves = json.loads((WORD / 'waveform/result.json').read_bytes())['speakers']
    model = json.loads((HERE.parent / 'receiver-model.json').read_bytes())
    tokens = load_tokens(token_folder, prior)
    donors = sorted(set(tokens) - set(SPEAKERS))
    if sorted(p for p in model['correction_donors'] if p in tokens) != donors:
        raise ValueError('unseen voices overlap the model fit')
    x = np.concatenate([tokens[p]['clean'] for p in donors])
    y = np.concatenate([tokens[p]['y'] for p in donors])
    durations = np.concatenate([tokens[p]['duration'] for p in donors])
    clean_model = fit(x.reshape(len(x), -1), y)
    duration_model = fit(durations[:, None], y)
    results = {}
    for p in SPEAKERS:
        source = new / p
        estimate = json.loads((source / 'report.json').read_bytes())
        baseline = waves[p]
        if (estimate['input_iq_sha256'] != baseline['iq_sha256'] or estimate['projection_sha256'] != baseline['native_projection_sha256']
                or estimate['model_sha256'] != model['model_sha256'] or estimate['frame_count'] != 12000):
            raise ValueError('source, projection, frame count or model differs')
        path = source / 'estimated.wav'
        original = base / p / 'rx/rendered/ordered.wav'
        if (digest(path) != estimate['waveforms']['estimated']['sha256'] or digest(original) != baseline['arms']['ordered']['wave_sha256']):
            raise ValueError('estimated waveform differs')
        rate, stronger = wavfile.read(path)
        rate2, older = wavfile.read(original)
        if rate != 32000 or rate2 != rate or stronger.dtype != np.int16 or len(stronger) != len(older):
            raise ValueError('delivered PCM format or rate differs')
        stronger = stronger.astype(float) / 32768
        t = tokens[p]
        targets = t['y']
        prediction = dict(clean=guesses(clean_model, t['clean']), duration=guesses(duration_model, t['duration'][:, None]))
        for name, wave in [('calibrated_pcm16', stronger), ('original', older), ('shifted', np.roll(stronger, 20 * rate))]:
            prediction[name] = guesses(clean_model, mel_features(wave, t['frames']))
        cms = {k:confusion_matrix(targets, v, labels=np.arange(5)).tolist() for k, v in prediction.items()}
        stream = ROOT / 'work/dec01-iq/seoul-speech/prepared' / p / 'speech.192'
        if digest(stream) != baseline['source_stream_sha256']:
            raise ValueError('source stock EVS stream differs')
        with TemporaryDirectory() as tmp:
            pcm = Path(tmp) / 'stock.s16'
            subprocess.run([ROOT / 'work/evs_gcc_independent/EVS_dec', '-q', '32', stream, pcm], capture_output=True, check=True)
            if digest(pcm) != baseline['stock_pcm_sha256']:
                raise ValueError('stock decode differs')
            truth = np.fromfile(pcm, '<i2').astype(float) / 32768
            np.random.seed(20261202)
            quality = float(stoi(truth, stronger, rate, extended=True))
        results[p] = dict(tokens=len(targets), class_counts=np.bincount(targets, minlength=5).tolist(),
                          new_estoi=quality, original_estoi=baseline['arms']['ordered']['estoi'],
                          estimated_pcm_sha256=digest(path), input_iq_sha256=baseline['iq_sha256'], matrices=cms)
    combined = {}
    for name in next(iter(results.values()))['matrices']:
        matrix = np.sum([r['matrices'][name] for r in results.values()], axis=0)
        combined[name] = dict(balanced_accuracy=float(balanced(matrix)), matrix=matrix.tolist())
    return dict(protocol_sha256=digest(HERE / 'protocol.md'), scorer_sha256=digest(Path(__file__)), model_sha256=model['model_sha256'],
                donors=donors, classes=prior['classes'], held_out_speakers=results, combined=combined)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('strong', 'original', 'tokens', 'output'):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    rows = measure(a.strong, a.original, a.tokens)
    with a.output.open('x') as f:
        f.write(json.dumps(rows, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
