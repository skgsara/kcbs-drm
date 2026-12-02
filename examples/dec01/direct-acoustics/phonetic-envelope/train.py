"""Train aligned- and shuffled-phone acoustic corrections and freeze all test spectra."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.linalg import solve
from threadpoolctl import threadpool_limits

import phones as p

b=p.prior
CUT=slice(5,19)
ORIGINAL=b.SPECTRUM/'low-band-categorical/donors'
ORIGINAL_SHA='16ab30092b2a51885ef4d94a176cc4ad9ae8d51f8fddecc522c922474c453c60'


def features(bands, prob, positions):
    idx=np.clip(positions[:,None]+np.array([-2,0,2]),0,len(bands)-1)
    amp=np.column_stack((bands[:,5:12].mean(axis=1),bands[:,12:19].mean(axis=1))).astype(float)/10
    joint=prob[positions,:,None]*amp[positions,None,:]
    return np.column_stack((bands[idx].reshape(-1,96),prob[idx].reshape(-1,42),joint.reshape(-1,28))).astype(np.float32)


def acoustic_fit(x,y):
    count=sum(len(a) for a in x); d=x[0].shape[1]
    mean=sum(a.sum(axis=0,dtype=float) for a in x)/count
    var=sum(np.sum(np.square(a.astype(float)-mean),axis=0) for a in x)/count
    scale=np.maximum(np.sqrt(var),.1)
    xy=np.zeros((d+1,14)); gram=np.zeros((d+1,d+1))
    for mat,target in zip(x,y,strict=True):
        z=np.column_stack((np.ones(len(mat)),(mat.astype(float)-mean)/scale)); target=target.astype(float)
        gram+=z.T@z/count; xy+=z.T@target/count
        for lag,weight in ((2,1.),(5,.5)):
            num=count-lag*len(x); diff=z[lag:]-z[:-lag]; dy=target[lag:]-target[:-lag]
            gram+=weight*(diff.T@diff)/num; xy+=weight*(diff.T@dy)/num
    gram.flat[::len(gram)+1]+=.03;gram[0,0]-=.03
    coeff=solve(gram,xy,assume_a='pos'); return mean,scale,coeff


def correction(strong,x,parameters):
    mean,scale,coeff=parameters
    diff=(x.astype(float)-mean)/scale@coeff[1:]+coeff[0]
    bands=strong.copy();bands[:,CUT]=strong[:,CUT].astype(float)+.5*np.clip(diff,-1,1)
    return bands


def iq_module():
    spec=importlib.util.spec_from_file_location('phone_open_input',p.ACOUSTICS/'speech-bound-features/inputs.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


def held_physical(inputs,name,n):
    if name in inputs.HELD_SEOUL:
        _,words=inputs.read_seoul_iq(name)
        # A center up to N−1 can need 4 later words for the compound context.
        sub=words[:n+4]; physical=b.physical_features(sub,np.broadcast_to(b.VISIBLE,sub.shape))
    else:
        physical=inputs.source_input(name)['physical']
    return p.direct_design(physical,np.arange(n))


def run(work,fold):
    b.check(p.HERE/'protocol.md',p.PINS)
    phone_dir=work/'phones';manifest=b.load_json(phone_dir/'manifest.json')
    if manifest['protocol_sha256']!=p.PINS or tuple(manifest['donors'])!=p.DONORS:
        raise ValueError('phonetic cohort differs')
    clean=b.load_json(b.check(ORIGINAL/'manifest.json',ORIGINAL_SHA))
    old=b.load_json(b.check(b.PREVIOUS/'manifest.json',clean['original_ridge_registry_sha256']))
    duration=b.load_json(b.check(p.ACOUSTICS/'speech-donor-duration/training.json',b.REGISTRATION))
    info=duration['folds'][fold]; weights,_=b.load_weights(fold,info,old)
    x={arm:[] for arm in p.ARMS}; y=[]
    for j,name in enumerate(p.DONORS):
        meta=manifest['donors'][name]
        if meta['weights_fold']!=j%3:
            raise ValueError('phonetic predictor used its own source')
        pin=clean['sources'][name]
        with np.load(b.check(ORIGINAL/pin['file'],pin['sha256']),allow_pickle=False) as donor:
            truth=donor['mel'][:,CUT]; coords=donor['coords']
        np.testing.assert_array_equal(coords,p.CLOCK)
        words=b.direct_words(b.check(b.SEOUL/name/'speech.192',pin['stream_sha256']))
        # Real 5-frame context around the two extra strong rows on either side.
        _,extended=b.predict(*b.acoustic_inputs(words[2993:11007]),weights)
        strong=extended[5:-5]
        earlier=clean['folds'][fold]['outputs'][name]
        anchor=np.load(b.check(ORIGINAL/earlier['file'],earlier['sha256']),allow_pickle=False)
        np.testing.assert_array_equal(strong[2:-2],anchor)
        with np.load(b.check(phone_dir/(name+'.npz'),meta['posteriors_sha256']),allow_pickle=False) as posterior:
            for arm in p.ARMS:
                x[arm].append(features(strong,posterior[arm],np.arange(2,len(strong)-2)))
        y.append(truth.astype(float)-anchor[:,CUT])
    fits={arm:acoustic_fit(x.pop(arm),y) for arm in p.ARMS}
    directory=work/'out';directory.mkdir(parents=True,exist_ok=True)
    fitfile=directory/f'weights-{fold}.npz'; arrays={f'{a}_{k}':v for a,params in fits.items()
                                                     for k,v in zip(('mean','scale','coeff'),params,strict=True)}
    b.save(fitfile,lambda f:np.savez_compressed(f,**arrays))
    heads=[]
    for i in range(3):
        path=b.check(phone_dir/f'fold-{i}.npz',manifest['weight_sha256'][i]);
        with np.load(path,allow_pickle=False) as h: heads.append({k:h[k] for k in h.files})
    inputs=iq_module(); predictions={}
    for name,pin in info['predictions'].items():
        if name in p.DONORS: raise ValueError('test source entered fitting')
        path=b.check(b.DURATION/'out'/(name+'.npz'),pin['sha256'])
        with np.load(path,allow_pickle=False) as z: strong=z['candidate']
        design=held_physical(inputs,name,len(strong)); inference=[p.posterior(design,h) for h in heads]
        arms={}
        for arm in p.ARMS:
            prob=np.mean([a[arm] for a in inference],axis=0,dtype=np.float64).astype(np.float32)
            arms[arm]=correction(strong,features(strong,prob,np.arange(len(strong))),fits[arm])
        out=directory/(name+'.npz'); b.save(out,lambda f:np.savez_compressed(f,strong=strong,**arms))
        predictions[name]=dict(sha256=b.digest(out),frames=len(strong),prior_sha256=pin['sha256'])
    p.write_json(directory/f'fold-{fold}.json',dict(fold=fold,target=info['target'],donors=p.DONORS,protocol_sha256=p.PINS,
                 trainer_sha256=b.digest(Path(__file__)),phonetic_model_manifest_sha256=b.digest(phone_dir/'manifest.json'),
                 frozen_duration_model_sha256=info['continued_weights_sha256'],weights_sha256=b.digest(fitfile),
                 predictions=predictions))
    print(f'fold {fold} frozen',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,default=p.WORK)
    parser.add_argument('--fold',type=int,choices=range(4),required=True)
    args=parser.parse_args()
    with threadpool_limits(limits=1):run(args.work.resolve(),args.fold)
