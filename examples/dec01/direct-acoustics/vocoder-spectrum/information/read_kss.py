"""Recognize sealed fixed-phase KSS oracle controls and compare every reference rotation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'lexical'))
import readings
from readings import kss,lexical

WORK = kss.STUDY/'vocoder-spectrum/information'
PROTOCOL = '59d263c92cbe1f6b8d97c38cb67ebcf582357bda4aebb93263639bfb03357665'
PRIOR_CODE = '3a18d81d2bcc0efdf922c26c5de03faa4ab631c83b7039b272376b05bac8abf3'
POSITIVE_TOKENS = 'dd6c9fb58dcbeb7f406ad10673d03f487d56507cc75772f18dc662e5e50c0258'
POSITIVE_SCORES = 'e8e90407e0cc40404f56889d77952bd7b2ca3e3428d4c54c6516cb1cfbb0e5d8'
PARTS = ('coarse12','fine12','coarse24','fine24','low','mid','high')
ARMS = ('predicted','full','full_shuffle','phase_only','stock_vocos',
        *(v for p in PARTS for v in (p,p+'_shuffle')),'coarse24_stockphase','fine24_stockphase')


def delivery(seal):
    lexical.check(HERE/'protocol.md',PROTOCOL)
    lexical.check(Path(readings.__file__),PRIOR_CODE)
    receipt = lexical.read(seal)
    if receipt['protocol_sha256']!=PROTOCOL or set(receipt['sources'])!={'kss','fleurs'}:
        raise ValueError('wrong oracle protocol or source cohort')
    items = {}
    for key,n in [('kss',4838400),('fleurs',10022400)]:
        row = receipt['sources'][key]
        if set(row['files'])!=set(ARMS) or row['samples']!=n:
            raise ValueError('partial arm roster or source clock')
        for arm,r in row['files'].items():
            if r['samples']!=n:
                raise ValueError('truncated complete oracle')
            path = kss.check_audio(kss.ROOT/r['path'],r['sha256'],n)
            if key=='kss':
                items[arm] = (path,r['sha256'],n)
    return items


def reused(items):
    manifest,original = kss.old_control()
    treatment = lexical.read(lexical.check(kss.WORK/'kss-tokens.json',readings.PRIOR_TOKENS))
    positive = lexical.read(lexical.check(kss.WORK/'positive-tokens.json',POSITIVE_TOKENS))
    if treatment['model_sha256']!=lexical.ZIP_SHA or positive['model_sha256']!=lexical.ZIP_SHA:
        raise ValueError('KSS endpoint recognizer differs')
    endpoint = dict(predicted=treatment['arms']['vocos'],stock_vocos=positive['arms']['vocos'])
    for arm,row in endpoint.items():
        if row['wav_sha256']!=items[arm][1] or row['timed_tokens_sha256']!=lexical.hashed_json(row['tokens']):
            raise ValueError('KSS oracle endpoint does not reproduce earlier signed audio')
    return manifest,dict(**endpoint,raw=original['waveform'],clean=original['clean'],stock=original['stock'])


def recognize(seal,output,workers):
    files = delivery(seal)
    _,old = reused(files)
    lexical.model_check(lexical.MODEL)
    fresh = [arm for arm in ARMS if arm not in old]
    cache = output.parent/(output.stem+'-arms')
    cache.mkdir(exist_ok=True)
    def run(arm):
        path,sha,n = files[arm]
        report = cache/(arm+'.json')
        if not report.exists():
            completed = subprocess.run([sys.executable,'-B',str(Path(__file__)),'single','--arm',arm,
                              '--wav',str(path),'--wav-sha256',sha,'--samples',str(n)],
                              capture_output=True,text=True)
            if completed.returncode:
                raise RuntimeError(completed.stderr)
            item = json.loads(completed.stdout)
            temp = report.with_suffix('.partial')
            with temp.open('w') as f:
                json.dump(item,f,ensure_ascii=False,allow_nan=False)
            temp.replace(report)
        item = lexical.read(report)
        row = item['timed']
        if (item['code_sha256']!=lexical.digest(Path(__file__)) or item['arm']!=arm or
                row['wav_sha256']!=sha or row['timed_tokens_sha256']!=lexical.hashed_json(row['tokens'])):
            raise ValueError('partial or substituted per-arm recognition')
        print('KSS recognition closed',arm,flush=True)
        return arm,row
    with ThreadPoolExecutor(max_workers=workers) as pool:
        arms = dict(pool.map(run,fresh))
    lexical.save(output,dict(protocol_sha256=PROTOCOL,delivery_sha256=lexical.digest(seal),
                code_sha256=lexical.digest(Path(__file__)),model_sha256=lexical.ZIP_SHA,
                earlier_model_code_sha256=lexical.RECOGNIZER,prior_kss_token_sha256=readings.PRIOR_TOKENS,
                prior_positive_token_sha256=POSITIVE_TOKENS,arms=old|arms))


def effects(records,seed):
    n = len(records['predicted']['matched_utterances'])
    draws = np.random.default_rng(seed).integers(0,n,(10000,n))
    result = {}
    for arm in (*PARTS,'full'):
        armrows = records[arm]['matched_utterances']
        effect = {}
        for ctrl in ('predicted',arm+'_shuffle'):
            changes = {}
            for key in ('edits','exact_ordered_words'):
                delta = np.array([a[key]-b[key] for a,b in zip(armrows,records[ctrl]['matched_utterances'],strict=True)])
                changes[key] = dict(change=int(delta.sum()),paired_95=np.percentile(delta[draws].sum(axis=1),[2.5,97.5]).tolist())
            effect[ctrl] = changes
        result[arm] = effect
    return result


def score(seal,tokens,peer):
    files = delivery(seal)
    manifest,old = reused(files)
    fixture = lexical.read(tokens)
    for record in (fixture,lexical.read(peer)):
        if record['protocol_sha256']!=PROTOCOL or record['delivery_sha256']!=lexical.digest(seal):
            raise ValueError('both token rosters must close against the same signed outputs')
    if (fixture['code_sha256']!=lexical.digest(Path(__file__)) or fixture['model_sha256']!=lexical.ZIP_SHA or
        set(fixture['arms'])!=set(ARMS)|set(old)):
        raise ValueError('incomplete KSS recognition')
    for arm,row in fixture['arms'].items():
        if arm in old and row!=old[arm]:
            raise ValueError('published positive or raw control token changed')
        if arm in files and row['wav_sha256']!=files[arm][1]:
            raise ValueError('KSS waveform substituted')
        if row['timed_tokens_sha256']!=lexical.hashed_json(row['tokens']):
            raise ValueError('altered recognizer times or hypotheses')
    prompts = lexical.read(lexical.check(kss.LABELLED/'references.json',kss.REFS))
    metric = kss.published_scorer().lexical_metric()
    items = manifest['utterances']
    texts = [[word for w in prompts[it['filename']].split() if (word:=metric.hangul(w))] for it in items]
    records = {a:readings.scores(row,items,texts,manifest['samples'],metric) for a,row in fixture['arms'].items()}
    earlier = lexical.read(lexical.check(kss.HERE/'kss-result.json',readings.PRIOR_RESULT))['arms']
    upper = lexical.read(lexical.check(kss.HERE/'positive-result.json',POSITIVE_SCORES))['arms']
    for arm,control in [('predicted',earlier['vocos']),('stock_vocos',upper['vocos']),
                         ('raw',earlier['source']),('stock',earlier['stock']),('clean',earlier['clean'])]:
        if records[arm]['rotations']!=control['rotations']:
            raise ValueError('published positive/baseline 32-shift scores do not reproduce')
    return dict(protocol_sha256=PROTOCOL,score_code_sha256=lexical.digest(Path(__file__)),delivery_sha256=lexical.digest(seal),
                kss_token_seal_sha256=lexical.digest(tokens),fleurs_token_seal_sha256=lexical.digest(peer),
                references_sha256=kss.REFS,recognizer_sha256=lexical.RECOGNIZER,model_sha256=lexical.ZIP_SHA,
                bootstrap_seed=2026120227,bootstrap_draws=10000,paired_changes=effects(records,2026120227),arms=records)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('recognize','score','single'))
    p.add_argument('--seal',type=Path,default=WORK/'sealed.json')
    p.add_argument('--tokens',type=Path,default=WORK/'kss-tokens.json')
    p.add_argument('--fleurs-tokens',type=Path,default=WORK/'fleurs-tokens.json')
    p.add_argument('--output',type=Path,default=HERE/'result-kss.json')
    p.add_argument('--workers',type=int,choices=range(1,5),default=2)
    p.add_argument('--arm',choices=ARMS)
    p.add_argument('--wav',type=Path)
    p.add_argument('--wav-sha256')
    p.add_argument('--samples',type=int)
    a = p.parse_args()
    if a.action=='single':
        arm,timed = lexical.listen((a.arm,a.wav,a.wav_sha256,a.samples))
        print(json.dumps(dict(arm=arm,timed=timed,code_sha256=lexical.digest(Path(__file__))),ensure_ascii=False))
    elif a.action=='recognize':
        recognize(a.seal,a.tokens,a.workers)
    else:
        lexical.save(a.output,score(a.seal,a.tokens,a.fleurs_tokens))
