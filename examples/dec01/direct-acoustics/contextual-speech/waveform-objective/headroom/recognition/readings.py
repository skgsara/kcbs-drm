"""Freeze unprompted whole-track KSS/FLEURS recognition and score the joint seal."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[3]
ROOT = ACOUSTICS.parents[2]
WORK = ROOT / 'work/dec02-spectrum'
sys.path[:0] = [str(ACOUSTICS / 'korean-readback'), str(WORK / 'open-speech/python')]
import lexical

PROTOCOL = '2f3114ab22390b78bc1a2d0463aeee3d652244d932972a921f9d9235213bc0c9'
FORECAST = 'a825153cb5379948d0887ba88c341f99746576cf8c002a8896f4c3bfe6d634ce'
LEXICAL = 'd8e723b790d28398f3dc04a0cb5db782a8d38099650323f553b343b7c97a5eaf'
KSS_TEXT = '86186c04d5e3580ee53d578e4ae6f5481a9c0f292af83b6fac8ff99e4a62bc72'
ARMS = ('source', 'prior', 'candidate')
COHORTS = {
    'kss': (WORK / 'kss-readback-labelled/frozen.json',
            '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d',
            ACOUSTICS / 'kss-readback/scores.json',
            'ace75389646cce9c00e8cc2a26aaaa6fc6bc979659b0f8f216b4497ebfa6e3d6', 32, 181),
    'fleurs': (WORK / 'korean-readback/bandwidth-control/frozen.json',
               '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59',
               ACOUSTICS / 'korean-readback/bandwidth-control/lexical.json',
               '9f539d43bb7247c1a662ea41633f51d1fe87159b3ed6c80ff534480ff69fab45', 24, 345),
}


def provenance():
    lexical.check(HERE / 'protocol.md', PROTOCOL)
    lexical.check(ACOUSTICS / 'korean-readback/lexical.py', LEXICAL)
    lexical.check(lexical.OLD / 'recognize.py', lexical.RECOGNIZER)
    return dict(protocol_sha256=PROTOCOL, forecast_sha256=FORECAST,
                code_sha256=lexical.digest(Path(__file__)), lexical_sha256=LEXICAL,
                recognizer_sha256=lexical.RECOGNIZER, model_sha256=lexical.ZIP_SHA)


def wave_jobs(jobs):
    forecast = lexical.read(lexical.check(HERE.parent / 'forecasts.json', FORECAST))['sources']
    if set(jobs) != set(COHORTS) or any(set(items) != set(ARMS) for items in jobs.values()):
        raise ValueError('Both three-arm authored programmes are required')
    files = []
    for cohort, (timeline, pin, *_rest) in COHORTS.items():
        seal = lexical.read(lexical.check(timeline, pin))
        for arm in ARMS:
            expected = forecast[cohort][arm]
            job = jobs[cohort][arm]
            if job['sha256'] != expected['sha256'] or expected['samples'] != seal['samples']:
                raise ValueError(f'Unexpected forecast or duration for {cohort}/{arm}')
            if arm == 'source' and job['sha256'] != seal['files']['waveform']['sha256']:
                raise ValueError(f'Unexpected released receiver recording for {cohort}')
            path = lexical.check(ROOT / Path(job['path']), job['sha256']).resolve()
            info = sf.info(path)
            if (info.samplerate, info.frames, info.channels, info.subtype) != (lexical.RATE, seal['samples'], 1, 'PCM_16'):
                raise ValueError(f'Incomplete or incompatible recording for {cohort}/{arm}')
            files.append((cohort, arm, path, job['sha256'], info.frames))
    return files


def recognize_one(job):
    cohort, arm, path, fingerprint, frames = job
    # Each child has a new Kaldi random state and sees only the complete recording.
    proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                           str(path), fingerprint, str(frames)], check=True, stdout=subprocess.PIPE)
    return cohort, arm, json.loads(proc.stdout)


def freeze(jobs, tokenfile):
    """Write the six full, unprompted hypotheses after the acoustic gate opens."""
    header = provenance()
    files = wave_jobs(jobs)
    lexical.model_check(lexical.MODEL)
    arms = {name: {} for name in COHORTS}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for name, arm, result in pool.map(recognize_one, files):
            arms[name][arm] = result
    record = dict(**header, arms=arms)
    lexical.save(Path(tokenfile), record)
    return record


def references(name, segments, metric):
    names = [row['filename'] for row in segments]
    if name == 'kss':
        path = lexical.check(COHORTS[name][0].parent / 'references.json', KSS_TEXT)
        texts = lexical.read(path)
    else:
        roster = {s['filename']: str(s['prompt_id']) for s in segments}
        path = lexical.check(WORK / 'korean-readback/dev.tsv', lexical.SOURCE_TSV)
        texts = {}
        with path.open(encoding='utf8') as table:
            for line in table:
                fields = line.rstrip('\r\n').split('\t')
                if len(fields) >= 6 and fields[1] in roster:
                    if fields[1] in texts or fields[0] != roster[fields[1]]:
                        raise ValueError('Ambiguous FLEURS reference mapping')
                    texts[fields[1]] = fields[3]
    if set(texts) != set(names) or len(set(names)) != len(names):
        raise ValueError(f'Incomplete {name} reference roster')
    return [[w for part in texts[n].split() if (w := metric.hangul(part))] for n in names]


def cyclic_scores(hypotheses, refs, metric):
    rotations = []
    for shift in range(len(refs)):
        rows = [lexical.compare(refs[(i+shift) % len(refs)], words, metric.distance)
                for i, words in enumerate(hypotheses)]
        rotations.append(lexical.aggregate(rows))
    matched = rotations[0]
    wrong = rotations[1:]
    return dict(matched=matched, rotations=rotations,
                wrong_at_least_as_many_words=sum(w['exact_ordered_words'] >= matched['exact_ordered_words'] for w in wrong),
                wrong_at_most_as_many_edits=sum(w['edits'] <= matched['edits'] for w in wrong),
                wrong_at_least_as_many_three_or_more=sum(w['three_or_more'] >= matched['three_or_more'] for w in wrong))


def analyze(name, arms, metric):
    timeline, seal_sha, published, score_sha, expected_n, expected_words = COHORTS[name]
    seal = lexical.read(lexical.check(timeline, seal_sha))
    earlier = lexical.read(lexical.check(published, score_sha))
    segments = seal['utterances']
    starts = np.array([row['start_sample'] for row in segments])
    old = earlier['aggregate']['waveform']
    if (len(segments) != expected_n or earlier['waveform_seal_sha256'] != seal_sha
            or arms['source']['wav_sha256'] != old['wav_sha256']
            or arms['source']['timed_tokens_sha256'] != old['timed_tokens_sha256']):
        raise ValueError(f'{name} fresh baseline differs from the original receiver or timed hypotheses')
    refs = references(name, segments, metric)
    if (sum(map(len, refs)) != expected_words or not all(refs) or
            any(lexical.hashed_json(words) != row['reference_words_sha256']
                for words, row in zip(refs, earlier['utterances'], strict=True))):
        raise ValueError(f'{name} reference normalization differs from the original benchmark')

    scored = {}
    for arm, row in arms.items():
        bins = lexical.assigned(row['tokens'], starts, seal['samples'])
        words = [[w for token in group if (w := metric.hangul(token))] for group in bins]
        if arm == 'source' and any(lexical.hashed_json(group) != prior['arms']['waveform']['hypothesis_words_sha256']
                                   for group, prior in zip(words, earlier['utterances'], strict=True)):
            raise ValueError(f'{name} source hypothesis binning differs from the original')
        result = cyclic_scores(words, refs, metric)
        scored[arm] = dict(**result, wav_sha256=row['wav_sha256'], timed_tokens_sha256=row['timed_tokens_sha256'])
    if scored['source']['rotations'][:2] != [old['matched'], old['rotated']]:
        raise ValueError(f'{name} source matched or rotated counts differ from released counts')
    candidate = scored['candidate']
    controls = [scored[arm]['matched'] for arm in ('source', 'prior')]
    better = all(candidate['matched']['exact_ordered_words'] > other['exact_ordered_words']
                 and candidate['matched']['edits'] < other['edits'] for other in controls)
    old_controls = {a: {k: earlier['aggregate'][a][k] for k in ('matched', 'rotated', 'wav_sha256', 'timed_tokens_sha256')}
                    for a in ('clean', 'stock')}
    return dict(arms=scored, original_controls=old_controls, reproduced_source=True,
                criterion_passed=better and not (candidate['wrong_at_least_as_many_words'] or candidate['wrong_at_most_as_many_edits']),
                earlier_scores_sha256=score_sha, timeline_sha256=seal_sha, source_iq_sha256=seal['iq_sha256'],
                reference_sha256=KSS_TEXT if name == 'kss' else lexical.SOURCE_TSV)


def score(tokenfile):
    """Return only aggregate counts and hashes, after the joint hypothesis seal."""
    path = Path(tokenfile)
    header = provenance()
    jointpath = path.with_name('combined-seal.json')
    joint = lexical.read(jointpath)
    lexical.check(path, joint['authored_token_sha256'])
    lexical.check(path.with_name('broadcast-tokens.json'), joint['broadcast_token_sha256'])
    token = lexical.read(path)
    if any(token.get(k) != v for k, v in header.items()):
        raise ValueError('Recognition code, model, protocol or forecast differs from the seal')
    frozen = lexical.read(lexical.check(HERE.parent / 'forecasts.json', FORECAST))['sources']
    jobs = {name: {arm: frozen[name][arm] for arm in ARMS} for name in COHORTS}
    files = wave_jobs(jobs)
    if set(token['arms']) != set(COHORTS) or any(set(rows) != set(ARMS) for rows in token['arms'].values()):
        raise ValueError('Incomplete six-arm hypothesis seal')
    for name, arm, _, h, _ in files:
        row = token['arms'][name][arm]
        if row['wav_sha256'] != h or row['timed_tokens_sha256'] != lexical.hashed_json(row['tokens']):
            raise ValueError(f'Changed recording or token sequence for {name}/{arm}')
    # No reference-bearing benchmark files are needed during recognition.
    source = lexical.check(lexical.OLD / 'score.py', lexical.SCORER)
    spec = spec_from_file_location('licensed_korean_cer', source)
    metric = module_from_spec(spec)
    spec.loader.exec_module(metric)
    return dict(**header, metric_sha256=lexical.SCORER, combined_seal_sha256=lexical.digest(jointpath),
                authored_token_sha256=joint['authored_token_sha256'], broadcast_token_sha256=joint['broadcast_token_sha256'],
                cohorts={name: analyze(name, token['arms'][name], metric) for name in COHORTS})


if __name__ == '__main__':
    # Internal child process, invoked once for a single complete track.
    path, pin, frames = sys.argv[1:]
    _, entry = lexical.listen(('full', Path(path), pin, int(frames)))
    print(json.dumps(entry, ensure_ascii=False))
