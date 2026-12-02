"""Secondary audio-only measurement of the previously issued single-IQ repeat-rate tone."""
import argparse
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from pitches import FIELD,OUT,HERE,CLIPS,RADIO,checked,sha,save,read,pitches
from score import ROLES,body,trials,summarize,two_roles,combine_contrasts,passes,bootstrap

PIN='931bd36c5e40a544cef2c8915740df763a18312f9dbf63017fd3f967779b1195'
PREV='d86179aea89756b89fe4a6f23c24f8b813763f31448e945b753dbfb617a090a0'
WAV_PINS={'duet':'0a7789da6a510a410f0d355ad97416e5204b86f1fedd0a01b15d6e6be4fa429e',
          'instrumental':'bd61aece2ae4f9300d1a3aba356ce51c0443078e337feac691e4a02d4868a028'}


def wav(kind):
    path=FIELD/RADIO[kind][2]
    rep=read(path/'report.json')
    item=rep['files'][0]
    sound=checked(path/item['file'],WAV_PINS[kind])
    assert item['sha256']==WAV_PINS[kind]
    sr,pcm=wavfile.read(sound)
    assert sr==32000 and pcm.dtype==np.int16 and pcm.ndim==1
    return rep,item,pcm


def render():
    pri=read(OUT/'query-seal.json')
    rows={}
    for kind in WAV_PINS:
        rep,item,pcm=wav(kind)
        x=resample_poly(pcm.astype(float)/32768,1,2).astype('f4')
        for key,source,t,ref,n in CLIPS:
            if source!=kind: continue
            old=pri['rows'][key]
            assert rep['projection_sha256']==old['projection'] and rep['track_sha256']==old['ordered']
            assert old['native_first']==20*item['first_native_tick']+item['first_slot']+round(t*50)
            with body(pri,key) as q:
                hz=np.where(q['observed'],pitches(x,t,n,'query'),np.nan)
                tcx=np.where(np.isfinite(q['tcx']),hz,np.nan)
            dst=OUT/(key+'-tone.npz')
            np.savez(dst,all=hz,tcx=tcx)
            rows[key]=dict(file=dst.name,sha256=sha(dst),signed_wav_sha256=WAV_PINS[kind],iq=old['iq'],native_first=old['native_first'])
    save(OUT/'oscillator-seal.json',dict(protocol=PIN,code=sha(__file__),rows=rows))


def score():
    previous=read(checked(OUT/'results.json',PREV))
    r=read(OUT/'performance-target-seal.json')
    q=read(OUT/'oscillator-seal.json')
    assert q['protocol']==PIN and len(q['rows'])==7
    totals={}; sections={}; clips={}
    for kind in WAV_PINS:
        totals[kind]={}
        for arm in ('all','tcx'):
            byrole={k:[] for k in ROLES}; contrasts=[]
            for key,source,t,ref,n in CLIPS:
                if source!=kind: continue
                with body(q,key) as query, body(r,key) as targets:
                    hz=query[arm]
                    co=two_roles(hz,targets['voice'],targets['bass'])
                    contrasts.append(co)
                    z={role:trials(hz,targets[role]) for role in ROLES}
                for k in ROLES: byrole[k].append(z[k])
                sections.setdefault(key,{})[arm]={k:summarize([z[k]]) for k in ROLES}
            co=combine_contrasts(contrasts)
            metrics={'distinct_roles':co}
            for k in ROLES:
                ts=byrole[k]; summary=summarize(ts)
                passed=passes(summary,sum(x['match'][:,0].any() for x in ts),3 if kind=='duet' else 2,False)
                cal=previous['calibration']['by_known_role']
                passed=bool(passed and cal[k]['passed'])
                other=ROLES[1-ROLES.index(k)]
                source=bool(passed and all(row['passed'] for row in cal.values()) and co[k]['joint_words']>=25 and
                       co[k]['fraction']-co[other]['fraction']>=.15 and (kind!='instrumental' or k!='voice'))
                metrics[k]=dict(results=summary,passed_time_pitch=passed,source_attributable=source)
                if kind=='duet':metrics[k]['bootstrap']=bootstrap(ts)
            totals[kind][arm]=metrics
        if totals[kind]['all']['bass']['passed_time_pitch']:
            rep,item,pcm=wav(kind)
            first,end=(20,66) if kind=='duet' else (2.4,26.4)
            excerpt=pcm[round(32000*first):round(32000*end)]
            path=HERE/(kind+'-repeat-rate.wav')
            wavfile.write(path,32000,excerpt)
            clips[kind]=dict(file=path.name,sha256=sha(path),iq_only_full_wav_sha256=WAV_PINS[kind],
                    elapsed_seconds=[first,end],samples=len(excerpt))
    result=dict(protocol_sha256=PIN,result_sha256=PREV,forecast_sha256=sha(OUT/'oscillator-seal.json'),
                code_sha256=sha(__file__),totals=totals,sections=sections,files=clips)
    save(HERE/'oscillator.json',result)
    save(OUT/'oscillator.json',result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['render','score'])
    checked(HERE/'oscillator-protocol.md',PIN)
    args=p.parse_args()
    render() if args.stage=='render' else score()
