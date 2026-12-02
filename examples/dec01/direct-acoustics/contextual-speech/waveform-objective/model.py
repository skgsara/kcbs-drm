"""Fit source-disjoint gain predictors through true waveform eSTOI; render released speech only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
from scipy import linalg
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from equalize import (AC, CUTS, FIELD, HERE, HOP, PROTO, RATE, ROOT, WORK, align, backward,
                      checked, deliver, digest, estoi, extended_knots, filtered, local_features,
                      render_block, save)

BASE=FIELD/'contextual-speech'
REGISTRY='bc21ed4caa58eaab68f0f378ea6a8865c8eb27e7ab1994441f05a8776a802ee8'
DONOR_FEATURES='e758b4893eeab457f8718cb1d4e37f846327630d81a94251902a5e801c0a6a1a'
ALL_FEATURES='960217b79c93c01db96cc0e67afe92c7e2aba533e80380bfa4b81459ca3e9afe'
PREVIOUS='06a3f8e239adf1bd96f40ae7f423b3f7ea6c6279146fda195c7521f1a0c10506'
BLOCK=80
SEED=2026120298
FIT_START,FIT_END,CAL_START,CAL_END=200,1800,2200,2520
DOSES=(0,.25,.50,.75,1.)
TARGETS=('kss','fleurs','nov28','s05','s10','s15','s20','s25','s30','s35','s40')


def read(path):
    return json.loads(path.read_bytes())


def states(name,record):
    x=np.load(checked(BASE/'features'/(name+'.npy'),record['features_sha256']),allow_pickle=False)
    if x.shape!=(record['states'],256) or len(x)!=record['samples']//HOP-1 or not np.isfinite(x).all():
        raise ValueError('feature/audio mismatch '+name)
    return align(x,record['samples']//HOP)


def preprocess(donors):
    spectra=np.concatenate([v[2][FIT_START:FIT_END] for v in donors.values()])
    hidden=np.concatenate([v[3][FIT_START:FIT_END] for v in donors.values()])
    mean=spectra.mean(axis=0);scale=np.maximum(.10,spectra.std(axis=0))
    hmean=hidden.mean(axis=0);hscale=np.maximum(.05,hidden.std(axis=0))
    norm=(hidden-hmean)/hscale
    vals,vecs=linalg.eigh(norm.T@norm/len(hidden),subset_by_index=[224,255])
    order=np.argsort(vals)[::-1]
    basis=vecs[:,order]
    # Sign is conventional; anchor axes for independently reproducible parameters.
    basis*=np.sign(basis[np.argmax(abs(basis),axis=0),np.arange(32)])
    basis/=np.sqrt(np.maximum(.05,vals[order]))
    return dict(mean=mean,scale=scale,hmean=hmean,hscale=hscale,basis=basis)


def design(local, hidden, params, shifted=False):
    ls=np.clip((local-params['mean'])/params['scale'],-4,4)
    hs=np.clip(((hidden-params['hmean'])/params['hscale'])@params['basis'],-4,4)
    if shifted: hs=np.roll(hs,100,axis=0)
    # Intercept placed after local columns so that :25 is exactly the separate local design.
    return np.column_stack((ls,np.ones(len(ls)),hs))


@dataclass
class Sample:
    speaker: str
    pcm: np.ndarray
    bands: np.ndarray
    z: np.ndarray
    metric: object


def donor_data():
    registry=read(checked(FIELD/'spectrum-trajectory/donors/manifest.json',REGISTRY))['sources']
    observed=read(checked(BASE/'donor-features.json',DONOR_FEATURES))['sources']
    if len(registry)!=16 or set(observed)!={'donor-'+n for n in registry}:
        raise ValueError('incorrect donor cohort')
    donors={}
    for name in sorted(registry):
        row=registry[name]; info=observed['donor-'+name]
        if row['waveform']['sha256']!=info['wav_sha256'] or info['samples']!=52*RATE:
            raise ValueError('changed input on '+name)
        path=checked(ROOT/row['waveform']['path'],info['wav_sha256'])
        rate,pcm=wavfile.read(path,mmap=True)
        truth=np.memmap(checked(ROOT/row['stock']['path'],row['stock']['sha256']),dtype='<i2',mode='r')
        if rate!=RATE or pcm.dtype!=np.int16 or pcm.shape!=(120*RATE,) or truth.shape!=pcm.shape:
            raise ValueError('changed training clock')
        x=pcm[:info['samples']]
        donors[name]=(x,truth[:len(x)],local_features(x),states('donor-'+name,info))
    params=preprocess(donors)
    train=[]; calibration=[];counts={}
    for person,(name,(pcm,stock,ls,hid)) in enumerate(donors.items()):
        z=design(ls,hid,params); bands=filtered(pcm)
        counts[name]={}
        for dest,first,last,delta,label in [(train,FIT_START,FIT_END,0,'fit'),(calibration,CAL_START,CAL_END,50,'calibration')]:
            count=0
            for block,start in enumerate(range(first,last,BLOCK)):
                end=start+BLOCK
                sl=slice(start*HOP,end*HOP)
                metric=estoi.Estoi(stock[sl],SEED+100*person+delta+block)
                if metric.usable:
                    dest.append(Sample(name,pcm[sl],bands[sl],extended_knots(z,start,end),metric))
                    count+=1
            counts[name][label]=count
    if len({b.speaker for b in train})!=16 or len({b.speaker for b in calibration})!=16:
        raise ValueError('training/calibration speaker missing')
    return train,calibration,params,counts


def objective(block, weights):
    z=block.z[:,:len(weights)]
    raw,cache=render_block(block.pcm,block.bands,z,weights,1.)
    value,deriv=block.metric.score_gradient(np.clip(raw,-32768,32767))
    gradient=backward(cache,-deriv*((raw>=-32768)&(raw<=32767)),z,weights,1.)
    state=cache[0][1:-1]
    log_gain=np.log(2)*state
    penalty=.01*np.mean(log_gain**2)
    gradient+=z[1:-1].T@(.02/ log_gain.size * log_gain*(1-state**2)*np.log(2))
    return gradient,value,float(penalty)


def score_wave(metric,pcm):
    if not metric.usable: return 1e-5
    _,_,segments=metric.analyze(estoi.resample(pcm.astype(float)))
    row,_=estoi.normalize(segments,metric.row_noise,2)
    unit,_=estoi.normalize(row,metric.col_noise,1)
    return float(np.sum(metric.target*unit)/(len(unit)*estoi.N))


def calibration_score(sample,w):
    values=[]
    z=sample.z[:,:len(w)]
    for dose in DOSES:
        r,_=render_block(sample.pcm,sample.bands,z,w,dose)
        values.append(score_wave(sample.metric,deliver(r)))
    return sample.speaker,values


def optimize(train, calibration, width, workers):
    w=np.zeros((width,len(CUTS)))
    first=np.zeros_like(w); second=np.zeros_like(w);steps=0
    epochs=[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for epoch in range(3):
            order=np.random.default_rng(SEED+epoch).permutation(len(train))
            total=penalty=0.
            for begin in range(0,len(order),8):
                selected=[train[i] for i in order[begin:begin+8]]
                values=list(pool.map(lambda b:objective(b,w),selected))
                gradient=np.mean([a for a,s,p in values],axis=0)
                total+=sum(s for a,s,p in values);penalty+=sum(p for a,s,p in values)
                steps+=1;first=.9*first+.1*gradient;second=.999*second+.001*gradient**2
                w-=.012*(first/(1-.9**steps))/(np.sqrt(second/(1-.999**steps))+1e-8)
                if not np.isfinite(w).all():raise ValueError('failed optimizer')
            epochs.append(dict(pass_number=epoch+1,online_estoi=total/len(train),mean_penalty=penalty/len(train)))
            print('Finished training pass',epoch+1,'width',width,'mean eSTOI',round(total/len(train),5),flush=True)
        speaker={}
        for name,vals in pool.map(lambda b:calibration_score(b,w),calibration):
            speaker.setdefault(name,[]).append(vals)
    means={k:np.mean(v,axis=0) for k,v in speaker.items()}
    quality=np.mean(list(means.values()),axis=0)
    strength=DOSES[int(quality.argmax())]
    return w,strength,dict(epochs=epochs,optimizer_steps=steps,calibration_strengths=list(DOSES),
            mean_speaker_estoi=quality.tolist(),speaker_estoi={k:v.tolist() for k,v in means.items()},
            selected_strength=strength,weight_l2=float(np.linalg.norm(w)))


def fit(workers):
    gradient=read(HERE/'gradient.json')
    if gradient['implementation_sha256']!=digest(HERE/'equalize.py') or gradient['protocol_sha256']!=PROTO:
        raise ValueError('missing synthesis and metric verification')
    train,calibration,params,counts=donor_data()
    report={}
    for arm,width in [('local',25),('contextual',57)]:
        w,dose,scores=optimize(train,calibration,width,workers)
        params[arm+'_weights']=w;params[arm+'_strength']=dose
        report[arm]=scores
    model=WORK/'weights.npz'
    with model.open('xb') as f:np.savez_compressed(f,**params)
    save(WORK/'fit.json',dict(protocol_sha256=PROTO,weights_sha256=digest(model),donor_registry_sha256=REGISTRY,
            donor_feature_manifest_sha256=DONOR_FEATURES,model_code_sha256=digest(Path(__file__)),
            eq_code_sha256=digest(HERE/'equalize.py'),gradient_sha256=digest(HERE/'gradient.json'),
            fit_calibration_usable_blocks=counts,fit=report))


def waveform_case(name,wav_file,info,params,folder):
    source=wav_file['sha256']
    if source!=info['wav_sha256'] or wav_file['samples']!=info['samples']:
        raise ValueError('registered PCM and acoustic states disagree')
    path=checked(ROOT/wav_file['path'],source)
    rate,pcm=wavfile.read(path,mmap=True)
    if rate!=RATE or pcm.dtype!=np.int16 or len(pcm)!=info['samples']:
        raise ValueError('wrong held-out waveform format')
    n=len(pcm)//HOP
    local=local_features(pcm);hidden=states(name,info)
    designs={'contextual':design(local,hidden,params),'shifted':design(local,hidden,params,True)}
    designs['local']=designs['contextual'][:,:25]
    bands=filtered(pcm)
    source_row=dict(**wav_file,rail_samples=int(np.count_nonzero((pcm==-32768)|(pcm==32767))))
    records={'source':source_row}
    folder.mkdir(parents=True,exist_ok=True)
    zeros=~np.any(pcm.reshape(-1,HOP)!=0,axis=1)
    for arm in ('local','contextual','shifted'):
        model='local' if arm=='local' else 'contextual'
        z,w,dose=designs[arm],params[model+'_weights'],float(params[model+'_strength'])
        result=np.empty_like(pcm);count=0;peak=0.
        for start in range(0,n,256):
            stop=min(n,start+256);sl=slice(start*HOP,stop*HOP)
            y,_=render_block(pcm[sl],bands[sl],extended_knots(z,start,stop),w,dose)
            count+=int(np.count_nonzero((np.rint(y)>32767)|(np.rint(y)< -32768)))
            peak=max(peak,float(np.max(np.abs(y))))
            result[sl]=deliver(y)
        if np.any(result.reshape(-1,HOP)[zeros]) or (not dose and not np.array_equal(result,pcm)):
            raise ValueError('source silence or identity changed')
        wav=folder/(arm+'.wav')
        with wav.open('xb') as f:wavfile.write(f,RATE,result)
        records[arm]=dict(path=str(wav.relative_to(ROOT)),sha256=digest(wav),samples=len(result),
            raw_peak_pcm_units=peak,clipped=count,rail_samples=int(np.count_nonzero((result==-32768)|(result==32767))),
            preserved_zero_words=int(zeros.sum()),strength=dose)
    return records


def forecast():
    fit_record=read(WORK/'fit.json')
    if fit_record['protocol_sha256']!=PROTO or fit_record['model_code_sha256']!=digest(Path(__file__)):
        raise ValueError('different fit implementation')
    with np.load(checked(WORK/'weights.npz',fit_record['weights_sha256']),allow_pickle=False) as z:
        params={k:z[k] for k in z.files}
    feature_record=read(checked(BASE/'features.json',ALL_FEATURES))
    prior=read(checked(BASE/'forecasts.json',PREVIOUS))
    if set(prior['sources'])!=set(TARGETS):raise ValueError('different held-out cohort')
    results={}
    for name in TARGETS:
        results[name]=waveform_case(name,prior['sources'][name]['source'],feature_record['sources'][name],params,WORK/'out'/name)
        print('Sealed',name,flush=True)
    save(WORK/'forecasts.json',dict(protocol_sha256=PROTO,fit_sha256=digest(WORK/'fit.json'),
         input_waveform_manifest_sha256=PREVIOUS,input_features_manifest_sha256=ALL_FEATURES,
         weights_sha256=fit_record['weights_sha256'],implementation_sha256=digest(Path(__file__)),sources=results))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=('fit','forecast'))
    p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    checked(HERE/'protocol.md',PROTO)
    WORK.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        if a.stage=='fit':fit(a.workers)
        else:forecast()
