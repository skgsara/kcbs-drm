"""Post-seal eSTOI, delivery levels and registered gates for the six local-power arms."""
from pathlib import Path

import numpy as np
import soundfile as sf
from pystoi import stoi
from threadpoolctl import threadpool_limits

from run import ALL,ARMS,HERE,KSS,KSS_SEAL,PROTOCOL,WORK,code,prior


def section(begin,end,ref,waves,clips,seed,scale=1.):
    values={}
    target=ref.astype(float)
    energy=np.mean(target**2)
    for arm,y in waves.items():
        w=y[begin:end].astype(float)*scale
        if w.shape!=target.shape or len(w)!=end-begin:
            raise ValueError('different scoring grid')
        np.random.seed(seed)
        n=int(np.searchsorted(clips[arm],end)-np.searchsorted(clips[arm],begin))
        values[arm]=dict(estoi=float(stoi(target,w,32000,extended=True)),rms_vs_reference_db=float(10*np.log10(np.mean(w**2)/energy)),
                         additional_clipping=n,clipping_fraction=n/(end-begin))
    return values


def cases(name,source):
    waves,clips={},{}
    for a,pin in source['arms'].items():
        waves[a]=prior.pcm(WORK/name/(a+'.wav'),pin['wav_sha256'])
    counts=prior.checked(WORK/name/'clip-indices.npz',source['clipping_indices_sha256'])
    with np.load(counts,allow_pickle=False) as z:
        for a in ARMS:
            clips[a]=z[a]
            if np.any(np.diff(clips[a])<=0) or len(clips[a])!=source['arms'][a]['additional_rounded_clip']:
                raise ValueError('invalid clipping positions')
    base=dict(iq_sha256=source['iq_sha256'],projection_sha256=source['projection_sha256'],whole=source['arms'],
              native_words=source['words'],eligible_words=source['eligible_words'])
    if name=='nov28':
        release,_=prior.radio_info()
        am,rate=sf.read(prior.checked(prior.RF/'comparison/6100.wav',release['am_sha256']))
        assert rate==12000
        intervals=[]
        for (lo,hi),prev in zip([(57,76),(95,114)],release['intervals']):
            assert prev['seconds']==[lo,hi] and prev['primary']
            coord=lo*12000-63120-326*15/16+np.arange((hi-lo)*32000)*3/8
            ref=np.interp(coord,np.arange(len(am)),am)
            scores={}
            for key,target in [('fixed',ref),('shifted',np.roll(ref,5*32000))]:
                scores[key]=section(lo*32000,hi*32000,target,waves,clips,20261202,scale=1/32768.)
                if abs(scores[key]['prior']['estoi']-prev[key+'_estoi'])>1e-10:
                    raise ValueError('radio baseline/shift changed')
            intervals.append(dict(seconds=[lo,hi],**scores))
        return dict(**base,am_sha256=release['am_sha256'],intervals=intervals)
    if name=='kss':
        frozen=prior.read(prior.checked(KSS/'frozen.json',KSS_SEAL))
        old=prior.read(prior.checked(HERE.parents[1]/'kss-readback/scores.json','ace75389646cce9c00e8cc2a26aaaa6fc6bc979659b0f8f216b4497ebfa6e3d6'))
        if old['waveform_seal_sha256']!=KSS_SEAL or len(frozen['utterances'])!=32:
            raise ValueError('different KSS reference')
        pin=frozen['files']['stock']
        stock=prior.pcm(KSS/pin['path'],pin['sha256'])
        results=[]
        for i,(q,previous) in enumerate(zip(frozen['utterances'],old['utterances'])):
            lo,hi=q['start_sample'],q['end_sample']
            if [lo,hi]!=[previous['start_sample'],previous['end_source_sample']]:
                raise ValueError('KSS assessment grid changed')
            scores=section(lo,hi,stock[lo:hi],waves,clips,20261202+i)
            if abs(scores['prior']['estoi']-previous['arms']['waveform']['estoi_vs_stock'])>1e-10:
                raise ValueError('KSS established estimate differs')
            results.append(dict(utterance=i,start_sample=lo,end_sample=hi,arms=scores))
        return dict(**base,stock_sha256=pin['sha256'],utterances=results)
    info=prior.held_info()[name]
    ref=prior.stock(prior.HOLDOUTS/name/'speech.192',info['reference_stream_sha256'],info['reference_pcm_s16le_sha256'])
    res=section(0,len(ref),ref,waves,clips,info['estoi_seed'])
    if abs(res['prior']['estoi']-info['arms']['waveform']['pcm16_estoi'])>1e-10:
        raise ValueError('Seoul baseline changed')
    return dict(**base,stock_sha256=info['reference_pcm_s16le_sha256'],arms=res)


