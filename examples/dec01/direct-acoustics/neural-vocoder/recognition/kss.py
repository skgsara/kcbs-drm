"""Run the released whole-track Korean recognizer on the two frozen KSS treatments."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
import multiprocessing
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
STUDY = ROOT/'work/dec02-spectrum'
WORK = STUDY/'neural-vocoder/recognition'
RECEIPT = WORK.parent/'sealed.json'
PRIOR = ACOUSTICS/'kss-readback'
LABELLED = STUDY/'kss-readback-labelled'
RAW = STUDY/'kss-readback'
sys.path.insert(0, str(ACOUSTICS/'korean-readback'))
import lexical

PROTOCOL = '22004aa85963f1006d2f4c4b047593adb36fc8304bc2fd3eedcd69ec16f1e52b'
ACOUSTIC_PROTOCOL = 'f407ebc3f8e12dde3564a99d723e0569b1a67eeed6213b5c94b8cde1d760854b'
KSS_CODE = '0149c5d8d81ebb6e722bdc92d159465fe88102395c50453c1b040608ec454f5f'
KSS_SCORES = 'ace75389646cce9c00e8cc2a26aaaa6fc6bc979659b0f8f216b4497ebfa6e3d6'
LABELLED_SEAL = '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'
LABELLED_TOKENS = 'a3805faa7fc7840883aaf5bb9b212ea6686e5af1601ac0dd6909fa18ab143a57'
ORIGINAL_SEAL = '943051853f081fb51db60474d9e135832fdb342acecdedc2f2082baf57261638'
ORIGINAL_TOKENS = 'bcf4b5ed15a2764a9dac006b3229b41be85e2bbc83f059e2186a6dc5c2f78958'
REFS = '86186c04d5e3580ee53d578e4ae6f5481a9c0f292af83b6fac8ff99e4a62bc72'
NEW = ('src','vocos')


def published_scorer():
    path = lexical.check(PRIOR/'score.py', KSS_CODE)
    spec = spec_from_file_location('released_kss', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_audio(path, sha, samples):
    path = lexical.check(path, sha)
    info = sf.info(path)
    if (info.samplerate,info.channels,info.subtype,info.frames)!=(32000,1,'PCM_16',samples):
        raise ValueError(f'different signed study clock: {path}')
    return path


def delivered(manifest):
    lexical.check(HERE/'protocol.md', PROTOCOL)
    lexical.check(HERE.parent/'protocol.md', ACOUSTIC_PROTOCOL)
    record = lexical.read(manifest)
    if record['protocol_sha256']!=ACOUSTIC_PROTOCOL:
        raise ValueError('different acoustic protocol')
    files = {}
    for cohort,samples in [('kss',4838400),('nov28',9497600)]:
        inputs = record['sources'][cohort]['files']
        if set(inputs)!=set(('source',*NEW)):
            raise ValueError('incomplete three-arm delivery')
        files[cohort] = {}
        for arm,row in inputs.items():
            if row['samples']!=samples:
                raise ValueError(f'incomplete {cohort} clock')
            path = check_audio(ROOT/row['path'],row['sha256'],samples)
            files[cohort][arm] = (path,row['sha256'],samples)
    return files


def old_control():
    kss = published_scorer()
    stored = {}
    for folder,pin,tokens in [(LABELLED,LABELLED_SEAL,LABELLED_TOKENS),(RAW,ORIGINAL_SEAL,ORIGINAL_TOKENS)]:
        lexical.check(folder/'frozen.json',pin)
        manifest,files,code = kss.delivery(folder)
        frozen = lexical.read(lexical.check(folder/'asr-tokens.json',tokens))
        if any(frozen.get(k)!=v for k,v in code.items()) or set(frozen['arms'])!=set(lexical.ARMS):
            raise ValueError('different published recognition model, source or provenance')
        for arm,row in frozen['arms'].items():
            if row['wav_sha256']!=files[arm][1] or row['timed_tokens_sha256']!=lexical.hashed_json(row['tokens']):
                raise ValueError('prior KSS hypothesis or waveform differs')
        stored[folder] = (manifest,frozen['arms'])
    labelled,arms = stored[LABELLED]
    original,other = stored[RAW]
    # The second transmission replaces the numeric filename IDs with original source
    # filenames for the text mapping. Require all audio, origin and clock fields to match.
    for a,b in zip(labelled['utterances'],original['utterances'],strict=True):
        if {k:v for k,v in a.items() if k!='filename'}!={k:v for k,v in b.items() if k!='filename'}:
            raise ValueError('the two transmissions use different source audio or timing')
    if arms!=other:
        raise ValueError('the two original receptions have different full timed hypotheses')
    return labelled,arms


def recognize(manifest, output):
    files = delivered(manifest)['kss']
    _,old = old_control()
    if old['waveform']['wav_sha256']!=files['source'][1]:
        raise ValueError('source track differs from the enrolled calibrated waveform')
    lexical.model_check(lexical.MODEL)
    jobs = [(name,*files[name]) for name in NEW]
    # Workers receive one complete waveform only. The recognizer has no access
    # through its arguments to KSS word strings, names, timings or other arms.
    with ProcessPoolExecutor(max_workers=2,max_tasks_per_child=1,
                             mp_context=multiprocessing.get_context('spawn')) as pool:
        arms = dict(pool.map(lexical.listen,jobs))
    lexical.save(output,dict(protocol_sha256=PROTOCOL,delivery_sha256=lexical.digest(manifest),
                 code_sha256=lexical.digest(Path(__file__)),recognizer_sha256=lexical.RECOGNIZER,
                 model_sha256=lexical.ZIP_SHA,source_sha256=files['source'][1],prior_tokens_sha256=LABELLED_TOKENS,
                 reused_arms=list(old),arms=arms))


def roster(manifest,tokens,other):
    files = delivered(manifest)['kss']
    tokens = lexical.read(tokens)
    for entry in (tokens,lexical.read(other)):
        if entry['protocol_sha256']!=PROTOCOL or entry['delivery_sha256']!=lexical.digest(manifest):
            raise ValueError('both token sets must already be frozen on the same delivery')
    if (tokens['code_sha256']!=lexical.digest(Path(__file__)) or tokens['recognizer_sha256']!=lexical.RECOGNIZER
            or tokens['model_sha256']!=lexical.ZIP_SHA or tokens['prior_tokens_sha256']!=LABELLED_TOKENS
            or set(tokens['arms'])!=set(NEW)):
        raise ValueError('unexpected recognition provenance')
    for arm,row in tokens['arms'].items():
        if row['wav_sha256']!=files[arm][1] or row['timed_tokens_sha256']!=lexical.hashed_json(row['tokens']):
            raise ValueError('received hypothesis or PCM differs')
    enrolment,old = old_control()
    if old['waveform']['wav_sha256']!=files['source'][1] or tokens['source_sha256']!=files['source'][1]:
        raise ValueError('unprocessed control does not match the released KSS playback')
    return enrolment,dict(clean=old['clean'],stock=old['stock'],baseline=old['baseline'],source=old['waveform'],**tokens['arms'])


def analyze(manifest,token_path,other):
    enrolled,arms = roster(manifest,token_path,other)
    # First access to the Korean reference strings for the new evaluation.
    refs = lexical.read(lexical.check(LABELLED/'references.json',REFS))
    scorer = published_scorer().lexical_metric()
    prior = lexical.read(lexical.check(PRIOR/'scores.json',KSS_SCORES))
    items = enrolled['utterances']
    starts = np.array([s['start_sample'] for s in items])
    if len(items)!=32 or set(refs)!={s['filename'] for s in items}:
        raise ValueError('unexpected 32-prompt roster')
    def normalize(words):
        return [h for w in words if (h:=scorer.hangul(w))]
    texts = [normalize(refs[s['filename']].split()) for s in items]
    if any(lexical.hashed_json(r)!=p['reference_words_sha256'] for r,p in zip(texts,prior['utterances'],strict=True)):
        raise ValueError('reference strings differ from the published KSS scoring')
    result = {}
    for arm,features in arms.items():
        hyps = [normalize(r) for r in lexical.assigned(features['tokens'],starts,enrolled['samples'])]
        shifts = []
        details = []
        for n in range(32):
            rows = [lexical.compare(texts[(i+n)%32],h,scorer.distance) for i,h in enumerate(hyps)]
            totals = lexical.aggregate(rows)
            shifts.append(dict(shift=n,**totals))
            if n==0:
                details = [dict(prompt=i,start_sample=int(starts[i]),end_sample=items[i]['end_sample'],
                                hypothesis_words_sha256=lexical.hashed_json(hyps[i]),**r) for i,r in enumerate(rows)]
            if arm not in NEW and n<2:
                original_arm = 'waveform' if arm=='source' else arm
                expected = prior['aggregate'][original_arm]['rotated' if n else 'matched']
                if expected!=totals:
                    raise ValueError(f'{arm} disagrees with released KSS counts at offset {n}')
        match = shifts[0]
        wrong = shifts[1:]
        result[arm] = dict(wav_sha256=features['wav_sha256'],timed_tokens_sha256=features['timed_tokens_sha256'],
                           rotations=shifts,matched_utterances=details,
                           wrong_at_least_as_many_words=sum(s['exact_ordered_words']>=match['exact_ordered_words'] for s in wrong),
                           wrong_at_most_as_many_edits=sum(s['edits']<=match['edits'] for s in wrong))
    draws = np.random.default_rng(2026120225).integers(0,32,(10000,32))
    treatment = result['vocos']['matched_utterances']
    gains = {}
    for control in ('source','src'):
        difference = {}
        for key in ('edits','exact_ordered_words'):
            delta = np.array([a[key]-b[key] for a,b in zip(treatment,result[control]['matched_utterances'],strict=True)])
            difference[key] = dict(change=int(delta.sum()),ci_95=np.percentile(delta[draws].sum(axis=1),[2.5,97.5]).tolist())
        gains[control] = difference
    beats_controls = all(v['edits']['change']<0 and v['exact_ordered_words']['change']>0 for v in gains.values())
    out = result['vocos']
    return dict(protocol_sha256=PROTOCOL,code_sha256=lexical.digest(Path(__file__)),
                delivery_sha256=lexical.digest(manifest),kss_token_seal_sha256=lexical.digest(token_path),
                broadcast_token_seal_sha256=lexical.digest(other),prior_token_sha256=LABELLED_TOKENS,
                original_control_token_sha256=ORIGINAL_TOKENS,prior_scorer_sha256=KSS_CODE,
                prior_score_sha256=KSS_SCORES,refs_sha256=REFS,model_sha256=lexical.ZIP_SHA,
                original_input_iq_sha256=enrolled['iq_sha256'],sample_rate=32000,
                programme_samples=enrolled['samples'],source_samples=sum(s['end_sample']-s['start_sample'] for s in items),
                bootstrap_unit='32 utterances of one speaker',bootstrap_seed=2026120225,
                criterion_passed=bool(beats_controls and not (out['wrong_at_least_as_many_words'] or out['wrong_at_most_as_many_edits'])),
                vocos_minus_control=gains,arms=result)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('recognize','score'))
    p.add_argument('--delivery',type=Path,default=RECEIPT)
    p.add_argument('--tokens',type=Path,default=WORK/'kss-tokens.json')
    p.add_argument('--broadcast-tokens',type=Path,default=WORK/'broadcast-tokens.json')
    p.add_argument('--output',type=Path,default=HERE/'kss-result.json')
    a = p.parse_args()
    if a.action=='recognize':
        recognize(a.delivery,a.tokens)
    else:
        lexical.save(a.output,analyze(a.delivery,a.tokens,a.broadcast_tokens))
