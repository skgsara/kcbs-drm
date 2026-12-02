"""Gate Korean recognition, seal all unprompted hypotheses, then permit offline comparison."""
import argparse
from hashlib import file_digest
from importlib import import_module
import json
from pathlib import Path
import os
from statistics import median
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[6]
PARENT=HERE.parent
WORK=ROOT/'work/dec02-spectrum/contextual-speech/waveform-objective/headroom'
PROTOCOL='2f3114ab22390b78bc1a2d0463aeee3d652244d932972a921f9d9235213bc0c9'
ACOUSTIC='5e704ad8930a060ba48ba7cd45bc01c1d3f4d0a1417e38f1b1c65b45e5338f67'
ARMS=('source','prior','candidate')
ALL={'source','prior','candidate','prior_limited','level','shifted'}


def digest(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def save(p,obj):
    with p.open('x') as f:
        json.dump(obj,f,indent=2,allow_nan=False)
        f.write('\n')


def read(p):return json.loads(p.read_bytes())


def inventory(forecast,score):
    if digest(HERE/'protocol.md')!=PROTOCOL or digest(PARENT/'protocol.md')!=ACOUSTIC:
        raise ValueError('registration differs')
    src=read(forecast); measured=read(score)
    if (src['protocol_sha256']!=ACOUSTIC or measured['protocol_sha256']!=ACOUSTIC
            or measured['forecasts_sha256']!=digest(forecast)
            or measured['scorer_sha256']!=digest(PARENT/'score.py')):
        raise ValueError('wrong acoustic result or predictions')
    levels=measured['levels']
    if len(src['sources'])!=19 or set(levels)!=set(src['sources']):
        raise ValueError('incomplete 19-programme seal')
    jobs={}
    for name,items in src['sources'].items():
        if set(items)!=ALL:raise ValueError('incomplete six-arm seal')
        if name in ('kss','fleurs','nov28'):
            jobs[name]={}
            for arm in ARMS:
                r=items[arm];wav=ROOT/r['path']
                if digest(wav)!=r['sha256']:raise ValueError('wrong waveform for ASR')
                jobs[name][arm]=dict(path=wav,sha256=r['sha256'])
    groups=measured['groups']
    if {k:len(r) for k,r in groups.items()}!={'kss':32,'fleurs':24,'seoul':8,'common_voice':8}:
        raise ValueError('different acoustic population')
    def diffs(name,arm):
        return [v['candidate']['estoi']-v[arm]['estoi'] for v in groups[name].values()]
    cv=diffs('common_voice','source')
    independent=dict(
        new_voices_gain_median=median(cv)>=.005,
        new_voices_gain_count=sum(v>0 for v in cv)>=6,
        level_and_shift_controls=all(median(diffs('common_voice',arm))>0 for arm in ('level','shifted')),
        inherited_authored=all(median(diffs(k,'source'))>0 for k in ('kss','fleurs','seoul')),
        both_radio=all(v['candidate']['fixed']>max(v['candidate']['shifted'],v['source']['fixed'])
                       for v in measured['radio'].values()),
        zero_clip=all(r['candidate']['clipped']==0 for r in src['sources'].values()),
        verified_all_forecast_lengths_and_silence=all(len({r[a]['samples'] for a in ALL})==1 and
            r['candidate']['preserved_zero_words']==r['prior_limited']['preserved_zero_words']
            for r in src['sources'].values()))
    passed=all(independent.values())
    if passed!=measured['trigger_research_replay_and_recognition'] or passed!=all(measured['gates'].values()):
        raise ValueError('independent trigger differs from acoustic gate')
    return jobs,dict(protocol_sha256=PROTOCOL,acoustic_protocol_sha256=ACOUSTIC,
                     scores_sha256=digest(score),forecasts_sha256=digest(forecast),
                     criteria=independent,trigger=passed,new_cv_median=median(cv),
                     new_cv_improved=sum(v>0 for v in cv))


def main(args):
    out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    jobs,gate=inventory(args.forecasts,args.scores)
    gatepath=out/'gate.json'
    if gatepath.exists():
        if read(gatepath)!=gate:raise ValueError('existing gate differs')
    else:save(gatepath,gate)
    if not gate['trigger'] or args.action=='gate':
        print('Acoustic trigger:',gate['trigger'],flush=True)
        return
    seal=out/'combined-seal.json'
    if args.action=='run':
        for group in ('authored','broadcast'):
            invoke(args,group+'-listen')
        save(seal,dict(protocol_sha256=PROTOCOL,gate_sha256=digest(gatepath),
                       forecasts_sha256=gate['forecasts_sha256'],
                       authored_token_sha256=digest(out/'authored-tokens.json'),
                       broadcast_token_sha256=digest(out/'broadcast-tokens.json'),
                       authored_code_sha256=digest(HERE/'readings.py'),broadcast_code_sha256=digest(HERE/'broadcast.py')))
        for group in ('authored','broadcast'):
            invoke(args,group+'-score')
        return
    group,action=args.action.split('-')
    module=import_module('readings' if group=='authored' else 'broadcast')
    token=out/(group+'-tokens.json')
    if action=='listen':
        source={k:jobs[k] for k in ('kss','fleurs')} if group=='authored' else jobs['nov28']
        module.freeze(source,token)
    else:
        registered=read(seal)
        if (registered['protocol_sha256']!=PROTOCOL or registered['gate_sha256']!=digest(gatepath) or
                any(registered[k+'_token_sha256']!=digest(out/(k+'-tokens.json')) for k in ('authored','broadcast'))):
            raise ValueError('Joint recognition seal mismatch')
        save(out/(group+'-result.json'),module.score(token))


def invoke(args,action):
    subprocess.run([sys.executable,'-B',__file__,action,'--scores',str(args.scores),
                    '--forecasts',str(args.forecasts),'--out',str(args.out)],check=True,
                   env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('gate','run','authored-listen','broadcast-listen','authored-score','broadcast-score'))
    p.add_argument('--forecasts',type=Path,default=WORK/'forecasts.json')
    p.add_argument('--scores',type=Path,default=PARENT/'results.json')
    p.add_argument('--out',type=Path,default=WORK/'recognition')
    main(p.parse_args())