def cohort(rows):
    scores={a:np.array([r[a]['estoi'] for r in rows]) for a in ARMS}
    return dict(median={a:float(np.median(v)) for a,v in scores.items()},
                at_least_060={a:int((v>=.60).sum()) for a,v in scores.items()},
                median_gain={a:float(np.median(scores['candidate']-v)) for a,v in scores.items() if a!='candidate'},
                improved_items={a:int((scores['candidate']>v).sum()) for a,v in scores.items() if a!='candidate'})


def report():
    seal=prior.read(WORK/'sealed.json')
    fit=prior.read(prior.checked(WORK/'fit.json',seal['fit_sha256']))
    if seal['protocol_sha256']!=PROTOCOL or seal['implementation']!=code() or tuple(seal['sources'])!=ALL:
        raise ValueError('incomplete or changed predictions')
    for name,row in seal['sources'].items():
        if tuple(row['arms'])!=ARMS:
            raise ValueError('missing arm')
        for a,k in row['arms'].items():
            prior.checked(WORK/name/(a+'.wav'),k['wav_sha256'])
    results={}
    for name,source in seal['sources'].items():
        results[name]=cases(name,source)
        print('scored',name,flush=True)
    seoul=[results[n]['arms'] for n in prior.HELD]
    kss=[r['arms'] for r in results['kss']['utterances']]
    radio=[r['fixed'] for r in results['nov28']['intervals']]
    stats={k:cohort(v) for k,v in [('seoul',seoul),('kss',kss),('radio',radio)]}
    controls=('static','mode','shuffled')
    gates={}
    gates['median_over_packaged']=all(stats[c]['median_gain']['prior']>=.005 for c in ('seoul','kss'))
    gates['support_over_packaged']=(stats['seoul']['improved_items']['prior']>=6 and stats['kss']['improved_items']['prior']>=22)
    gates['radio_magnitude']=all(v['candidate']['estoi']-v['prior']['estoi']>=.002 for v in radio)
    gates['attribution_on_authored']=all(stats[c]['median_gain'][a]>=.001 for c in ('seoul','kss') for a in controls)
    gates['attribution_on_air']=all(v['candidate']['estoi']>v[a]['estoi'] for v in radio for a in controls)
    gates['radio_timing']=all(r['fixed']['candidate']['estoi']>r['shifted']['candidate']['estoi'] for r in results['nov28']['intervals'])
    gates['seoul_rms']=all(abs(v['candidate']['rms_vs_reference_db'])<=6 for v in seoul)
    gates['kss_rms']=all(abs(v['candidate']['rms_vs_reference_db'])<=6 for v in kss if abs(v['prior']['rms_vs_reference_db'])<=6)
    gates['clip']=all(v['candidate']['clipping_fraction']<.01 for v in [*seoul,*kss,*radio])
    gates['whole_rms']=all(abs(k['whole']['candidate']['rms_change_db'])<=.5 for k in results.values())
    gates['passed']=all(gates.values())
    result=dict(protocol_sha256=PROTOCOL,score_sha256=prior.sha(Path(__file__)),seal_sha256=prior.sha(WORK/'sealed.json'),
                fit=fit,gates=gates,cohorts=stats,sources=results)
    prior.save(WORK/'results.json',result)


if __name__=='__main__':
    prior.checked(HERE/'protocol.md',PROTOCOL)
    with threadpool_limits(limits=1):
        report()
