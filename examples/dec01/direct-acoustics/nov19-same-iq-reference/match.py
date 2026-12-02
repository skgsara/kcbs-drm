"""Independently match the two archival comparison waveforms to the sealed analogue radio clocks."""
from pathlib import Path
import subprocess

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter, fftconvolve, resample_poly, sosfiltfilt
from threadpoolctl import threadpool_limits

from receive import HERE, PROTOCOL, ROOT, WORK, checked, digest, save
import json

FS = 6000
STEP = 120
TOL = 144
TRACKS = {'duet':('longing-is-my-happiness.mp3','75df792989414ef83c473c39894dd878194af8659cf8e9f8703cb7143080b2d4','170940'),
          'solo':('mothers-voice.mp3','f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc','173139')}


def condition(x):
    filt = butter(4,(350,2800),fs=12000,btype='bandpass',output='sos')
    return resample_poly(sosfiltfilt(filt,x),1,2)


def search(reference,channel,eligible):
    n = len(channel)
    if len(eligible)!=n or len(reference)<8*FS:
        raise ValueError('incorrect reference or radio grid')
    good = np.r_[0,np.cumsum(eligible)]
    valid = (good[FS:]-good[:-FS])==FS
    power = np.r_[0,np.cumsum(channel**2)]
    dc = np.r_[0,np.cumsum(channel)]
    norm = np.sqrt(np.maximum((power[FS:]-power[:-FS])-(dc[FS:]-dc[:-FS])**2/FS,1e-15))
    delays = np.arange(-len(reference)//STEP,n//STEP+1)*STEP
    centers = np.arange(2,len(reference)/FS-1+1e-9,2).astype(int)
    rms = np.sqrt(np.mean(reference**2))
    summaries,queries = [],[]
    for c in centers:
        start = c*FS-FS//2
        q = reference[start:start+FS]
        if np.sqrt(np.mean(q**2))<rms*10**(-35/20):
            continue
        queries.append((int(c),start,q-q.mean()))

    if not valid.any():
        return dict(status='insufficient_RF_search_coverage',active_search=sum(c%4==0 for c,_,_ in queries),
                    active_test=sum(c%4!=0 for c,_,_ in queries),passes=False)

    def waveform(q):
        return fftconvolve(channel,q[::-1],mode='valid')/(norm*np.sqrt(q@q))

    for c,start,q in queries:
        corr = waveform(q)
        positions = delays+start
        usable = (positions>=0)&(positions<len(corr))
        row = np.full((2,len(delays)),np.nan)
        for i,sign in enumerate((1,-1)):
            scores = maximum_filter1d(np.where(valid,corr*sign,-np.inf),size=2*TOL+1,mode='constant',cval=-np.inf)
            row[i,usable] = scores[positions[usable]]
        row[~np.isfinite(row)] = np.nan
        summaries.append(row)
    if not summaries:
        return dict(status='no_active_queries',passes=False)
    values = np.stack(summaries)
    is_train = np.array([c%4==0 for c,_,_ in queries])

    def totals(array):
        count = np.isfinite(array).sum(axis=0)
        return np.where((count>=4)&(count>=.6*len(array)),np.nansum(array,axis=0),-np.inf)

    train = totals(values[is_train])
    if not np.isfinite(train).any():
        return dict(status='insufficient_RF_search_coverage',active_search=int(is_train.sum()),
                    active_test=int((~is_train).sum()),passes=False)
    s,i = np.unravel_index(np.argmax(train),train.shape)
    sign = (1,-1)[s]
    nominated = int(delays[i])
    tests = totals(values[~is_train,s])
    basic = dict(polarity=sign,delay_seconds=nominated/FS,active_search=int(is_train.sum()),active_test=int((~is_train).sum()),
                 available_search=int(np.isfinite(values[is_train,s,i]).sum()),available_test=int(np.isfinite(values[~is_train,s,i]).sum()))
    if not np.isfinite(tests[i]):
        return dict(**basic,status='insufficient_RF_test_coverage',passes=False)
    distant = np.isfinite(tests)&(abs(delays-nominated)>FS//2)
    rank = (1+int(np.sum(tests[distant]>=tests[i])))/(1+int(distant.sum()))
    held=[]
    for j,(c,start,q) in enumerate(queries):
        if is_train[j] or not np.isfinite(values[j,s,i]):
            continue
        corr = sign*waveform(q)
        at = start+nominated
        background = corr[valid&(abs(np.arange(len(corr))-at)>.5*FS)]
        if not len(background):
            continue
        score = float(values[j,s,i])
        threshold = float(np.quantile(background,.99))
        held.append(dict(center=c,best_correlation=score,wrong_99th=threshold,hit=score>=.12 and score>=threshold+.025))
    hits = [r['center'] for r in held if r['hit']]
    span = max(hits)-min(hits) if hits else 0
    return dict(**basic,status='scored',test_empirical_rank=rank,test_distant_origins=int(distant.sum()),test_hits=len(hits),
                test_hit_span_seconds=span,passes=len(hits)>=4 and span>=6 and rank<=.005,test=held)


def controls():
    rng = np.random.default_rng(2026120272)
    ref = condition(rng.normal(size=36*12000))
    rows = {}
    for k,sign in (('positive',1),('negative',-1),('independent',0)):
        y = condition(rng.normal(size=58*12000))
        pos = round(12.363*FS)
        if sign:
            y[pos:pos+len(ref)] += .9*sign*ref
        result = search(ref,y,np.ones(len(y),bool))
        if bool(result['passes'])!=bool(sign) or (sign and (result['polarity']!=sign or abs(result['delay_seconds']-pos/FS)>.026)):
            raise ValueError(f'authored timing control failed: {k}')
        rows[k] = result
    return rows


def compare():
    checked(HERE/'protocol.md',PROTOCOL)
    checks = controls()
    seal = json.loads((WORK/'rf.json').read_bytes())
    pairs = {}
    for name,(filename,pin,correct) in TRACKS.items():
        path = checked(ROOT/'examples/nov19'/filename,pin)
        command = ['ffmpeg','-v','error','-i',str(path),'-f','f64le','-ar','12000','-ac','1','pipe:1']
        pcm = np.frombuffer(subprocess.check_output(command),'<f8')
        ref = condition(pcm)
        for key,r in seal['sources'].items():
            y = condition(np.load(checked(WORK/r['file'],r['sha256']),allow_pickle=False))
            valid = np.zeros(len(y),bool)
            for v in r['regions']:
                valid[v['start']*FS:v['stop']*FS] = v['eligible']
            pairs[f'{name}-{key}'] = dict(correct_pair=key==correct,mp3_sha256=pin,**search(ref,y,valid))
            print(name,key,pairs[f'{name}-{key}']['status'],flush=True)
    save(WORK/'matching.json',dict(protocol_sha256=PROTOCOL,rf_seal_sha256=digest(WORK/'rf.json'),controls=checks,pairs=pairs))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        compare()
