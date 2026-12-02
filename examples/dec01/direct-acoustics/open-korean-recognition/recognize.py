"""Run a fixed local Korean recognizer on whole recordings before reading any word annotations."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import importlib.metadata
import json
from math import gcd
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from vosk import KaldiRecognizer, Model, SetLogLevel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STUDY = ROOT / 'work/dec02-spectrum'
SPEAKERS = ('s02', 's11', 's27', 's36')
ZIP_SHA = 'eea36124087fed26c59996a4761519458e3bd185e8ea9d9865ad8760c4a1d989'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def model_check(folder):
    zip_path = folder.parent / (folder.name + '.zip')
    if digest(zip_path) != ZIP_SHA or importlib.metadata.version('vosk') != '0.3.45':
        raise ValueError('wrong acoustic model or Vosk version')
    with ZipFile(zip_path) as z:
        for entry in z.infolist():
            if not entry.is_dir() and z.read(entry) != (folder.parent / entry.filename).read_bytes():
                raise ValueError('extracted acoustic model differs')


def recognize(model, wave, rate):
    div = gcd(rate, 16000)
    pcm = np.clip(np.rint(resample_poly(wave, 16000 // div, rate // div) * 32768), -32768, 32767).astype('<i2')
    rec = KaldiRecognizer(model, 16000)
    rec.SetWords(True)
    rows = []
    for at in range(0, len(pcm), 4000):
        if rec.AcceptWaveform(pcm[at:at + 4000].tobytes()):
            rows.extend(json.loads(rec.Result()).get('result', []))
    rows.extend(json.loads(rec.FinalResult()).get('result', []))
    return [(r['start'], r['end'], r['word']) for r in rows]


def speaker(task):
    person, folder = task
    SetLogLevel(-1)
    model = Model(str(folder))
    lexical = HERE.parent / 'intelligibility-training/held-out-words/result.json'
    pin = json.loads(lexical.read_bytes())['held_out_speakers'][person]
    older = json.loads((HERE.parent / 'korean-word-rf/waveform/result.json').read_bytes())['speakers'][person]
    src = json.loads((HERE.parent / 'vowel-korean/result.json').read_bytes())['provenance'][person]
    recordings = [('clean', ROOT / 'work/dec01-iq/seoul-speech/prepared' / person / 'input.pcm', src['files']['input.pcm']),
                  ('calibrated', STUDY / 'strong-words' / person / 'estimated.wav', pin['estimated_pcm_sha256']),
                  ('original_estimate', STUDY / 'korean-word-wave' / person / 'rx/rendered/ordered.wav', older['arms']['ordered']['wave_sha256'])]
    arms = {}
    for name, path, expected in recordings:
        if digest(path) != expected:
            raise ValueError('wrong source waveform')
        if name == 'clean':
            wave, rate = np.fromfile(path, '<i2').astype(float) / 32768, 32000
        else:
            wave, rate = sf.read(path)
        if wave.shape != (240 * 32000,) or rate != 32000:
            raise ValueError('waveform sample grid differs')
        arms[name] = dict(wave_sha256=expected, tokens=recognize(model, wave, rate))
    return person, dict(input_iq_sha256=pin['input_iq_sha256'], arms=arms)


def broadcast(folder):
    model = Model(str(folder))
    native = STUDY / 'simulcast-validation/receiver-estimated/estimated-speech/estimate-001.wav'
    am = STUDY / 'simulcast-validation/comparison/6100.wav'
    verified = json.loads((HERE.parent / 'simulcast-validation/pulse-envelope/receiver.json').read_bytes())
    if digest(native) != verified['delivered_wave_sha256'] or verified['delay_samples_at_12800hz'] != -326:
        raise ValueError('different received waveform or measured timing')
    segments = [(57, 76), (95, 114)]
    result = dict(drm={}, am={}, delivered_drm_sha256=verified['delivered_wave_sha256'], am_sha256=verified['am_sha256'])
    for start, stop in segments:
        wave, rate = sf.read(native, start=start * 32000, frames=(stop - start) * 32000)
        if rate != 32000 or len(wave) != 19 * 32000:
            raise ValueError('unexpected received PCM')
        result['drm'][str(start)] = recognize(model, wave, rate)
    if digest(am) != verified['am_sha256']:
        raise ValueError('different AM')
    audio, rate = sf.read(am)
    if rate != 12000:
        raise ValueError('unexpected AM sample rate')
    for start, stop in segments:
        grid = (start - 5.26 - 326 / 12800) * rate + np.arange(19 * rate)
        wave = np.interp(grid, np.arange(len(audio)), audio)
        result['am'][str(start)] = recognize(model, wave, rate)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('model', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    model_check(a.model)
    SetLogLevel(-1)
    with ProcessPoolExecutor(max_workers=2, max_tasks_per_child=1) as pool:
        results = dict(pool.map(speaker, [(person, a.model) for person in SPEAKERS]))
    data = dict(protocol_sha256=digest(HERE / 'protocol.md'), asr_model_sha256=ZIP_SHA,
                recognizer_sha256=digest(Path(__file__)), speakers=results, broadcast=broadcast(a.model))
    with a.output.open('x') as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
