"""Compare unclued Korean ASR on eight IQ speech estimates and two real broadcast passages."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recognize import ROOT, ZIP_SHA, Model, SetLogLevel, digest, model_check, recognize
from score import annotations, distance, hangul, measure

PROTOCOL = '3e24695f1f91d166bfc58989203b46e8d4e574051118ba5d9e0cdc3817147ec5'
WORK = ROOT/'work/dec02-spectrum'
FRESH = WORK/'waveform-speech-objective/level-calibration/fresh-eight'
FIXTURES = WORK/'speaker-diversity/holdouts'
FIXTURES_SHA = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
MODEL = WORK/'open-speech/vosk-model-small-ko-0.22'
ARMS = ('baseline','mse','waveform','shuffled')


def read(path):
    return json.loads(path.read_bytes())


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f'checksum differs: {path}')
    return path


def recognize_speaker(job):
    name, seal, fixture = job
    SetLogLevel(-1)
    model = Model(str(MODEL))
    results = {}
    for arm in ('clean', *ARMS):
        if arm == 'clean':
            pin = fixture['files']['input.pcm']
            wave = np.fromfile(checked(FIXTURES/name/'input.pcm', pin), '<i2').astype(float)/32768
        else:
            pin = seal['arms'][arm]['wav_sha256']
            wave, rate = sf.read(checked(FRESH/name/(arm+'.wav'), pin))
            if rate != 32000:
                raise ValueError('wrong WAV sample rate')
        if wave.shape != (60*32000,):
            raise ValueError('wrong recognition duration')
        results[arm] = dict(wave_sha256=pin, tokens=recognize(model, wave, 32000))
    return name, results


def run_recognizer():
    model_check(MODEL)
    manifest = read(checked(FIXTURES/'manifest.json',FIXTURES_SHA))
    seal = read(FRESH/'seal.json')
    if (seal['holdout_manifest_sha256'] != FIXTURES_SHA or seal['number_of_sealed_wavs'] != 32
            or list(seal['sources']) != manifest['speakers']):
        raise ValueError('different sealed cohorts')
    jobs = []
    for name, receipt in manifest['receipts'].items():
        source = read(checked(FIXTURES/name/'manifest.json', receipt))
        jobs.append((name, seal['sources'][name], source))
    with ProcessPoolExecutor(max_workers=2, max_tasks_per_child=1) as pool:
        speakers = dict(pool.map(recognize_speaker, jobs))
    return dict(protocol_sha256=PROTOCOL, code_sha256=digest(Path(__file__)), asr_model_sha256=ZIP_SHA,
                seal_sha256=digest(FRESH/'seal.json'), speakers=speakers)


def score_interviews(tokens_path):
    tokens = read(tokens_path)
    if (tokens['protocol_sha256'] != PROTOCOL or tokens['seal_sha256'] != digest(FRESH/'seal.json')
            or tokens['code_sha256'] != digest(Path(__file__))):
        raise ValueError('unexpected recognition run')
    source_names = read(FIXTURES/'sources.json')['sources']
    archive = ROOT/'work/dec01-iq/seoul-speech/label.tgz'
    checked(archive, '63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b')
    rows = {}
    with tarfile.open(archive) as tar, ZipFile(BytesIO(tar.extractfile('label-TextGrid.zip').read())) as labels:
        for person, arms in tokens['speakers'].items():
            grid = labels.read(source_names[person]['recording']+'.TextGrid')
            ref, excluded = annotations(grid)
            info = {}
            for name in ('clean', *ARMS, 'shifted'):
                audio = arms['waveform' if name == 'shifted' else name]
                frame_tokens = []
                for a,b,word in audio['tokens']:
                    center = ((a+b)/2 + (30 if name == 'shifted' else 0)) % 60
                    frame_tokens.append((center,center,word))
                info[name] = dict(**measure(frame_tokens, ref[:2], excluded, 0), wave_sha256=audio['wave_sha256'])
            rows[person] = dict(reference_grid_sha256=sha256(grid).hexdigest(), arms=info)
    total = {}
    for name in next(iter(rows.values()))['arms']:
        sums = {k:sum(r['arms'][name][k] for r in rows.values()) for k in ('reference_characters','recognized_characters','edits')}
        total[name] = dict(**sums, character_error_rate=sums['edits']/sums['reference_characters'])
    return dict(protocol_sha256=PROTOCOL, token_file_sha256=digest(tokens_path), asr_model_sha256=ZIP_SHA,
                seal_sha256=tokens['seal_sha256'], speakers=rows, aggregate=total)


def score_broadcast(frozen):
    model_check(MODEL)
    SetLogLevel(-1)
    model = Model(str(MODEL))
    manifest = read(frozen/'frozen.json')
    previous_path = HERE.parents[1]/'simulcast-validation/donor-duration/recognition.json'
    prior = read(previous_path)['arms']['candidate']
    earlier = read(HERE.parent/'result.json')['broadcast']
    am = read(WORK/'open-speech/timed-words.json')['broadcast']['am']
    ref = {k:''.join(hangul(w) for _,_,w in v) for k,v in am.items()}
    for k, value in ref.items():
        if sha256(value.encode()).hexdigest() != earlier[k]['am_hypothesis_sha256']:
            raise ValueError('different AM recognition')
    # Kaldi's acoustic front end consumes a process-wide dither stream. Reproduce
    # the published ordering which preceded the duration baseline in that process.
    old = WORK/'simulcast-validation/donor-duration/primary'
    old_manifest = read(old/'frozen.json')
    for arm in ('deployed','matched'):
        entry = old_manifest['arms'][arm]
        path = checked(old/entry['file'],entry['sha256'])
        for start in (57,95):
            samples, rate = sf.read(path,start=start*32000,frames=19*32000)
            hyp = ''.join(hangul(w) for _,_,w in recognize(model,samples,rate))
            if sha256(hyp.encode()).hexdigest() != read(previous_path)['arms'][arm][str(start)]['recognized_sha256']:
                raise ValueError('different recognizer history before baseline')
    arms = {}
    for name, entry in manifest['arms'].items():
        path = checked(frozen/entry['file'], entry['sha256'])
        info = {}
        for start, other in ((57,95),(95,57)):
            wave, rate = sf.read(path,start=start*32000,frames=19*32000)
            if rate != 32000 or len(wave) != 19*32000:
                raise ValueError('different broadcast sample grid')
            text = ''.join(hangul(w) for _,_,w in recognize(model,wave,rate))
            score = dict(recognized_characters=len(text), am_characters=len(ref[str(start)]),
                         edits_vs_am=distance(ref[str(start)], text), edits_vs_other_am=distance(ref[str(other)],text),
                         recognized_sha256=sha256(text.encode()).hexdigest())
            if name == 'baseline' and score != prior[str(start)]:
                raise ValueError('baseline recognition differs from the previous duration candidate')
            info[str(start)] = score
        arms[name] = dict(wav_sha256=entry['sha256'], intervals=info)
    return dict(protocol_sha256=PROTOCOL, frozen_manifest_sha256=digest(frozen/'frozen.json'),
                asr_model_sha256=ZIP_SHA, prior_result_sha256=digest(previous_path), arms=arms)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action',required=True)
    r = sub.add_parser('recognize')
    r.add_argument('output', type=Path)
    for name in ('score','broadcast'):
        s = sub.add_parser(name)
        s.add_argument('input',type=Path)
        s.add_argument('output',type=Path)
    a = p.parse_args()
    checked(HERE/'protocol.md', PROTOCOL)
    if a.action == 'recognize':
        result = run_recognizer()
    elif a.action == 'score':
        result = score_interviews(a.input)
    else:
        result = score_broadcast(a.input)
    with a.output.open('x') as f:
        f.write(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
