"""Compute same-programme, continuous-decoder IID erasure curves and the Korean IQ score."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import subprocess

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BASE=ROOT/'work/dec02-spectrum'
WORK=BASE/'headroom-erasure'
RATE=32000
SEEDS=(2026120307,2026120308,2026120309)
PERCENTS=(0,25,50,75)
PROTO='6a6972d5d36a66f68d1387fb2d5afb1135a68c4d38a0f1bb0a2db2812b2777e9'
IQ_SCORES='9a3f43010c15c871a7c0808f154fe6d0b8c9069f09082faf75b90cd30124a584'
FORECAST='a825153cb5379948d0887ba88c341f99746576cf8c002a8896f4c3bfe6d634ce'
DECODER='e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
COHORTS={
'kss':('kss-readback-labelled','speech.192','288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d',
       'cae7937b2fc07b1fd5169afd054365e6c7820bf8f64b1a828877fd72a475cedf','85ecc3f512997a0b0ea1703482fc5ea4f7866eb419c5933f5b3050e567bb3038'),
'fleurs':('korean-readback/bandwidth-control','forced/speech.192','4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59',
          '19bcb386dbdec7903524bfb3062927fb6f13ac5f0f9cf8b5ef922c49e2c7c207','c336631b9dca8e5ff88fd595598fa4c9dac05af8a565081b748581cf4c66972a')}


def sha(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def check(path,pin):
    if sha(path)!=pin:raise ValueError(f'changed {path}')
    return path


def save(path,obj):
    with path.open('x') as f:
        json.dump(obj,f,indent=2,allow_nan=False)
        f.write('\n')


def read(path):return json.loads(path.read_bytes())


def paths(name):
    sub,p,meta,stream,pcm=COHORTS[name]
    base=BASE/sub
    return check(base/p,stream),check(base/'stock.pcm',pcm),check(base/'frozen.json',meta)


def decode(case):
    name,seed,percent=case
    path,stock,frozen=paths(name)
    binary=check(ROOT/'work/evs_gcc_independent/EVS_dec',DECODER)
    rows=np.fromfile(path,dtype='<u2').reshape(-1,266)
    if not np.all(rows[:,:2]==[0x6b21,264]) or len(rows)*1280!=stock.stat().st_size:
        raise ValueError('Unexpected input EVS stream')
    mask=np.random.default_rng([seed,list(COHORTS).index(name)]).random(len(rows))<percent/100
    dest=WORK/name/f'{seed}-{percent}'
    bits=dest.with_suffix('.192');wave=dest.with_suffix('.pcm');mp=dest.with_suffix('.mask.npy')
    with mp.open('xb') as f:np.save(f,mask,allow_pickle=False)
    frames=rows.copy()
    frames[mask,:2]=[0x6b20,0]
    keep=np.broadcast_to(~mask[:,None],rows.shape).copy()
    keep[:,:2]=True
    with bits.open('xb') as f:frames[keep].tofile(f)
    with dest.with_suffix('.log').open('xb') as log:
        subprocess.run([binary,'-q','32',bits,wave],check=True,stdout=log,stderr=subprocess.STDOUT)
    if wave.stat().st_size!=stock.stat().st_size:raise ValueError(f'noncomparable decode size {case}')
    if percent==0 and (sha(bits)!=sha(path) or sha(wave)!=sha(stock)):
        raise ValueError('zero-loss stream or stock PCM differs')
    return dict(name=name,seed=seed,percent=percent,frames=len(rows),erased=int(mask.sum()),samples=wave.stat().st_size//2,
                mask_sha256=sha(mp),g192_sha256=sha(bits),pcm_sha256=sha(wave))


def quality(reference,estimate,seed):
    np.random.seed(seed)
    return float(stoi(reference.astype(float),estimate.astype(float),RATE,extended=True))


def equivalent(scores, measured):
    x=np.array(PERCENTS,dtype=float); y=np.array(scores)
    y=np.maximum.accumulate(y[::-1])[::-1]
    if measured>=y[0]:return dict(percent=0.,bracket=[0,0])
    if measured<y[-1]:return dict(percent=None,bracket=[75,None])
    hi=next(i for i in range(1,len(y)) if y[i]<=measured)
    rel=(y[hi-1]-measured)/(y[hi-1]-y[hi])
    return dict(percent=float(x[hi-1]+rel*(x[hi]-x[hi-1])),bracket=[int(x[hi-1]),int(x[hi])])


def individual(args):
    name,ord_,identifier,begin,end,archives,inventory=args
    packet,clean,meta=paths(name)
    stock=np.memmap(clean,dtype='<i2',mode='r')[begin:end]
    seed=SEEDS[0] if identifier is None else 20261202+ord_
    heard={}
    for arm in ('source','candidate'):
        p=ROOT/inventory[arm]['path'];rate,w=wavfile.read(p,mmap=True)
        if rate!=RATE or w.dtype!=np.int16:raise ValueError('unexpected estimate PCM')
        heard[arm]=quality(stock,w[begin:end],seed)
    control={};fractions={}
    for loss in PERCENTS:
        vals=[];counts=[]
        for trial in SEEDS:
            root=WORK/name/f'{trial}-{loss}'
            w=np.memmap(root.with_suffix('.pcm'),dtype='<i2',mode='r')
            m=np.load(root.with_suffix('.mask.npy'),allow_pickle=False,mmap_mode='r')[begin//640:(end+639)//640]
            vals.append(quality(stock,w[begin:end],seed))
            counts.append(int(m.sum()))
        control[str(loss)]=vals;fractions[str(loss)]=[c/len(m) for c in counts]
    curve=[np.mean(control[str(k)]).item() for k in PERCENTS]
    arms={k:dict(estoi=v,equivalent=equivalent(curve,v),meets_mean_25=bool(v>=curve[1]),
                    meets_median_25=bool(v>=np.median(control['25'])),meets_all_25=bool(v>=max(control['25'])),
                    at_060=v>=.60) for k,v in heard.items()}
    if identifier is not None:
        old=archives[identifier]
        if any(abs(heard[k]-old[k]['estoi'])>1e-10 for k in heard):raise ValueError('Shipping or headroom eSTOI mismatch')
    return name,identifier,dict(sample_range=[begin,end],touching_words=len(m),curve_seed_scores=control,
         erased_fractions=fractions,curve_mean=curve,raw_curve_monotonic=bool(np.all(np.diff(curve)<=0)),arms=arms)


def summarize(items):
    result={}
    for k in ('source','candidate'):
        group=[r['arms'][k] for r in items]
        pct=[r['equivalent']['percent'] for r in group]
        finite=[p for p in pct if p is not None]
        ordered=sorted(np.inf if p is None else p for p in pct)
        med=np.median(ordered)
        result[k]=dict(median_estoi=float(np.median([r['estoi'] for r in group])),
                 mean25_pass=sum(r['meets_mean_25'] for r in group),median25_pass=sum(r['meets_median_25'] for r in group),
                 all25_pass=sum(r['meets_all_25'] for r in group),at_060=sum(r['at_060'] for r in group),
                 better_than_or_at_75=len(finite),above_75=pct.count(None),
                 median_equivalent=None if not np.isfinite(med) else float(med),
                 finite_range=[] if not finite else [min(finite),max(finite)],
                 bins={name:sum(lo<p<=hi for p in finite) for name,lo,hi in [('0_to_25',-1,25),('over25_to50',25,50),('over50_to75',50,75)]})
    return dict(utterances=len(items),arms=result,median_utterance_curve=np.median([r['curve_mean'] for r in items],axis=0).tolist(),
                nonmonotone_utterance_curves=sum(not r['raw_curve_monotonic'] for r in items),
                paired_candidate_minus_source=float(np.median([r['arms']['candidate']['estoi']-r['arms']['source']['estoi'] for r in items])))


def main(action,workers):
    check(HERE/'protocol.md',PROTO)
    if action=='decode':
        for name in COHORTS:(WORK/name).mkdir(parents=True,exist_ok=False)
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results=list(pool.map(decode,[(c,s,r) for c in COHORTS for s in SEEDS for r in PERCENTS]))
        save(WORK/'decodes.json',dict(protocol_sha256=PROTO,decoder_sha256=DECODER,cases=results))
        return
    decoder=read(WORK/'decodes.json')
    if len(decoder['cases'])!=24:raise ValueError('incomplete erasure grid')
    for r in decoder['cases']:
        p=WORK/r['name']/f"{r['seed']}-{r['percent']}"
        for ext,col in [('.pcm','pcm_sha256'),('.192','g192_sha256'),('.mask.npy','mask_sha256')]:
            check(p.with_suffix(ext),r[col])
    old=read(check(HERE.parent/'contextual-speech/waveform-objective/headroom/results.json',IQ_SCORES))
    wavs=read(check(BASE/'contextual-speech/waveform-objective/headroom/forecasts.json',FORECAST))['sources']
    tasks=[]
    for c in COHORTS:
        for arm in ('source','candidate'):check(ROOT/wavs[c][arm]['path'],wavs[c][arm]['sha256'])
        meta=read(paths(c)[2]);refs=old['groups'][c];frames=meta['samples']
        tasks.append((c,0,None,0,frames,{},wavs[c]))
        for i,u in enumerate(meta['utterances']):
            key=u['filename'];tasks.append((c,i,key,u['start_sample'],u['end_sample'],{key:refs[key]},wavs[c]))
    data={k:{} for k in COHORTS}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for c,key,row in pool.map(individual,tasks):
            data[c][key or 'full_programme']=row
    summary={c:summarize([r for k,r in rows.items() if k!='full_programme']) for c,rows in data.items()}
    save(WORK/'results.json',dict(protocol_sha256=PROTO,decoder_manifest_sha256=sha(WORK/'decodes.json'),scorer_sha256=sha(Path(__file__)),
                       loss_percents=PERCENTS,seeds=SEEDS,historical_scores_sha256=IQ_SCORES,summary=summary,cohorts=data))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('decode','score'))
    p.add_argument('--workers',type=int,choices=(1,2,3),default=2)
    p.add_argument('--work',type=Path,default=WORK);a=p.parse_args();WORK=a.work
    with threadpool_limits(limits=1):main(a.action,a.workers)
