"""Prospectively test the fixed static receipt on distinct read-speech inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run as follow
import measure
from envelope import DIRECT,deviation,spectrum
from evs_transition_glottal import transition_glottal
from local_power import render

prior=follow.prior
WORK=follow.WORK/'static-qualification'
PROTO='3c8bdd83245e554ba5e7a383634ff820da46f568371db12530237dae9665e540'
FLEURS=prior.BASE/'korean-readback/bandwidth-control'
FLEURS_PIN='4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
ACOUSTICS=HERE.parents[2]
ENGLISH=tuple('librivox-en-spc160-'+name for name in ('duringmusic','withaflower','anticipation'))
ALL=(*ENGLISH,'fleurs','nov28')
ARMS=('prior','static','common','shuffled','level','onset_preserved')


def checksum(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def source_pins():
    return prior.read(prior.checked(ACOUSTICS/'waveform-speech-objective/level-calibration/old-eight.json',
                                    '027307a8999a038ceef497302fef98df138a13a6cba359eaa5e17e2b676e4b93'))['sources']


def english(name):
    sys.path.append(str(ACOUSTICS/'speech-generalization'))
    from prepare_korean import direct_words
    row=next(r for r in source_pins() if r['source']==name)
    full=prior.read(prior.checked(ACOUSTICS/'waveform-speech-objective/results.json',
                                  '2d324530c0aacdb0234c93f3e89ae27e46f2d35d9fc55979226f60ec488b48a0'))
    info=next(r for r in full['sources'] if r['source']==name)
    weights=prior.BASE/'waveform-speech-objective/level-calibration/old-waves'
    raw_manifest=prior.read(prior.checked(weights/'manifest.json','79e51b0b06f832a5daa744ba46d0fb8f21269b320bd482f56a840e30a142f0db'))
    frozen=raw_manifest['sources'][name]
    file=prior.checked(weights/frozen['file'],frozen['sha256'])
    with np.load(file,allow_pickle=False) as z:
        unscaled=z['waveform']
    if checksum(unscaled)!=row['arms']['waveform']['unscaled_waveform_sha256']:
        raise ValueError('published A1 source-excluded waveform differs')
    wave=np.clip(np.rint(unscaled*row['gain']),-32767,32767).astype('<i2')
    if checksum(wave)!=row['arms']['waveform']['pcm_s16le_sha256']:
        raise ValueError('A1 delivery gain changed')
    path=prior.ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'speech.192'
    words=direct_words(prior.checked(path,info['stream_sha256']))
    return words,wave,dict(source_type='open stock encode projected to 22 received columns; source-excluded acoustic fold',
                           stream_sha256=info['stream_sha256'],source_fold=row['calibration_fold'],prior_pcm_sha256=checksum(wave))


def inputs(name):
    if name in ENGLISH:
        return english(name)
    if name=='nov28':
        return prior.inputs(name)
    from estimate_kcbs_speech import observed
    info=prior.read(prior.checked(FLEURS/'frozen.json',FLEURS_PIN))
    mode_ref=prior.read(prior.checked(ACOUSTICS/'korean-readback/bandwidth-control/modes.json',
                                      '5aa5a63fc562130953d98304eb3dfd429f698649a3c12375d1099b953468d1c6'))
    if mode_ref['counts']['forced_full']['bandwidth']!={'SWB':15660} or mode_ref['counts']['forced_source']['bandwidth']!={'SWB':14700}:
        raise ValueError('not registered forced SWB encoding')
    path=prior.checked(FLEURS/'a/programme-slots.npz',info['projection_sha256'])
    coords,words=observed(path)
    prior.checked(FLEURS/'a/challenge.wav',info['iq_sha256'])
    wave=prior.pcm(FLEURS/info['files']['waveform']['path'],info['files']['waveform']['sha256'])
    if np.any(np.diff(coords)!=1) or len(words)!=15660:
        raise ValueError('gapped IQ')
    return words,wave,dict(iq_sha256=info['iq_sha256'],projection_sha256=info['projection_sha256'],
                           prior_wav_sha256=info['files']['waveform']['sha256'],forced_swb_words=len(words),source_swb_words=14700)


def smoother(words,wave,alpha):
    if len(wave)!=len(words)*640:
        raise ValueError('waveform clock')
    # The filter depends on only mode eligibility and the same-source PCM.
    take=np.repeat(np.isin(words[:,0]&0xfc,[0x50,0x58,0x98]),4)
    dev=deviation(spectrum(wave))
    correction=np.clip(-dev*alpha,-.8,.8)
    correction[~take]=0
    return take,dev,correction


def seal_one(name):
    words,wave,origin=inputs(name)
    older=prior.read(prior.checked(HERE.parent/'results.json','43f8c7dafc6a11d3633f39b4b9a56f67934f467e3231b14150086fe946014c0d'))
    alpha=np.array(older['fit']['static_smoothing'])
    take,dev,static=smoother(words,wave,alpha)
    # Replacing every non-mode visible octet cannot change the actual correction;
    # validate mask independence on a bounded excerpt, without changing input PCM.
    count=min(len(words),101)
    rng=np.random.default_rng(161)
    poisoned=words[:count].copy()
    mask=DIRECT.copy()
    mask[0]=False
    poisoned[:,mask]=rng.integers(0,256,size=(count,int(mask.sum())),dtype=np.uint8)
    for a,b in zip(smoother(words[:count],wave[:640*count],alpha),smoother(poisoned,wave[:640*count],alpha)):
        np.testing.assert_array_equal(a,b)
    np.testing.assert_array_equal(render(wave[:640*count],np.zeros((count*4,6)),np.zeros(count*4,bool))[0],wave[:640*count])
    order=np.arange(len(words))
    rng=np.random.default_rng(2026120218)
    for m in np.unique(words[:,0]):
        ix=np.flatnonzero(words[:,0]==m)
        order[ix]=rng.permutation(ix)
    proposals=dict(static=static,common=np.clip(-dev*np.mean(alpha),-.8,.8),
                   shuffled=static.reshape(-1,4,6)[order].reshape(-1,6))
    onsets=transition_glottal(words,np.broadcast_to(DIRECT,words.shape))['source_row']
    spans=(onsets[:,None]*640+np.arange(256)).ravel()
    dest=WORK/name
    dest.mkdir(exist_ok=False)
    base_energy=np.mean(wave.astype(float)**2)
    arms,clips={},{}
    for a in ARMS:
        if a=='prior':
            out=wave
            clipped=np.empty(0,dtype=np.int64)
        elif a in proposals:
            proposals[a][~take]=0
            out,clipped,error=render(wave,proposals[a],take)
            if error>=1e-12:
                raise ValueError('analysis-band power drift')
            if a=='static':
                candidate=out.copy()
                static_clips=clipped
                scalar=np.sqrt(np.mean(candidate.astype(float)**2)/base_energy)
        elif a=='level':
            rounded=np.rint(wave*scalar)
            out=np.clip(rounded,-32767,32767).astype('<i2')
            clipped=np.flatnonzero(abs(rounded)>32767)
        else:
            out=candidate.copy()
            out[spans]=wave[spans]
            clipped=np.setdiff1d(static_clips,spans,assume_unique=True)
        path=dest/(a+'.wav')
        with path.open('xb') as f:
            wavfile.write(f,32000,out)
        h=prior.sha(path)
        if name=='nov28' and a in ('prior','static') and h!=older['sources']['nov28']['whole'][a]['wav_sha256']:
            raise ValueError('historical broadcast forecast changed')
        arms[a]=dict(wav_sha256=h,added_clips=len(clipped),rms_vs_prior_db=float(10*np.log10(np.mean(out.astype(float)**2)/base_energy)))
        clips[a]=clipped
    cp=dest/'clipped.npz'
    with cp.open('xb') as f:
        np.savez(f,**clips)
    print('sealed',name,flush=True)
    return name,dict(**origin,words=len(words),eligible_words=int(take.sum())//4,observed_glottal_onsets=len(onsets),
                     prior_restored_onset_samples=int((wave[spans]!=candidate[spans]).sum()),
                     baseline_rms_scalar=scalar,clips_sha256=prior.sha(cp),arms=arms)


def seal(workers):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=dict(pool.map(seal_one,ALL))
    prior.save(WORK/'sealed.json',dict(protocol_sha256=PROTO,implementation_sha256=prior.sha(Path(__file__)),sources=rows))


def section(lo,hi,ref,waves,clips,seed,scale=1.):
    # Reuse the established scorer with this study's explicit six arm names.
    return measure.section(lo,hi,ref,waves,clips,seed,scale)


def assess(name,pin):
    base={k:v for k,v in pin.items() if k!='arms'}
    waves={a:prior.pcm(WORK/name/(a+'.wav'),p['wav_sha256']) for a,p in pin['arms'].items()}
    with np.load(prior.checked(WORK/name/'clipped.npz',pin['clips_sha256']),allow_pickle=False) as z:
        clips={a:z[a] for a in ARMS}
    base['whole']=pin['arms']
    if name in ENGLISH:
        row=next(r for r in source_pins() if r['source']==name)
        path=prior.ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'clean.pcm'
        target=np.fromfile(prior.checked(path,row['registered_stock_pcm_sha256']),'<i2')
        s=section(0,len(target),target,waves,clips,20261206+row['calibration_fold'])
        if abs(s['prior']['estoi']-row['arms']['waveform']['pcm16_estoi'])>1e-10:
            raise ValueError('published A1 score or time grid differs')
        return dict(**base,arms=s,stock_pcm_sha256=row['registered_stock_pcm_sha256'])
    if name=='nov28':
        import soundfile as sf
        r,_=prior.radio_info()
        am,rate=sf.read(prior.checked(prior.RF/'comparison/6100.wav',r['am_sha256']))
        assert rate==12000
        prev=prior.read(HERE.parent/'results.json')['sources']['nov28']['intervals']
        windows=[]
        for i,(lo,hi) in enumerate([(57,76),(95,114)]):
            t=lo*12000-63120-326*15/16+np.arange((hi-lo)*32000)*3/8
            ref=np.interp(t,np.arange(len(am)),am)
            arms={}
            for key,target in [('fixed',ref),('shifted',np.roll(ref,5*32000))]:
                arms[key]=section(lo*32000,hi*32000,target,waves,clips,20261202,scale=1/32768.)
                for a in ('prior','static'):
                    if abs(arms[key][a]['estoi']-prev[i][key][a]['estoi'])>1e-10:
                        raise ValueError('earlier radio score differs')
            windows.append(dict(seconds=[lo,hi],**arms))
        return dict(**base,intervals=windows,am_sha256=r['am_sha256'])
    f=prior.read(prior.checked(FLEURS/'frozen.json',FLEURS_PIN))
    earlier=prior.read(prior.checked(ACOUSTICS/'korean-readback/bandwidth-control/audio.json',
                                    '8a990e5d309de87538c3bcbab504903f0918a22d5becbcf34a3b766c21256296'))
    p=f['files']['stock']
    target=prior.pcm(FLEURS/p['path'],p['sha256'])
    scores=[]
    for i,(u,registered) in enumerate(zip(f['utterances'],earlier['utterances'],strict=True)):
        lo,hi=u['start_sample'],u['end_sample']
        if (lo,hi)!=(registered['start_sample'],registered['end_sample']):
            raise ValueError('forced FLEURS grid differs')
        arms=section(lo,hi,target[lo:hi],waves,clips,20261202+i)
        if abs(arms['prior']['estoi']-registered['forced']['arms']['waveform']['estoi_vs_stock'])>1e-10:
            raise ValueError('published forced-track eSTOI differs')
        scores.append(dict(utterance=i,start=lo,end=hi,arms=arms))
    return dict(**base,utterances=scores,stock_sha256=p['sha256'])


def summarize(rows):
    scores={a:np.array([q[a]['estoi'] for q in rows]) for a in ARMS}
    return dict(median={a:float(np.median(v)) for a,v in scores.items()}, count_at_least_060={a:int((v>=.60).sum()) for a,v in scores.items()},
                gains={a:dict(median=float(np.median(scores['static']-v)),positive=int((scores['static']>v).sum()),
                              median_absolute=float(np.median(abs(scores['static']-v)))) for a,v in scores.items() if a!='static'})


def score():
    sealed=prior.read(WORK/'sealed.json')
    if tuple(sealed['sources'])!=ALL or sealed['protocol_sha256']!=PROTO or sealed['implementation_sha256']!=prior.sha(Path(__file__)):
        raise ValueError('forecasts are incomplete or changed')
    for n,r in sealed['sources'].items():
        if tuple(r['arms'])!=ARMS:
            raise ValueError('incomplete condition set')
        for a,p in r['arms'].items():
            prior.checked(WORK/n/(a+'.wav'),p['wav_sha256'])
    res={}
    for n in ALL:
        res[n]=assess(n,sealed['sources'][n])
        print('scored',n,flush=True)
    e=[res[n]['arms'] for n in ENGLISH]
    k=[v['arms'] for v in res['fleurs']['utterances']]
    radio=[v['fixed'] for v in res['nov28']['intervals']]
    eng,kor=summarize(e),summarize(k)
    populations=(eng,kor)
    gates=dict(majority=eng['gains']['prior']['positive']>=2 and kor['gains']['prior']['positive']>=13,
               primary=eng['gains']['prior']['median']>0 and kor['gains']['prior']['median']>=.002,
               timing_and_level=all(v['gains'][a]['median']>=.001 for v in populations for a in ('shuffled','level')),
               common=all(v['gains']['common']['median']>=-.001 for v in populations),
               onset=all(v['gains']['onset_preserved']['median_absolute']<=.001 for v in populations),
               sustained_radio=all(v['fixed']['static']['estoi']-v['fixed']['prior']['estoi']>=.002 and
                                   v['fixed']['static']['estoi']>v['shifted']['static']['estoi'] for v in res['nov28']['intervals']),
               whole_rms=all(abs(v['whole']['static']['rms_vs_prior_db'])<=.5 for v in res.values()),
               clipping=all(v['static']['clipping_fraction']<.01 for v in [*e,*k,*radio]),
               levels=all(abs(v['static']['rms_vs_reference_db'])<=6 for v in [*e,*k] if abs(v['prior']['rms_vs_reference_db'])<=6))
    gates['passes']=all(gates.values())
    prior.save(WORK/'results.json',dict(protocol_sha256=PROTO,implementation_sha256=prior.sha(Path(__file__)),seal_sha256=prior.sha(WORK/'sealed.json'),
                                        gates=gates,english=eng,fleurs=kor,radio=summarize(radio),sources=res))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['seal','score'])
    p.add_argument('--workers',type=int,choices=(1,2,3),default=2)
    a=p.parse_args()
    prior.checked(HERE/'protocol.md',PROTO)
    WORK.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        seal(a.workers) if a.stage=='seal' else score()
