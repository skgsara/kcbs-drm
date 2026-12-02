"""Recognize and compare three fixed spectral corrections to a prior frozen Vocos copy."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[1]/'neural-vocoder/recognition'
sys.path.insert(0,str(PREVIOUS))
import kss
from kss import lexical

ROOT = kss.ROOT
WORK = kss.STUDY/'vocoder-spectrum/lexical'
DELIVERY = WORK.parent/'sealed.json'
PROTOCOL = '0f9fcef2fb2f1914d66414a8829841b237c40dbd3b7fc5fec70149f4680f8bba'
ACOUSTIC = 'd7bb7bcb031c05679d7f5269a6c912eacbff55c4ef70eeacd01b2efbda6f03ff'
PRIOR_SEAL = '52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6'
PRIOR_TOKENS = '560e8e90a664c9e8eccaac314311ae076d480b6aafddcde6bc4cc104f6525e52'
PRIOR_RESULT = '6b076e34e9eec6bcf9f2c29dd4ccf99bfded6b2377c2da86b4d46abeff6e9230'
PRIOR_CODE = '030ff338150fbe1033e4753434dec5ad704eb5d9ad1be62f0a8526b21e0a975e'
NEW = ('static','candidate','shuffled')


def delivery(manifest):
    lexical.check(HERE/'protocol.md',PROTOCOL)
    lexical.check(HERE.parent/'protocol.md',ACOUSTIC)
    lexical.check(Path(kss.__file__),PRIOR_CODE)
    old = lexical.read(lexical.check(kss.RECEIPT,PRIOR_SEAL))
    new = lexical.read(manifest)
    if new['protocol_sha256']!=ACOUSTIC or set(new['sources'])!=set(old['sources']) or len(old['sources'])!=10:
        raise ValueError('the complete two-test plus eight-speaker forecast must be sealed')
    receipt = None
    for name,item in new['sources'].items():
        oldfiles = old['sources'][name]['files']
        n = oldfiles['source']['samples']
        inputs = item['files']
        if set(inputs)!=set(('prior',*NEW)) or inputs['prior']['sha256']!=oldfiles['vocos']['sha256']:
            raise ValueError('uncorrected Vocos delivery has changed')
        job = {}
        for arm,record in inputs.items():
            if record['samples']!=n:
                raise ValueError('incomplete treatment wave')
            path = kss.check_audio(ROOT/record['path'],record['sha256'],n)
            job[arm] = (path,record['sha256'],n)
        if name=='kss':
            receipt = job
    return receipt


def old_controls(files):
    enrolled,old = kss.old_control()
    prior = lexical.read(lexical.check(kss.WORK/'kss-tokens.json',PRIOR_TOKENS))
    core = old['waveform']
    v = prior['arms']['vocos']
    if (prior['code_sha256']!=PRIOR_CODE or prior['delivery_sha256']!=PRIOR_SEAL
            or prior['model_sha256']!=lexical.ZIP_SHA or prior['source_sha256']!=core['wav_sha256']
            or v['wav_sha256']!=files['prior'][1] or lexical.hashed_json(v['tokens'])!=v['timed_tokens_sha256']):
        raise ValueError('cannot reuse prior case hypotheses')
    return enrolled,dict(released=core,prior=v,clean=old['clean'],stock=old['stock'])


def recognize(manifest,output):
    files = delivery(manifest)
    old_controls(files)
    lexical.model_check(lexical.MODEL)
    jobs = [(arm,*files[arm]) for arm in NEW]
    with ProcessPoolExecutor(max_workers=3,max_tasks_per_child=1,mp_context=multiprocessing.get_context('spawn')) as pool:
        arms = dict(pool.map(lexical.listen,jobs))
    lexical.save(output,dict(protocol_sha256=PROTOCOL,delivery_sha256=lexical.digest(manifest),
        code_sha256=lexical.digest(Path(__file__)),recognizer_sha256=lexical.RECOGNIZER,
        model_sha256=lexical.ZIP_SHA,reused_prior_token_sha256=PRIOR_TOKENS,arms=arms))


def scores(features,items,texts,nsamples,metric):
    starts = np.array([w['start_sample'] for w in items])
    bins = lexical.assigned(features['tokens'],starts,nsamples)
    hyps = [[word for w in row if (word:=metric.hangul(w))] for row in bins]
    rotations = []
    matched = []
    for shift in range(len(items)):
        rows = [lexical.compare(texts[(i+shift)%len(items)],h,metric.distance) for i,h in enumerate(hyps)]
        totals = lexical.aggregate(rows)
        rotations.append(dict(shift=shift,**totals))
        if shift==0:
            matched = [dict(prompt=i,start_sample=it['start_sample'],end_sample=it['end_sample'],
                            hypothesis_words_sha256=lexical.hashed_json(h),**r)
                       for i,(it,h,r) in enumerate(zip(items,hyps,rows,strict=True))]
    truth = rotations[0]
    wrong = rotations[1:]
    return dict(wav_sha256=features['wav_sha256'],timed_tokens_sha256=features['timed_tokens_sha256'],
           rotations=rotations,matched_utterances=matched,
           wrong_at_least_as_many_words=sum(r['exact_ordered_words']>=truth['exact_ordered_words'] for r in wrong),
           wrong_at_most_as_many_edits=sum(r['edits']<=truth['edits'] for r in wrong))


def score(manifest,tokens,peer):
    files = delivery(manifest)
    enrolled,old = old_controls(files)
    closed = lexical.read(tokens)
    for obj in (closed,lexical.read(peer)):
        if obj['protocol_sha256']!=PROTOCOL or obj['delivery_sha256']!=lexical.digest(manifest):
            raise ValueError('both token sets must first close on the same complete playback')
    if (closed['code_sha256']!=lexical.digest(Path(__file__)) or closed['model_sha256']!=lexical.ZIP_SHA
            or closed['recognizer_sha256']!=lexical.RECOGNIZER or set(closed['arms'])!=set(NEW)):
        raise ValueError('different recognition implementation')
    for a,row in closed['arms'].items():
        if row['wav_sha256']!=files[a][1] or lexical.hashed_json(row['tokens'])!=row['timed_tokens_sha256']:
            raise ValueError('different playback or hypothesis')
    # The 32 expanded Korean strings enter the experiment here, after freezing.
    refs = lexical.read(lexical.check(kss.LABELLED/'references.json',kss.REFS))
    metric = kss.published_scorer().lexical_metric()
    items = enrolled['utterances']
    if len(items)!=32 or set(refs)!={it['filename'] for it in items}:
        raise ValueError('different 32 KSS evaluation identities')
    texts = [[word for w in refs[it['filename']].split() if (word:=metric.hangul(w))] for it in items]
    arms = {a:scores(row,items,texts,enrolled['samples'],metric) for a,row in (old|closed['arms']).items()}
    previous = lexical.read(lexical.check(PREVIOUS/'kss-result.json',PRIOR_RESULT))['arms']
    for a,b in [('released','source'),('prior','vocos'),('clean','clean'),('stock','stock')]:
        if arms[a]!=previous[b]:
            raise ValueError(f'{a} failed exact reproduction of prior 32 ordered assignments')
    draws = np.random.default_rng(2026120226).integers(0,32,(10000,32))
    changes = {}
    treatment = arms['candidate']
    for name in ('released','prior','static','shuffled'):
        results = {}
        for metric_name in ('edits','exact_ordered_words'):
            delta = np.array([a[metric_name]-b[metric_name] for a,b in
                              zip(treatment['matched_utterances'],arms[name]['matched_utterances'],strict=True)])
            results[metric_name] = dict(change=int(delta.sum()),percentile_ci_95=np.percentile(delta[draws].sum(axis=1),[2.5,97.5]).tolist())
        changes[name] = results
    controls = all(x['edits']['change']<0 and x['exact_ordered_words']['change']>0 for x in changes.values())
    return dict(protocol_sha256=PROTOCOL,acoustic_protocol_sha256=ACOUSTIC,code_sha256=lexical.digest(Path(__file__)),
                delivery_sha256=lexical.digest(manifest),kss_token_sha256=lexical.digest(tokens),broadcast_token_sha256=lexical.digest(peer),
                prior_result_sha256=PRIOR_RESULT,prior_input_wav_seal_sha256=PRIOR_SEAL,
                kss_score_sha256=kss.KSS_SCORES,model_sha256=lexical.ZIP_SHA,reference_sha256=kss.REFS,
                test_iq_sha256=enrolled['iq_sha256'],source_seconds=sum(it['end_sample']-it['start_sample'] for it in items)/32000,
                test_relation='32 disjoint readings from the same narrator as the 128 KSS training readings',
                criterion_passed=bool(controls and treatment['wrong_at_least_as_many_words']==0 and treatment['wrong_at_most_as_many_edits']==0),
                bootstrap=dict(seed=2026120226,draws=10000,unit='utterance of a single narrator'),
                candidate_minus_control=changes,arms=arms)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('recognize','score'))
    p.add_argument('--seal',type=Path,default=DELIVERY)
    p.add_argument('--tokens',type=Path,default=WORK/'kss-tokens.json')
    p.add_argument('--broadcast-tokens',type=Path,default=WORK/'broadcast-tokens.json')
    p.add_argument('--output',type=Path,default=HERE/'kss-result.json')
    a = p.parse_args()
    if a.action=='recognize':
        recognize(a.seal,a.tokens)
    else:
        lexical.save(a.output,score(a.seal,a.tokens,a.broadcast_tokens))
