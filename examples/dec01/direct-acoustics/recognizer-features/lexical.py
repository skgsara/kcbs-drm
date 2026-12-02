"""Reproduce Korean ASR call history for each frozen candidate and compare timed character counts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import multiprocessing
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'open-korean-recognition'
sys.path.insert(0, str(OLD))
from recognize import ROOT, ZIP_SHA, Model, SetLogLevel, digest, model_check, recognize

PROTOCOL = '691933cfd41cada0a381d4bd144261ea0f22d47b232a9d0ecbf1edd4a4ab8803'
PUBLISHED = 'c654db3baba76255fb09c3dd345e784225c1c7e2468b1bc913d3c97b94da73e1'
OLD_RECOGNIZER = 'f03e2a8166953c25ba274ce6481a762cfa33007ec1c70a68888f0f9f21697d68'
OLD_SCORER = 'b29e8a7eb229c6dfe764d2e87922bfdb7c39575c79a0c797fd8e5fd762acd7c9'
FIXTURE_SHA = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
ANNOTATIONS = '63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b'
CACHE = ROOT/'work/dec02-spectrum'
FIXTURES = CACHE/'speaker-diversity/holdouts'
ORIGINAL = CACHE/'waveform-speech-objective/level-calibration/fresh-eight'
SPEECH = CACHE/'open-speech'
MODEL = SPEECH/'vosk-model-small-ko-0.22'
SOURCES = tuple(f's{i:02d}' for i in range(5,41,5))
ARMS = ('prior','matched','candidate','shuffled')
PREFIX = ('clean','baseline','mse')


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def checked(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'changed file: {path}')
    return path


def token_hash(rows):
    return sha256(json.dumps(rows,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')).hexdigest()


def condition(work):
    """Verify all 36 prospective deliveries, including Hyun, before any ASR job."""
    checked(HERE/'protocol.md',PROTOCOL)
    checked(OLD/'recognize.py',OLD_RECOGNIZER)
    receipt = read(checked(OLD/'waveform-objective/interviews.json',PUBLISHED))
    fixtures = read(checked(FIXTURES/'manifest.json',FIXTURE_SHA))
    older = read(checked(ORIGINAL/'seal.json',receipt['seal_sha256']))
    sealed = read(work/'sealed.json')
    if (sealed['protocol_sha256'] != PROTOCOL or tuple(fixtures['speakers'])!=SOURCES or
            set(sealed['sources']) != {'librivox-ko-hyun-01',*SOURCES}):
        raise ValueError('different model protocol or source roster')
    checked(work/'fit.json',sealed['fit_sha256'])
    jobs = []
    for name,row in sealed['sources'].items():
        if tuple(row['arms']) != ARMS:
            raise ValueError('incomplete prospective conditions')
        n = (7500 if name == 'librivox-ko-hyun-01' else 3000)*640
        trials = {}
        for arm,info in row['arms'].items():
            p = checked(work/'waves'/name/(arm+'.wav'),info['wav_sha256'])
            desc = sf.info(p)
            if (desc.samplerate,desc.channels,desc.frames,desc.subtype) != (32000,1,n,'PCM_16') or info['samples']!=n:
                raise ValueError('changed model output layout')
            trials[arm] = (p, info['wav_sha256'])
        if name not in SOURCES:
            continue
        fixture = read(checked(FIXTURES/name/'manifest.json',fixtures['receipts'][name]))
        history = [(checked(FIXTURES/name/'input.pcm',fixture['files']['input.pcm']),fixture['files']['input.pcm'])]
        for arm in PREFIX[1:]:
            h = older['sources'][name]['arms'][arm]['wav_sha256']
            history.append((checked(ORIGINAL/name/(arm+'.wav'),h),h))
        if trials['prior'][1] != receipt['speakers'][name]['arms']['waveform']['wave_sha256']:
            raise ValueError('calibrated prior waveform differs from published lexical evaluation')
        for arm in ARMS:
            jobs.append((name,arm,history+[trials[arm]]))
    return jobs


def job(task):
    """One job per spawned process: the measured waveform always follows the same three calls."""
    name, arm, paths = task
    SetLogLevel(-1)
    model = Model(str(MODEL))
    history = {}
    for key,(p,h) in zip((*PREFIX,arm), paths, strict=True):
        checked(p,h)
        if key == 'clean':
            samples=np.fromfile(p,'<i2').astype(float)/32768
            rate=32000
        else:
            samples,rate=sf.read(p)
        if rate!=32000 or samples.shape!=(60*32000,):
            raise ValueError('unexpected recognition duration')
        rows=recognize(model,samples,rate)
        history[key]=dict(wave_sha256=h,timed_tokens_sha256=token_hash(rows))
    return name, arm, dict(prefix={k:history[k] for k in PREFIX},
                           **history[arm],tokens=rows)


def freeze(work, output, workers):
    jobs = condition(work)
    model_check(MODEL)
    sources = {name:{} for name in SOURCES}
    with ProcessPoolExecutor(max_workers=workers,max_tasks_per_child=1,mp_context=multiprocessing.get_context('spawn')) as pool:
        for name,arm,data in pool.map(job,jobs):
            if sources[name] and next(iter(sources[name].values()))['prefix']!=data['prefix']:
                raise ValueError('one or more identical prefix calls yielded different timed tokens')
            sources[name][arm] = data
            print('Recognized',name,arm,flush=True)
    if not all(tuple(v)==ARMS for v in sources.values()):
        raise ValueError('incomplete token freeze')
    save(output,dict(protocol_sha256=PROTOCOL,code_sha256=digest(Path(__file__)),
                     seal_sha256=digest(work/'sealed.json'),model_sha256=ZIP_SHA,speakers=sources))


def evaluate(work, token_path, output):
    # No target annotation is accessed during freeze. Require the full timed
    # token record from all 32 fresh processes before importing the annotation scorer.
    jobs=condition(work)
    tokens=read(token_path)
    if (tokens['protocol_sha256']!=PROTOCOL or tokens['code_sha256']!=digest(Path(__file__))
            or tokens['seal_sha256']!=digest(work/'sealed.json') or tokens['model_sha256']!=ZIP_SHA
            or tuple(tokens['speakers'])!=SOURCES):
        raise ValueError('unexpected token provenance')
    published=read(checked(OLD/'waveform-objective/interviews.json',PUBLISHED))
    old=read(checked(SPEECH/'waveform-eight-tokens.json',published['token_file_sha256']))
    for name,arm,paths in jobs:
        pieces=tokens['speakers'][name]
        data=pieces[arm]
        if tuple(pieces)!=ARMS or data['wave_sha256']!=paths[-1][1] or token_hash(data['tokens'])!=data['timed_tokens_sha256']:
            raise ValueError(f'incomplete or substituted token condition: {name}/{arm}')
        original=old['speakers'][name]
        for key in PREFIX:
            if (data['prefix'][key]['timed_tokens_sha256']!=token_hash(original[key]['tokens']) or
                    data['prefix'][key]['wave_sha256']!=original[key]['wave_sha256']):
                raise ValueError(f'historical warm-up transcript or source differs: {name}/{arm}/{key}')
        if arm=='prior' and data['timed_tokens_sha256']!=token_hash(original['waveform']['tokens']):
            raise ValueError('timed prior hypothesis differs from published run')
    checked(OLD/'score.py',OLD_SCORER)
    from score import annotations, measure
    recordings=read(FIXTURES/'sources.json')['sources']
    path=checked(ROOT/'work/dec01-iq/seoul-speech/label.tgz',ANNOTATIONS)
    results={}
    with tarfile.open(path) as archive, ZipFile(BytesIO(archive.extractfile('label-TextGrid.zip').read())) as labels:
        for name in SOURCES:
            grid=labels.read(recordings[name]['recording']+'.TextGrid')
            grid_hash=sha256(grid).hexdigest()
            previous=published['speakers'][name]
            if grid_hash!=previous['reference_grid_sha256']:
                raise ValueError('changed manual reference')
            refs, excluded=annotations(grid)
            entries={}
            for arm,data in tokens['speakers'][name].items():
                word_times=[]
                for lo,hi,word in data['tokens']:
                    mid=((lo+hi)/2)%60
                    word_times.append((mid,mid,word))
                measured=measure(word_times,refs[:2],excluded,0)
                score=dict(**measured,wave_sha256=data['wave_sha256'])
                if arm=='prior' and score!=previous['arms']['waveform']:
                    raise ValueError('prior character counts, edit bins or WAV hash differ from published result')
                entries[arm]=dict(**score,timed_tokens_sha256=data['timed_tokens_sha256'])
            results[name]=dict(reference_grid_sha256=grid_hash, reference_characters_by_bin=[len(v) for v in refs[:2]],
                               prefix=tokens['speakers'][name]['prior']['prefix'],arms=entries)
    totals={}
    for arm in ARMS:
        total={k:sum(row['arms'][arm][k] for row in results.values())
               for k in ('reference_characters','recognized_characters','edits')}
        if total['reference_characters']!=1308:
            raise ValueError('unexpected manual character denominator')
        totals[arm]=dict(**total, character_error_rate=total['edits']/1308)
    if totals['prior']!=published['aggregate']['waveform']:
        raise ValueError('prior pooled counts differ')
    saved={a:totals[a]['edits']-totals['candidate']['edits'] for a in ('prior','matched','shuffled')}
    save(output,dict(protocol_sha256=PROTOCOL,lexical_code_sha256=digest(Path(__file__)),
         recognizer_sha256=OLD_RECOGNIZER,metric_sha256=OLD_SCORER,vosk_model_sha256=ZIP_SHA,
         waveform_seal_sha256=tokens['seal_sha256'],timed_token_file_sha256=digest(token_path),
         historical_result_sha256=PUBLISHED,historical_token_file_sha256=published['token_file_sha256'],
         reference_annotation_archive_sha256=ANNOTATIONS,speakers=results,aggregate=totals,
         candidate_saved_edits=saved, lexical_gate_passed=all(saved[a]>=26 for a in ('prior','matched'))))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('recognize','score'))
    p.add_argument('work',type=Path)
    p.add_argument('tokens',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--workers',type=int,choices=range(1,5),default=4)
    args=p.parse_args()
    if args.action=='recognize':
        freeze(args.work,args.tokens,args.workers)
    elif args.output is None:
        p.error('score needs --output')
    else:
        evaluate(args.work,args.tokens,args.output)
