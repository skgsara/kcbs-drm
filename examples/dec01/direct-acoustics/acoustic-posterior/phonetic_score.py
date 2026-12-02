"""After forecast sealing, compare conditional acoustic classes with independent stock and AM."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.special import expit, rel_entr
import soundfile as sf
from threadpoolctl import threadpool_limits

import teacher


ROOT, FIELD = teacher.ROOT, teacher.WORK
OUT = FIELD/'acoustic-posterior/phonetics'
PROTOCOL = teacher.PROTOCOL
METHOD = 'f8b41bbe0e73694c9f8ff69a5a140f3d7657f2d80c16c29124bc8bbba03d1438'
PREVIOUS = 'f7ca98d6b7a8851c829bf2da5c925ea28b4adff6f63e3bbf527aa2a97b5511a6'
AM_INFO = '1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'
METRICS = ('onset','vowel','coda','three_family')
ARMS = ('source','acoustic','candidate')
READINGS = {
    'kss': ('kss-readback-labelled','288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d',32),
    'fleurs': ('korean-readback/bandwidth-control','4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59',24),
}
RADIO = {'nov28-57-76':(57,76), 'nov28-95-114':(95,114)}
checked, digest = teacher.checked, teacher.digest


def read(path):
    return json.loads(path.read_bytes())


def inventory(path):
    checked(teacher.HERE/'protocol.md', PROTOCOL)
    checked(teacher.HERE/'phonetic-metric.md', METHOD)
    prior = read(checked(FIELD/'spectrum-trajectory/sealed.json', PREVIOUS))['sources']
    seal = read(path)
    if (seal['protocol_sha256'] != PROTOCOL or set(seal['sources']) != set(prior) or len(prior)!=11):
        raise ValueError('Incomplete forecast panel or different protocol')
    for name, rows in seal['sources'].items():
        if (not set(ARMS).issubset(rows) or len(rows)!=6
                or rows['source']['sha256']!=prior[name]['shipped_wav_sha256']):
            raise ValueError(f'Incorrect forecast arm or changed released source for {name}')
        for r in rows.values():
            p = checked(ROOT/r['path'], r['sha256'])
            info = sf.info(p)
            if (info.channels, info.samplerate, info.subtype, info.frames) != (1,32000,'PCM_16',prior[name]['words']*640):
                raise ValueError('Invalid forecast WAV')
            if info.frames != r['samples']:
                raise ValueError('Source PCM count differs')
    return seal['sources']


def native_am(audio, rate):
    # The adjacent AM source is already a native 12 kHz real signal. Retain the
    # historical fractional-sample delay and direct 12 -> 16 kHz frontend.
    ctc = teacher.ctc
    sound = ctc.prepared(audio, rate)
    n = 1+(len(sound)-ctc.RECEPTIVE)//ctc.HOP
    ph = np.empty((n, 68),dtype='f4')
    act = np.empty(n, dtype='f4')
    for a in range(0,n,600):
        b = min(n,a+600)
        lo,hi = max(0,a-100),min(n,b+100)
        end = (hi-1)*ctc.HOP+ctc.RECEPTIVE if hi<n else len(sound)
        x = sound[lo*ctc.HOP:end]
        x = (x-x.mean())/np.sqrt(x.var()+1e-7)
        out,=teacher.session.run(['logits'], {'input_values':x[None]})
        if out.shape!=(1,hi-lo,len(teacher.vocab)) or not np.isfinite(out).all():
            raise ValueError('Radio teacher grid differs')
        ph[a:b], act[a:b] = teacher.aggregate(out[0,a-lo:b-lo],teacher.labels)
    return ph,act


def extract(job):
    key, arm, pin, path, rate, span = job
    path = checked(path,pin)
    if rate == 12000:
        audio, actual = sf.read(path, dtype='float64')
        a,b = span
        positions = (a-5.26-326/12800)*rate + np.arange((b-a)*rate)
        if actual!=rate or audio.ndim!=1 or positions[0]<0 or positions[-1]>len(audio)-1:
            raise ValueError('AM reference grid differs')
        samples = np.interp(positions,np.arange(len(audio)),audio)
        ph,act = native_am(samples,rate)
    else:
        pcm, actual = sf.read(path, dtype='int16')
        if actual!=32000 or pcm.ndim!=1:
            raise ValueError('Unexpected signed WAV')
        samples = pcm if span is None else pcm[span[0]*rate:span[1]*rate]
        ph,act = teacher.native(samples)
    expected = 1 + (len(samples)*16000//rate-teacher.ctc.RECEPTIVE)//teacher.ctc.HOP
    if len(ph)!=expected or ph.shape!=(len(act),68):
        raise ValueError('Incomplete native CTC observations')
    out= OUT/(key+'-'+arm+'.npz')
    with NamedTemporaryFile(dir=OUT, delete=False) as handle:
        np.savez_compressed(handle, posterior=ph, activity=act)
    os.replace(handle.name,out)
    return key,arm,dict(path=str(out.relative_to(ROOT)),sha256=digest(out),rows=len(ph),
                        source_sha256=pin,source_grid_hz=rate,span_seconds=span,
                        input_samples=len(samples),input_sample_sha256=teacher.sha256(samples).hexdigest())


def jobs_for(sources, is_target):
    if not is_target:
        jobs = []
        for key in (*READINGS, *RADIO):
            name='nov28' if key in RADIO else key
            for arm in ARMS:
                r=sources[name][arm]
                jobs.append((key,arm,r['sha256'],ROOT/r['path'],32000,RADIO.get(key)))
        return jobs
    jobs=[]
    for key,(folder, meta_pin, _) in READINGS.items():
        table=read(checked(FIELD/folder/'frozen.json',meta_pin))
        r=table['files']['stock']
        jobs.append((key,'target',r['sha256'],FIELD/folder/r['path'],32000,None))
    am_pin=read(checked(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json',AM_INFO))['am_sha256']
    jobs.extend((key,'target',am_pin,FIELD/'simulcast-validation/comparison/6100.wav',12000,span)
                for key,span in RADIO.items())
    return jobs


def compute_features(seal, is_target, workers):
    sources=inventory(seal)
    OUT.mkdir(parents=True, exist_ok=True)
    forecast_hash=digest(seal)
    if is_target:
        read_stage(OUT/'forecasts.json',forecast_hash,ARMS)
    jobs=jobs_for(sources,is_target)
    # Registered strengths can yield identical WAVs. Equality of the complete
    # source hash, rate and crop is necessary before reusing one inference.
    unique={}
    for j in jobs:
        unique.setdefault((j[2],j[4],j[5]), j)
    feature={}
    with ProcessPoolExecutor(workers, initializer=teacher.initialize) as pool:
        for key,arm,row in pool.map(extract,unique.values()):
            feature[key,arm]=row
    result={}
    for key,arm,pin,_,rate,span in jobs:
        k, a, *_ = unique[pin,rate,span]
        result.setdefault(key,{})[arm] = feature[k,a]
    if len(result)!=4: raise ValueError('Missing comparison source')
    out=OUT/('references.json' if is_target else 'forecasts.json')
    teacher.save_json(out,dict(protocol_sha256=PROTOCOL,method_sha256=METHOD,
                      code_sha256=digest(Path(__file__)), teacher_sha256=digest(Path(teacher.__file__)),
                      model_sha256=teacher.ctc.MODEL, forecasts_sha256=forecast_hash, features=result))


def read_stage(path, forecast_hash, arms):
    stage=read(path)
    if (stage['protocol_sha256']!=PROTOCOL or stage['method_sha256']!=METHOD or
            stage['code_sha256']!=digest(Path(__file__)) or stage['teacher_sha256']!=digest(Path(teacher.__file__))
            or stage['model_sha256']!=teacher.ctc.MODEL or stage['forecasts_sha256']!=forecast_hash
            or set(stage['features'])!=set((*READINGS,*RADIO))):
        raise ValueError('Different recognizer prediction stage')
    for rows in stage['features'].values():
        if set(rows)!=set(arms):raise ValueError('Incomplete acoustic probability panels')
        for r in rows.values(): checked(ROOT/r['path'],r['sha256'])
    return stage['features']


def load(row):
    with np.load(checked(ROOT/row['path'],row['sha256']),allow_pickle=False) as entries:
        p, act = entries['posterior'].astype(float),entries['activity'].astype(float)
    if (p.shape!=(row['rows'],68) or act.shape!=(len(p),) or not np.isfinite(p).all() or
            not np.isfinite(act).all() or (p<0).any() or
            not all(np.allclose(f.sum(axis=1),1,atol=4e-7) for f in np.split(p,(19,40),axis=1))):
        raise ValueError('Invalid native probabilities')
    return p,0.15+0.85*expit(act)


def smooth(data):
    p,c=data
    pad=np.pad(c,(2,2),mode='edge')
    pp=np.pad(p*c[:,None],((2,2),(0,0)),mode='edge')
    w=(1,2,3,2,1)
    total=sum(weight*pad[j:j+len(c)] for j,weight in enumerate(w))
    mixed=sum(weight*pp[j:j+len(p)] for j,weight in enumerate(w))/total[:,None]
    return mixed,total/9.


def family_kl(target, prediction):
    p,w=target
    # Conditional KL equals the confidence-weighted expectation of the three
    # reference family log likelihood ratios; predicted confidence has no role.
    terms=rel_entr(p,np.maximum(prediction[0],1e-12))
    family=np.stack([g.sum(axis=1) for g in np.split(terms,(19,40),axis=1)],axis=1)
    scores=np.average(family,axis=0,weights=w)
    return dict(zip(METRICS,[*map(float,scores),float(scores.mean())],strict=True))


def one(target, pred):
    def pair(t,x):
        return dict(matched=family_kl(t,x), shifted=family_kl(t,(np.roll(x[0],100,axis=0),x[1])))
    return {kind:pair(t,x) for kind,t,x in [('native',target,pred),('smoothed',smooth(target),smooth(pred))]}


def summary(utterances):
    medians,pooled,paired={},{},{}
    for arm in ARMS:
        medians[arm]={}; pooled[arm]={}
        for alignment in ('matched','shifted'):
            block=np.array([[r[arm]['native'][alignment][m] for m in METRICS] for r in utterances])
            medians[arm][alignment]=dict(zip(METRICS,map(float,np.median(block,axis=0)),strict=True))
            weight=[r['confidence_mass'] for r in utterances]
            pooled[arm][alignment]=dict(zip(METRICS,map(float,np.average(block,axis=0,weights=weight)),strict=True))
    for key in ('source','acoustic'):
        d=np.array([r['candidate']['native']['matched']['three_family']-r[key]['native']['matched']['three_family']
                    for r in utterances])
        idx=np.random.default_rng(2026120336).integers(len(d),size=(10000,len(d)))
        paired[key]=dict(median=float(np.median(d)),improved=int((d<0).sum()),
                         bootstrap_95=np.quantile(np.median(d[idx],axis=1),[.025,.975]).tolist())
    return dict(medians=medians,confidence_pooled=pooled,paired_candidate_minus=paired)


def score(seal):
    inventory(seal)
    pin=digest(seal)
    forecast=read_stage(OUT/'forecasts.json',pin,ARMS)
    references=read_stage(OUT/'references.json',pin,['target'])
    results={}
    for key in (*READINGS,*RADIO):
        t=load(references[key]['target'])
        waves={a:load(rec) for a,rec in forecast[key].items()}
        if any(len(v[0])!=len(t[0]) for v in waves.values()):raise ValueError('Incompatible reference clock')
        centers=np.arange(len(t[0]))*640+399
        if key in READINGS:
            folder,meta_pin,num=READINGS[key]
            ledger=read(checked(FIELD/folder/'frozen.json',meta_pin))['utterances']
            if len(ledger)!=num:raise ValueError('Unregistered roster')
        else:
            ledger=[dict(filename=key,start_sample=0,end_sample=(RADIO[key][1]-RADIO[key][0])*32000)]
        utterances=[]
        for item in ledger:
            i,j=np.searchsorted(centers,(item['start_sample'],item['end_sample']))
            if i==j:raise ValueError('No frames inside annotated interval')
            target=t[0][i:j],t[1][i:j]
            row=dict(filename=item['filename'],start_frame=int(i),end_frame=int(j),rows=int(j-i),
                     confidence_mass=float(target[1].sum()))
            for a,(p,c) in waves.items():row[a]=one(target,(p[i:j],c[i:j]))
            utterances.append(row)
        results[key]=dict(**summary(utterances),utterances=utterances)
    def val(name,a):
        return results[name]['medians'][a]['matched']['three_family']
    criteria={name:all(val(name,'candidate')<val(name,a) for a in ('source','acoustic')) for name in READINGS}
    criteria.update({key:val(key,'candidate')<val(key,'source') for key in RADIO})
    return dict(protocol_sha256=PROTOCOL,method_sha256=METHOD,scorer_sha256=digest(Path(__file__)),
                forecast_sha256=pin, released_posterior_receipt_sha256=digest(OUT/'forecasts.json'),
                reference_posterior_receipt_sha256=digest(OUT/'references.json'),
                results=results,phonetic_criteria=criteria,phonetic_recognition_trigger=all(criteria.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('forecast','references','score'))
    p.add_argument('--seal',type=Path,default=FIELD/'acoustic-posterior/forecasts.json')
    p.add_argument('--output',type=Path,default=teacher.HERE/'phonetic-results.json')
    p.add_argument('--workers',type=int,choices=(1,2),default=2)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.action=='score':
            teacher.save_json(a.output,score(a.seal))
        else:
            compute_features(a.seal,a.action=='references',a.workers)
