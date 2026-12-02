"""Locate frozen single-IQ music dynamics and period estimates on a complete, fixed album."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from scipy.signal.windows import hann
import soundfile as sf
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
FIELD = ROOT/'work/dec02-spectrum'
STUDY = FIELD/'music-period-trajectory'
WORK = STUDY/'album-acoustics'
PROTO = 'c380ecc6864600092ef63f16c8d54a0e0e2ca769f8b77549c184e1f5f37e80b2'
ROSTER = '21a12353883bc9b6142dc9a25f0ad0660be5dbda7983861b13122d187390b5e5'
PITCH = 'bb4f69d0f359c0e847698ec9aa38182c4b375a52c087437f0e04599d57202db4'
WAV = {'3205':'b71ea43db2b7b0f165b6873e457bea793475e1d466e2525997b8972194c6ddfc',
       '6140':'699642e90c83cc28c4e8a81da1cfd3f3a8cf506b9f7aa8ae75a60499b42ca347'}
PERIODS = {'3205':'072e08c3e00ed10e003b9e636f7e7af80c93723644743d319ff1b70c0352e31c',
           '6140':'f0195ed724c10d6c406b78e47c93bca3383d8221d884fce77693d3c05a792f20'}
EXCERPTS = {'primary':(2631293400,600), 'disjoint':(2631294050,500)}
COLUMNS = ('rhythm','pitch','combined')
BLOCK = 20
RATE = 12800
HOP = 256


def digest(path, algorithm='sha256'):
    with path.open('rb') as stream:
        return file_digest(stream,algorithm).hexdigest()


def checked(path,pin,algorithm='sha256'):
    if digest(path,algorithm) != pin:
        raise ValueError(f'Different {algorithm} for {path}')
    return path


def write(path,value):
    with path.open('x') as output:
        json.dump(value,output,indent=2,allow_nan=False)
        output.write('\n')


def rhythm(pcm):
    """Three smoothed log energies and positive attack, native words centered at 10+20k ms."""
    n = len(pcm)//HOP
    x = np.pad(np.asarray(pcm[:n*HOP],dtype=float),HOP)
    windows = np.lib.stride_tricks.sliding_window_view(x,3*HOP)[::HOP]
    win = hann(3*HOP,sym=False)
    hz = np.fft.rfftfreq(3*HOP,1/RATE)
    bands = np.column_stack([(hz>=a)&(hz<b) for a,b in ((80,300),(300,1500),(1500,5000))])
    bands = bands.astype(float)*(2/(len(win)*(win@win)))
    energy = np.empty((n,3))
    for i in range(0,n,512):
        ft = np.fft.rfft(windows[i:i+512]*win)
        energy[i:i+512] = np.log(np.maximum(1e-12,(np.abs(ft)**2)@bands))
    padded = np.pad(energy,((1,1),(0,0)),mode='edge')
    smooth = (padded[0:-2]+2*padded[1:-1]+padded[2:])/4
    lag = smooth[np.maximum(0,np.arange(n)-3)]
    attack = np.maximum(0,smooth-lag).mean(1)
    return np.column_stack((smooth,attack))


def catalogue_periods(pcm):
    n = len(pcm)//HOP
    hz, strength, rms = np.zeros((3,n))
    window = np.lib.stride_tricks.sliding_window_view(pcm[:n*HOP],3*HOP)[::HOP]
    lags = np.arange(29,232)
    for i in range(0,len(window),256):
        x = window[i:i+256]
        z = x - x.mean(1,keepdims=True)
        product = np.fft.irfft(abs(np.fft.rfft(z,n=1536))**2,n=1536)[:,lags]
        sums = np.pad(np.cumsum(z*z,axis=1),((0,0),(1,0)))
        norm = np.sqrt(np.maximum(0,sums[:,768-lags]*(sums[:,-1,None]-sums[:,lags])))
        corr = np.divide(product,norm,out=np.zeros_like(product),where=norm>0)
        best = np.argmax(corr,axis=1)
        rows = slice(i+1,i+len(x)+1)
        hz[rows] = RATE/lags[best]
        strength[rows] = corr[np.arange(len(x)),best]
        rms[rows] = np.sqrt(np.mean(x*x,axis=1))
    return hz,(strength>=.55)&(rms>rms.max()*10**(-50/20))


def queries():
    records={}
    for source in WAV:
        folder=FIELD/'estimated-music/refinement-final'/source/'estimated-music'
        rate,raw=wavfile.read(checked(folder/'estimate-001.wav',WAV[source]))
        assert rate == 32000 and raw.dtype == np.int16
        r=rhythm(resample_poly(raw.astype(float)/32768,2,5))
        complete=STUDY/'receiver'/(source+'-full')/'repeat-rate/periods.npz'
        with np.load(checked(complete,PERIODS[source])) as z:
            tick,hz,valid=z['native_word'],z['repeat_hz'],z['tcx_support']
        data=json.loads((folder/'report.json').read_bytes())['files'][0]
        assert data['first_native_tick']*20+data['first_slot']==tick[0]
        assert np.array_equal(np.diff(tick),np.ones(len(tick)-1)) and len(r)==len(tick)
        for name,(first,size) in EXCERPTS.items():
            mask=(tick>=first)&(tick<first+size)
            assert mask.sum()==size
            if name=='primary':
                with np.load(checked(STUDY/'forecast'/(source+'.npz'),PITCH)) as fixed:
                    freq,active=fixed['sequence'],fixed['support']
            else:
                freq,active=hz[mask],valid[mask]
            path=WORK/(source+'-'+name+'.npz')
            with path.open('xb') as f:
                np.savez_compressed(f,rhythm=r[mask],hz=freq,mask=active)
            records[source+'-'+name]=dict(file=path.name,sha256=digest(path),words=size,first_word=first,
                                          directly_supported_pitch_words=int(np.sum(active)))
    equal={}
    for name in EXCERPTS:
        with np.load(WORK/records['3205-'+name]['file']) as a,np.load(WORK/records['6140-'+name]['file']) as b:
            equal[name]={k:bool(np.array_equal(a[k],b[k])) for k in a.files}
            equal[name]['max_rhythm_error']=float(np.max(np.abs(a['rhythm']-b['rhythm'])))
    write(WORK/'queries.json',dict(protocol_sha256=PROTO,source_wavs=WAV,source_full_periods=PERIODS,
                                   independent_rf_agreement=equal,queries=records))


def prepare_blocks(q,ref):
    """Index true and all permuted queries using additive 20-word contributions."""
    qr=np.asarray(q['rhythm'],dtype=float)
    rx=np.asarray(ref['rhythm'],dtype=float)
    length=len(qr)
    valid=len(rx)-length+1
    if length%BLOCK or valid<=0 or not np.any(q['mask']):
        raise ValueError('Invalid catalogue or query length/evidence')
    centered=qr-qr.mean(0)
    scale=np.sqrt(np.sum(centered**2,axis=0))
    centered=np.divide(centered,scale,out=np.zeros_like(centered),where=scale>1e-10)
    partial=len(rx)-BLOCK+1
    # Offset reference before cumsum to avoid cancellation on near-constant log energy.
    x=rx-rx.mean(0)
    sums=np.vstack((np.zeros(4),np.cumsum(x,axis=0)))
    squares=np.vstack((np.zeros(4),np.cumsum(x*x,axis=0)))
    local=(squares[length:]-squares[:-length])-(sums[length:]-sums[:-length])**2/length
    norm=np.sqrt(np.maximum(0,local))
    inv=np.divide(.25,norm,out=np.zeros_like(norm),where=norm>1e-8)
    ref_pc=1200*np.log2(np.maximum(ref['hz'],1))
    scores=np.zeros((length//BLOCK,5,partial))
    for j in range(length//BLOCK):
        section=slice(j*BLOCK,(j+1)*BLOCK)
        for c in range(4):
            scores[j,c]=np.correlate(x[:,c],centered[section,c],mode='valid')
        for i in np.flatnonzero(q['mask'][section]):
            q_pc=1200*np.log2(q['hz'][j*BLOCK+i])
            errs=(q_pc-ref_pc[i:i+partial])/75.
            scores[j,4]+=np.exp(-.5*errs**2)*ref['mask'][i:i+partial]
    scores[:,4]/=np.sum(q['mask'])
    return scores,inv,valid


def window_scores(kernel,order):
    blocks,inv,n=kernel
    current=np.zeros((5,n))
    for position,source in enumerate(order):
        a=position*BLOCK
        current+=blocks[source,:,a:a+n]
    r=np.einsum('ci,ic->i',current[:4],inv)
    return np.column_stack((r,current[4],(r+current[4])/2))


def permutations(words,seed):
    order=np.arange(words//BLOCK)
    rng=np.random.default_rng(seed)
    out=[order]
    while len(out)<100:
        v=rng.permutation(order)
        if not np.array_equal(order,v):
            out.append(v)
    out.append(np.roll(order,5))
    return out


def features(row):
    num=row['track']
    path=STUDY/'album/audio'/f'track-{num:02d}.mp3'
    checked(path,row['sha1'],'sha1')
    if path.stat().st_size!=row['size']:
        raise ValueError('Changed input length')
    data,rate=sf.read(path,always_2d=True)
    div=gcd(rate,RATE)
    pcm=resample_poly(data.mean(1),RATE//div,rate//div)
    period,active=catalogue_periods(pcm)
    path=WORK/'features'/f'track-{num:02d}.npz'
    with path.open('xb') as f:
        np.savez_compressed(f,rhythm=rhythm(pcm),hz=period,mask=active)
    print('Prepared track',num,flush=True)
    return dict(track=num,file=path.name,sha256=digest(path),words=len(period),duration_seconds=len(data)/rate,reference_sha1=row['sha1'])


def extract():
    if not (WORK/'queries.json').is_file():
        raise ValueError('Seal IQ queries before accessing album audio')
    rows=json.loads(checked(HERE.parent/'album-search/sources.json',ROSTER).read_bytes())
    assert [v['track'] for v in rows]==list(range(1,19))
    (WORK/'features').mkdir(exist_ok=False)
    with ThreadPoolExecutor(max_workers=3) as pool:
        records=list(pool.map(features,rows))
    write(WORK/'features.json',dict(protocol_sha256=PROTO,query_sha256=digest(WORK/'queries.json'),tracks=records))


def read_npz(path,pin):
    with np.load(checked(path,pin),allow_pickle=False) as z:
        return {k:z[k] for k in z.files}


def score_track(item, q, orders):
    num,ref=item
    kernel=prepare_blocks(q,ref)
    observed=window_scores(kernel,orders[0])
    starts=observed.argmax(0)
    values=observed[starts,np.arange(3)]
    second=[]
    for c,start in enumerate(starts):
        valid=np.abs(np.arange(len(observed))-start)>200
        j=int(np.argmax(np.where(valid,observed[:,c],-np.inf)))
        second.append(dict(word=j,score=float(observed[j,c])))
    maxima=np.array([window_scores(kernel,o).max(axis=0) for o in orders[1:]])
    return num,starts,values,second,maxima


def search(q,tracks,orders):
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(score_track,q=q,orders=orders),sorted(tracks.items())))
    maxima=np.max([row[-1] for row in rows],axis=0)
    output={}
    per_track={str(num):{key:dict(start_seconds=float(.02*starts[c]),score=float(values[c])) for c,key in enumerate(COLUMNS)}
               for num,starts,values,_,_ in rows}
    for c,key in enumerate(COLUMNS):
        ranking=sorted(rows,key=lambda r:(-r[2][c],r[0]))
        num,starts,values,second,_=ranking[0]
        metric=dict(winning_track=num,start_seconds=float(.02*starts[c]),score=float(values[c]),
                    closest_disjoint_same_track=dict(start_seconds=.02*second[c]['word'],score=second[c]['score']),
                    next_track=ranking[1][0],next_track_score=float(ranking[1][2][c]))
        if len(orders)>1:
            null=maxima[:-1,c]
            metric.update(full_catalogue_null_maxima=null.tolist(),null_99th_percentile=float(np.quantile(null,.99)),
                          permutation_p=(1+int(np.sum(null>=values[c])))/(len(null)+1),
                          two_second_shift_complete_catalogue_max=float(maxima[-1,c]))
        output[key]=metric
    return dict(metrics=output,per_track=per_track,number_of_origins=sum(len(t['rhythm'])-len(q['rhythm'])+1 for t in tracks.values()))


def score():
    forecast=json.loads((WORK/'queries.json').read_bytes())
    record=json.loads((WORK/'features.json').read_bytes())
    assert record['query_sha256']==digest(WORK/'queries.json') and record['protocol_sha256']==PROTO
    tracks={v['track']:read_npz(WORK/'features'/v['file'],v['sha256']) for v in record['tracks']}
    seed=2026120391
    results={}
    for i,name in enumerate(EXCERPTS):
        info=forecast['queries']['3205-'+name]
        q=read_npz(WORK/info['file'],info['sha256'])
        results[name]=search(q,tracks,permutations(len(q['mask']),seed+i))
        print('Calculated all null and observed maxima:',name,flush=True)
    # No target track or origin is submitted to either real search. Apply the prepublished clock now.
    for name,expected in (('primary',127.2531875),('disjoint',140.2531875)):
        for v in results[name]['metrics'].values():
            v['clock_error_seconds']=float(v['start_seconds']-expected)
            v['qualifies']=bool(v['winning_track']==1 and abs(v['clock_error_seconds'])<=.30
                                and v['score']>max(v['next_track_score'],v['closest_disjoint_same_track']['score'],v['null_99th_percentile'])
                                and v['permutation_p']<=.01)
    ref=tracks[9]
    positive={k:v[1860:2360].copy() for k,v in ref.items()}
    def positive_track(item):
        num,v=item
        values=window_scores(prepare_blocks(positive,v),np.arange(25))
        i=values[:,2].argmax()
        return int(num),float(.02*i),values[i].tolist()
    with ThreadPoolExecutor(max_workers=3) as pool:
        scored=list(pool.map(positive_track,tracks.items()))
    p=max(scored,key=lambda v:v[2][2])
    success=p[0]==9 and abs(p[1]-37.2)<=.02000001 and min(p[2])>.999999
    if not success:
        raise ValueError('Fixed catalogue positive failed')
    metrics={k:v['metrics']['combined'] for k,v in results.items()}
    dt=metrics['disjoint']['start_seconds']-metrics['primary']['start_seconds']
    write(WORK/'result.json',dict(protocol_sha256=PROTO,scorer_sha256=digest(Path(__file__)),query_sha256=digest(WORK/'queries.json'),
          catalogue_sha256=digest(WORK/'features.json'),positive_control=dict(track=p[0],seconds=p[1],scores=p[2],passed=success),
          queries=results,reported_start_separation_seconds=dt,
          disjoint_location_confirmed=all(v['qualifies'] for v in metrics.values()) and abs(dt-13)<=.30))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['queries','features','score'])
    args=parser.parse_args()
    checked(HERE/'protocol.md',PROTO)
    WORK.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        {'queries':queries,'features':extract,'score':score}[args.stage]()
