"""Run registered open Korean recognition only after the independent acoustic gate is checked."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
AC=HERE.parents[1]
ROOT=AC.parents[2]
WORK=ROOT/'work/dec02-spectrum/spectrum-trajectory'
FIELD=WORK.parent
V=AC/'vocoder-spectrum'
sys.path.insert(0,str(V/'lexical'))
import readings
from readings import kss,lexical

PROTO='e9c24a540b595ea88e26e84b8af93bdb33a4b4e2c39d2ca30cd10176ec13f0c7'
ARMS=('static','candidate','shuffled')
COHORT={'kss':(32,4838400),'fleurs':(24,10022400),'seoul':(8,1920000)}
SEAL=WORK/'sealed.json'
ACOUSTIC=HERE.parent/'acoustic.json'
PREVIOUS=FIELD/'vocoder-spectrum/information'


def module(name,path):
    spec=spec_from_file_location(name,path)
    obj=module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def gate(seal, acoustic):
    lexical.check(HERE.parent/'protocol.md',PROTO)
    delivery=lexical.read(seal)
    results=lexical.read(acoustic)
    seal_sha=lexical.digest(seal)
    if (delivery['protocol_sha256']!=PROTO or results['protocol_sha256']!=PROTO or
            results['seal_sha256']!=seal_sha or results['verified_sources']!=11):
        raise ValueError('different protocol or incomplete sealed acoustic study')
    delta={}
    for name,(count,_) in COHORT.items():
        rows=results['sources'][name]
        if len(rows)!=count:
            raise ValueError('incomplete authored cohort')
        delta[name]=float(np.median([v['candidate']['estoi']-v['source']['estoi'] for v in rows.values()]))
        if abs(delta[name]-results['summary'][name]['candidate_minus']['source'])>1e-10:
            raise ValueError('acoustic median does not reproduce')
    if set(results['radio'])!={'57-76','95-114'}:
        raise ValueError('missing independent AM passage')
    radio={k:v['candidate']['fixed']-v['source']['fixed'] for k,v in results['radio'].items()}
    r=all(d>=.005 for d in radio.values())
    a=any(d>=.01 for d in delta.values()) or any(d>=.005 for d in radio.values())
    if a!=results['trigger_authored_asr'] or r!=results['trigger_broadcast_asr']:
        raise ValueError('independent controls disagree on when to recognize')
    return dict(protocol_sha256=PROTO,delivery_sha256=seal_sha,acoustic_sha256=lexical.digest(acoustic),
                authored_paired_median_gain_vs_release=delta,broadcast_gain_vs_release=radio,
                trigger_authored_asr=a,trigger_broadcast_asr=r)


def closed_wave_inputs(seal, name):
    m=lexical.read(seal)
    files=m['sources'][name]['files']
    expected=9497600 if name=='nov28' else COHORT[name][1]
    if set(files)!=set(('prior',*ARMS)) or not m['sources'][name]['source_pcm_matches']:
        raise ValueError('source PCM or prior identity did not reproduce')
    for arm,entry in files.items():
        if entry['samples']!=expected:
            raise ValueError('unexpected full-clock sample count')
        kss.check_audio(ROOT/entry['path'],entry['sha256'],expected)
    return files


def recognize_one(name,arm,wave,pin,samples):
    if name=='nov28':
        p=module('broadcast_vocos',AC/'neural-vocoder/recognition/broadcast.py')
        _,info=p.listen((arm,wave,pin))
        return info
    _,info=lexical.listen((arm,wave,pin,samples))
    return info


def collect(seal,acoustic,dest,workers):
    gates=gate(seal,acoustic)
    if not gates['trigger_authored_asr']:
        return dict(**gates,cohorts={},performed=False)
    names=['kss','fleurs']+(['nov28'] if gates['trigger_broadcast_asr'] else [])
    dest.mkdir(parents=True,exist_ok=True)
    lexical.model_check(lexical.MODEL)
    jobs=[(name,arm,row) for name in names for arm,row in closed_wave_inputs(seal,name).items() if arm in ARMS]
    def run(job):
        name,arm,r=job
        out=dest/(name+'-'+arm+'.json')
        if not out.exists():
            subprocess.run([sys.executable,'-B',str(Path(__file__)),'--seal',str(seal),'--acoustic',str(acoustic),'single',name,arm,
                           str(ROOT/r['path']),r['sha256'],str(r['samples']),str(out)],check=True)
        rec=lexical.read(out)
        if (rec['code_sha256']!=lexical.digest(Path(__file__)) or rec['model_sha256']!=lexical.ZIP_SHA
                or rec['source_sha256']!=r['sha256'] or rec['recognizer_sha256']!=lexical.RECOGNIZER):
            raise ValueError('different or stale ASR record')
        return name,arm,rec['result']
    found={n:{} for n in names}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        for n,a,result in executor.map(run,jobs): found[n][a]=result
    return dict(**gates,code_sha256=lexical.digest(Path(__file__)),cohorts=found,
                model_sha256=lexical.ZIP_SHA,recognizer_sha256=lexical.RECOGNIZER,performed=True)


def controls_and_labels(seal, name):
    # This runs only after every required prospective token stream is closed.
    files=closed_wave_inputs(seal,name)
    metric=kss.published_scorer().lexical_metric()
    if name=='kss':
        enrolled,old=readings.old_controls({'prior':(None,files['prior']['sha256'])})
        refs=lexical.read(lexical.check(kss.LABELLED/'references.json',kss.REFS))
        labels=[[w for s in refs[it['filename']].split() if (w:=metric.hangul(s))] for it in enrolled['utterances']]
    else:
        f=module('oracle_fleurs_recognition',V/'information/fleurs.py')
        enrolled,raw=f.control()
        previous=lexical.read(lexical.check(PREVIOUS/'fleurs-tokens.json','84a2196fc743a1931a40c01b322ba6d4006b61cfc5c1e74469b12316b70c2f76'))
        prior=previous['arms']['predicted']
        if (previous['protocol_sha256']!=f.PROTOCOL or previous['model_sha256']!=lexical.ZIP_SHA
                or previous['recognizer_sha256']!=lexical.RECOGNIZER
                or previous['delivery_sha256']!=lexical.digest(PREVIOUS/'sealed.json')
                or prior['wav_sha256']!=files['prior']['sha256'] or
                lexical.hashed_json(prior['tokens'])!=prior['timed_tokens_sha256']):
            raise ValueError('prior Vocos token seal differs')
        old=dict(released=raw['source'],stock=raw['stock'],clean=raw['clean'],prior=prior)
        enrolled_by_name={r['filename']:r['prompt_id'] for r in enrolled['utterances']}
        refs={}
        with lexical.check(f.FORCED/'dev.tsv',lexical.SOURCE_TSV).open(encoding='utf8') as file:
            for line in file:
                cols=line.rstrip('\r\n').split('\t')
                if len(cols)<6 or cols[1] not in enrolled_by_name: continue
                if cols[0]!=str(enrolled_by_name[cols[1]]) or cols[1] in refs: raise ValueError('duplicate FLEURS reference')
                refs[cols[1]]=[w for s in cols[3].split() if (w:=metric.hangul(s))]
        previous_scores=lexical.read(lexical.check(f.AC/'korean-readback/bandwidth-control/lexical.json',f.OLD_SCORES))
        labels=[refs[r['filename']] for r in enrolled['utterances']]
        for words,r in zip(labels,previous_scores['utterances'],strict=True):
            if lexical.hashed_json(words)!=r['reference_words_sha256']:raise ValueError('different FLEURS enrollment')
    return enrolled,old,labels,metric


def authored(seal,name,fresh):
    enrolled,old,labels,metric=controls_and_labels(seal,name)
    arms={a:readings.scores(row,enrolled['utterances'],labels,enrolled['samples'],metric) for a,row in (old|fresh).items()}
    if name=='kss':
        prev=lexical.read(lexical.check(readings.PREVIOUS/'kss-result.json',readings.PRIOR_RESULT))['arms']
        for a,b in [('released','source'),('prior','vocos'),('stock','stock'),('clean','clean')]:
            if prev[b]!=arms[a]:raise ValueError('archived KSS word/character counts differ')
    else:
        prev=lexical.read(lexical.check(V/'information/result-fleurs.json','c139517145e9657898a87d59d891bf811286c29a13d25b736519a0fc9eba32e3'))['arms']
        for a,b in [('released','source'),('prior','predicted'),('stock','stock'),('clean','clean')]:
            if (prev[b]['rotations']!=arms[a]['rotations'] or
                    prev[b]['timed_tokens_sha256']!=arms[a]['timed_tokens_sha256']):
                raise ValueError('archived FLEURS word/character counts differ')
    target=arms['candidate']
    matched=target['rotations'][0]
    def better(test):
        return matched['edits']<test['edits'] and matched['exact_ordered_words']>test['exact_ordered_words']
    gates={b:better(arms[b]['rotations'][0]) for b in ('released','static','shuffled')}
    gates['all_wrong_reference_rotations']=all(better(wrong) for wrong in target['rotations'][1:])
    return dict(arms=arms,registered_tests=gates,word_gain=all(gates.values()))


def broadcast_scores(seal,fresh):
    p=module('prior_neural_broadcast',AC/'neural-vocoder/recognition/broadcast.py')
    old=p.load_pinned(FIELD/'neural-vocoder/recognition/broadcast-tokens.json',p.ORIGINAL_DRM_SEAL)
    base=p.load_pinned(FIELD/'neural-vocoder/sealed.json','52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6')
    files=closed_wave_inputs(seal,'nov28')
    raw,prior=old['arms']['source'],old['arms']['vocos']
    if raw['wav_sha256']!=base['sources']['nov28']['files']['source']['sha256'] or prior['wav_sha256']!=files['prior']['sha256']:
        raise ValueError('wrong broadcast raw or Vocos baseline')
    reference,_,timing=p.reference_controls()
    metric=kss.published_scorer().lexical_metric()
    arms={}
    for name,record in (dict(released=raw,prior=prior)|fresh).items():
        scores={}
        for key,other in [('57','95'),('95','57')]:
            row=record['passages'][key];w=p.ordered_words(row['tokens'],metric.hangul)
            half=p.ordered_words(row['tokens'],metric.hangul,True)
            scores[key]=dict(correct=lexical.compare(reference[key],w,metric.distance),
                           swapped_am=lexical.compare(reference[other],w,metric.distance),
                           half_shifted_drm=lexical.compare(reference[key],half,metric.distance),
                           timed_tokens_sha256=row['timed_tokens_sha256'],hangul_sha256=p.text_digest(w),
                           half_shifted_hangul_sha256=p.text_digest(half),am_hangul_sha256=p.text_digest(reference[key]))
        arms[name]=dict(wav_sha256=record['wav_sha256'],passages=scores)
    hist=p.load_pinned(p.HERE/'broadcast-result.json','6297c7a00b8830ae5f40561b7e6077b73efada8dbf07dc71954a34bb4bbc2701')
    if arms['released']!=hist['arms']['source'] or arms['prior']!=hist['arms']['vocos']:
        raise ValueError('original broadcast recognitions did not reproduce')
    tests={}
    for key in ('57','95'):
        t=arms['candidate']['passages'][key]
        tests[key]={a:p.better(t['correct'],arms[a]['passages'][key]['correct']) for a in ('released','prior','static','shuffled')}
        tests[key].update({a:p.better(t['correct'],t[a]) for a in ('swapped_am','half_shifted_drm')})
    return dict(arms=arms,tests=tests,agreement=all(all(m.values()) for m in tests.values()),am_sha256=timing['am_sha256'])


def score(seal,acoustic,tokens):
    gates=gate(seal,acoustic)
    if not gates['trigger_authored_asr']: return dict(**gates,cohorts={},recognition_performed=False)
    record=lexical.read(tokens)
    if (record['code_sha256']!=lexical.digest(Path(__file__)) or record['delivery_sha256']!=gates['delivery_sha256']
            or record['acoustic_sha256']!=gates['acoustic_sha256'] or record['model_sha256']!=lexical.ZIP_SHA
            or set(record['cohorts'])!=({'kss','fleurs','nov28'} if gates['trigger_broadcast_asr'] else {'kss','fleurs'})):
        raise ValueError('incomplete prospective ASR set')
    for n,rows in record['cohorts'].items():
        files=closed_wave_inputs(seal,n)
        if set(rows)!=set(ARMS):raise ValueError('missing new treatment stream')
        for arm,row in rows.items():
            if row['wav_sha256']!=files[arm]['sha256']:raise ValueError('wrong treatment playback')
            items=row['passages'].values() if n=='nov28' else (row,)
            if any(lexical.hashed_json(v['tokens'])!=v['timed_tokens_sha256'] for v in items):
                raise ValueError('altered timed tokens')
    cohorts={name:authored(seal,name,record['cohorts'][name]) for name in ('kss','fleurs')}
    if gates['trigger_broadcast_asr']:cohorts['nov28']=broadcast_scores(seal,record['cohorts']['nov28'])
    return dict(**gates,token_sha256=lexical.digest(tokens),cohorts=cohorts,recognition_performed=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seal',type=Path,default=SEAL)
    p.add_argument('--acoustic',type=Path,default=ACOUSTIC)
    sub=p.add_subparsers(dest='action',required=True)
    s=sub.add_parser('single')
    for a in ('name','arm','wave','sha','samples','output'):s.add_argument(a)
    r=sub.add_parser('recognize');r.add_argument('output',type=Path);r.add_argument('--workers',type=int,default=3)
    s=sub.add_parser('score');s.add_argument('tokens',type=Path);s.add_argument('output',type=Path)
    g=sub.add_parser('gate');g.add_argument('output',type=Path)
    a=p.parse_args()
    if a.action=='single':
        decision=gate(a.seal,a.acoustic)
        allowed={'kss','fleurs'} if decision['trigger_authored_asr'] else set()
        if decision['trigger_broadcast_asr']:allowed.add('nov28')
        if a.name not in allowed or a.arm not in ARMS:
            raise ValueError('acoustic results do not warrant this recognition')
        expected=closed_wave_inputs(a.seal,a.name)[a.arm]
        if (Path(a.wave).resolve(),a.sha,int(a.samples)) != ((ROOT/expected['path']).resolve(),expected['sha256'],expected['samples']):
            raise ValueError('unregistered recognition input')
        result=recognize_one(a.name,a.arm,Path(a.wave),a.sha,int(a.samples))
        lexical.save(Path(a.output),dict(code_sha256=lexical.digest(Path(__file__)),model_sha256=lexical.ZIP_SHA,
                  recognizer_sha256=lexical.RECOGNIZER,source_sha256=a.sha,result=result))
    elif a.action=='gate':
        lexical.save(a.output,gate(a.seal,a.acoustic))
    elif a.action=='recognize':
        lexical.save(a.output,collect(a.seal,a.acoustic,a.output.parent/'arms',a.workers))
    else:
        lexical.save(a.output,score(a.seal,a.acoustic,a.tokens))
