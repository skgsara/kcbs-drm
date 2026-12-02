"""Recognize 21 complete forced-FLEURS tracks and score only after both cohort token seals."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
AC=HERE.parents[1]
ROOT=AC.parents[2]
FIELD=ROOT/'work/dec02-spectrum'
WORK=FIELD/'vocoder-spectrum/information'
FORCED=FIELD/'korean-readback/bandwidth-control'
sys.path.insert(0,str(AC/'korean-readback'))
import lexical

PROTOCOL='59d263c92cbe1f6b8d97c38cb67ebcf582357bda4aebb93263639bfb03357665'
OLD_STREAMS='1307c2054ebe81b4fb5be45342708ee8f2f31db83dcd6390a8d2b46946de9193'
OLD_SEAL='4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
OLD_SCORES='9f539d43bb7247c1a662ea41633f51d1fe87159b3ed6c80ff534480ff69fab45'
ARMS=('predicted','full','full_shuffle','phase_only','stock_vocos','coarse12','coarse12_shuffle','fine12','fine12_shuffle',
      'coarse24','coarse24_shuffle','fine24','fine24_shuffle','low','low_shuffle','mid','mid_shuffle','high','high_shuffle',
      'coarse24_stockphase','fine24_stockphase')


def check_algorithms():
    lexical.check(HERE/'protocol.md',PROTOCOL)
    lexical.check(Path(lexical.__file__),'d8e723b790d28398f3dc04a0cb5db782a8d38099650323f553b343b7c97a5eaf')
    lexical.check(lexical.OLD/'recognize.py',lexical.RECOGNIZER)


def delivery(path):
    check_algorithms(); sealed=lexical.read(path)
    if sealed['protocol_sha256']!=PROTOCOL or set(sealed['sources'])!={'fleurs','kss'}:
        raise ValueError('Wrong oracle registration or cohorts')
    for n, expected in [('fleurs',10022400),('kss',4838400)]:
        group=sealed['sources'][n]['files']
        if set(group)!=set(ARMS):raise ValueError('Missing or extra conditions')
        for k,v in group.items():
            info=sf.info(lexical.check(ROOT/v['path'],v['sha256']))
            if (v['samples']!=expected or (info.frames,info.samplerate,info.channels,info.subtype)!=(expected,32000,1,'PCM_16')):
                raise ValueError(f'Wrong signed clock: {n}/{k}')
    return sealed['sources']['fleurs']['files']


def control():
    old=lexical.read(lexical.check(FORCED/'frozen.json',OLD_SEAL))
    prior=lexical.read(lexical.check(FORCED/'lexical-tokens.json',OLD_STREAMS))
    if (prior['recognizer_sha256']!=lexical.RECOGNIZER or prior['model_sha256']!=lexical.ZIP_SHA
            or prior['waveform_seal_sha256']!=OLD_SEAL):raise ValueError('Unmatched prior recognizer')
    controls={}
    for new,arm in [('clean','clean'),('stock','stock'),('source','waveform')]:
        rec=prior['arms'][arm];pin=old['files'][arm]
        lexical.check(FORCED/pin['path'],rec['wav_sha256'])
        if rec['wav_sha256']!=pin['sha256'] or lexical.hashed_json(rec['tokens'])!=rec['timed_tokens_sha256']:
            raise ValueError('Inconsistent reference control token seal')
        controls[new]=rec
    return old,controls


def job(args):
    name,record,cache=args
    output=cache/(name+'.json')
    if not output.exists():
        subprocess.run([sys.executable,'-B',str(Path(__file__)),'single','--arm',name,'--wav',str(ROOT/record['path']),
                       '--wav-sha',record['sha256'],'--samples',str(record['samples']),'--output',str(output)],check=True)
    entry=lexical.read(output)
    if (entry['wav_sha256']!=record['sha256'] or lexical.hashed_json(entry['tokens'])!=entry['timed_tokens_sha256']
            or entry['model_sha256']!=lexical.ZIP_SHA or entry['recognizer_sha256']!=lexical.RECOGNIZER or entry['code_sha256']!=lexical.digest(Path(__file__))):
        raise ValueError('Invalid frozen timed hypothesis')
    return name,{k:entry[k] for k in ('wav_sha256','timed_tokens_sha256','tokens')}


def recognize(path,out):
    jobs=delivery(path); lexical.model_check(lexical.MODEL); control()
    cache=out.parent/'fleurs-arm-tokens';cache.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        arms={}
        for name,tokens in pool.map(job,[(n,jobs[n],cache) for n in ARMS]):
            arms[name]=tokens; print('Sealed timed tokens',name,flush=True)
    lexical.save(out,dict(protocol_sha256=PROTOCOL,delivery_sha256=lexical.digest(path),code_sha256=lexical.digest(Path(__file__)),
                  recognizer_sha256=lexical.RECOGNIZER,model_sha256=lexical.ZIP_SHA,prior_control_tokens_sha256=OLD_STREAMS,arms=arms))


def analyze(delivered,tokens,other):
    files=delivery(delivered)
    found,opposite=lexical.read(tokens),lexical.read(other)
    for receipt in (found,opposite):
        if (receipt.get('protocol_sha256')!=PROTOCOL or receipt.get('delivery_sha256')!=lexical.digest(delivered)
                or not set(ARMS)<=set(receipt['arms'])):raise ValueError('Both complete token sets must be sealed first')
    if found['code_sha256']!=lexical.digest(Path(__file__)):raise ValueError('Compiled recognition differs')
    for k,v in found['arms'].items():
        if v['wav_sha256']!=files[k]['sha256'] or v['timed_tokens_sha256']!=lexical.hashed_json(v['tokens']):
            raise ValueError('Changed recognition')
    old,controls=control(); enrollment=old['utterances']; starts=np.array([p['start_sample'] for p in enrollment]); n=len(starts)
    if n!=24:raise ValueError('Wrong enrolled prompts')
    spec=spec_from_file_location('independent_fleurs_word_distance',lexical.check(lexical.OLD/'score.py',lexical.SCORER))
    metric=module_from_spec(spec);spec.loader.exec_module(metric)
    def normalize(texts):return [word for x in texts if (word:=metric.hangul(x))]
    refs={}; lookup={r['filename']:i for i,r in enumerate(enrollment)}
    with lexical.check(FORCED/'dev.tsv',lexical.SOURCE_TSV).open(encoding='utf8') as handle:
        for line in handle:
            columns=line.rstrip('\n\r').split('\t')
            if len(columns)<6 or columns[1] not in lookup:continue
            ix=lookup[columns[1]]
            if ix in refs or columns[0]!=str(enrollment[ix]['prompt_id']):raise ValueError('Ambiguous reference')
            refs[ix]=normalize(columns[3].split())
    previous=lexical.read(lexical.check(AC/'korean-readback/bandwidth-control/lexical.json',OLD_SCORES))
    if len(refs)!=n or any(lexical.hashed_json(refs[i])!=previous['utterances'][i]['reference_words_sha256'] for i in range(n)):
        raise ValueError('Original normalized reference roster differs')
    result={}
    for name,entry in {**controls,**found['arms']}.items():
        bins=[normalize(row) for row in lexical.assigned(entry['tokens'],starts,old['samples'])]
        shifts=[]; matched=None
        for shift in range(n):
            details=[lexical.compare(refs[(i+shift)%n],row,metric.distance) for i,row in enumerate(bins)]
            shifts.append(dict(shift=shift,**lexical.aggregate(details)))
            if not shift:matched=details
        if name in controls:
            prior_name='waveform' if name=='source' else name
            for i,label in ((0,'matched'),(1,'rotated')):
                if {k:v for k,v in shifts[i].items() if k!='shift'}!=previous['aggregate'][prior_name][label]:
                    raise ValueError('Published control does not reproduce')
        first=shifts[0]
        result[name]=dict(wav_sha256=entry['wav_sha256'],timed_tokens_sha256=entry['timed_tokens_sha256'],
             matched_utterances=matched,rotations=shifts,
             wrong_at_least_as_many_words=sum(r['exact_ordered_words']>=first['exact_ordered_words'] for r in shifts[1:]),
             wrong_at_most_as_many_edits=sum(r['edits']<=first['edits'] for r in shifts[1:]))
    draws=np.random.default_rng(2026120228).integers(0,n,(10000,n)); changes={}
    for name in ARMS:
        controls_for=['predicted'] if name!='predicted' else []
        if name+'_shuffle' in result:controls_for.append(name+'_shuffle')
        changes[name]={}
        for base in controls_for:
            row={}
            for k in ('exact_ordered_words','edits'):
                d=np.array([x[k]-y[k] for x,y in zip(result[name]['matched_utterances'],result[base]['matched_utterances'],strict=True)])
                row[k]=dict(change=int(d.sum()),ci_95=np.percentile(d[draws].sum(axis=1),[2.5,97.5]).tolist())
            changes[name][base]=row
    return dict(protocol_sha256=PROTOCOL,code_sha256=lexical.digest(Path(__file__)),delivery_sha256=lexical.digest(delivered),
           fleurs_tokens_sha256=lexical.digest(tokens),kss_tokens_sha256=lexical.digest(other),prior_control_tokens_sha256=OLD_STREAMS,
           previous_lexical_sha256=OLD_SCORES,reference_sha256=lexical.SOURCE_TSV,cohort='fleurs',utterances=24,
           candidates=21,rotation_count=24,bootstrap_seed=2026120228,bootstrap_draws=10000,paired=changes,arms=result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('recognize','score','single'))
    p.add_argument('--delivery',type=Path,default=WORK/'sealed.json');p.add_argument('--tokens',type=Path,default=WORK/'fleurs-tokens.json')
    p.add_argument('--kss-tokens',type=Path,default=WORK/'kss-tokens.json');p.add_argument('--output',type=Path)
    p.add_argument('--arm');p.add_argument('--wav',type=Path);p.add_argument('--wav-sha');p.add_argument('--samples',type=int);a=p.parse_args()
    if a.action=='single':
        _,record=lexical.listen((a.arm,a.wav,a.wav_sha,a.samples));lexical.save(a.output,dict(**record,model_sha256=lexical.ZIP_SHA,
                 recognizer_sha256=lexical.RECOGNIZER,code_sha256=lexical.digest(Path(__file__))))
    elif a.action=='recognize':recognize(a.delivery,a.output or a.tokens)
    else:lexical.save(a.output or HERE/'result-fleurs.json',analyze(a.delivery,a.tokens,a.kss_tokens))
