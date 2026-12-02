"""Fit one absolute waveform gain per fold on the twelve registered donor tails."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
sys.path.insert(0,str(STUDY))
import data
# Several older studies import a module called train. Resolve the registered adapter explicitly.
spec=importlib.util.spec_from_file_location('registered_waveform_adapter',STUDY/'train.py')
train=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=train
spec.loader.exec_module(train)
sys.path.insert(0,str(STUDY.parent/'low-band-categorical'))
import donors as strong

PROTOCOL='23eaf19250727ffe9d62965a1e33cb89d80b4cf07eb40b53688f43720e7b720e'
TRAINING='32238245193cd4a56cd4ae2dc4103185bccfe73d4ce0d768f1157db58f1206e2'
BEGIN,END=10200,12000
WORK=data.WORK/'level-calibration'
digest,check,read,raw=data.digest,data.check,data.read,data.raw


def rms(samples):
    return float(np.sqrt(np.mean(np.square(samples,dtype=np.float64))))


@lru_cache(maxsize=1)
def receiver():
    check(HERE/'protocol.md',PROTOCOL)
    duration=read(check(STUDY.parent/'speech-donor-duration/training.json',strong.REGISTRATION))
    previous=read(check(strong.PREVIOUS/'manifest.json','79cb624920788de01a09a7cae998d05ca47665d0d4e68ada7929eff5e0880a6d'))
    study=read(check(STUDY/'training.json',TRAINING))
    registry=data.donor_registry()
    folds=[]
    for f,fit in enumerate(study['folds']):
        if fit['fold']!=f or tuple(fit['donors'])!=data.DONORS or fit['updates_per_arm']!=240:
            raise ValueError('incorrect frozen parent adapter')
        baseline,_=strong.load_weights(f,duration['folds'][f],previous)
        p=check(data.WORK/'out'/f'weights-{f}.npz',fit['weights_sha256'])
        with np.load(p,allow_pickle=False) as z:
            adapter={k:z[k] for k in ('mean','scale','waveform')}
        prior=read(check(data.WORK/'donors'/f'fold-{f}/manifest.json',fit['donor_manifest_sha256']))
        lpc=data.carrier_weights(f,registry)
        if prior['lpc_weights_sha256']!={k:raw(v) for k,v in lpc.items()}:
            raise ValueError('incorrect source-disjoint carrier estimator')
        folds.append((baseline,adapter,lpc,prior,fit))
    return registry,folds


def calibrate_donor(name,work):
    if name not in data.DONORS:
        raise ValueError('calibration restricted to registered donor speakers')
    registry,folds=receiver()
    pin=registry['sources'][name]
    stream=check(strong.SEOUL/name/'speech.192',pin['stream_sha256'])
    words=strong.direct_words(stream)
    if words.shape!=(END,33) or words[:,~strong.VISIBLE].any():
        raise ValueError('incomplete directly received donor sequence')
    with np.load(check(strong.DEST/pin['file'],pin['sha256']),allow_pickle=False) as z:
        np.testing.assert_array_equal(words[strong.CROP],z['words'])
    features=strong.acoustic_inputs(words)
    decoder=check(data.ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    with TemporaryDirectory() as tmp:
        stock=Path(tmp)/'stock.pcm'
        subprocess.run([decoder,'-q','32',stream,stock],capture_output=True,check=True)
        pcm=np.memmap(check(stock,pin['stock_pcm_sha256']),dtype='<i2',mode='r')
        if len(pcm)!=END*data.HOP:
            raise ValueError('incorrect stock timeline')
        stock_tail=pcm[BEGIN*data.HOP:].copy()
    stock_rms=rms(stock_tail)
    reports=[]
    for f,(base_model,net,lpc,prior,fit) in enumerate(folds):
        _,base=strong.predict(*features,base_model)
        frozen=registry['folds'][f]['outputs'][name]
        if raw(base[strong.CROP])!=frozen['bands_sha256']:
            raise ValueError('full source did not reproduce frozen baseline on the overlap')
        x=train.design(data.context(base),words[:,0],net['mean'],net['scale'],np.float32)
        bands,_,_=train.corrected(x,base,net['waveform'])
        carrier,eligible=data.seoul.carrier_from_iq(words,lpc)
        carrier_hash=data.causal.wave_hash(carrier)
        if carrier_hash!=prior['donors'][name]['full_carrier_sha256']:
            raise ValueError('full source ordered carrier differs from the fit registration')
        # Use the unchanged full receiver synthesis, including its exact final half-window.
        waves,_=data.published.fusion.synthesize(bands,carrier,eligible,f)
        rendered=waves['normalized'][BEGIN*data.HOP:].copy()
        del waves,carrier
        value=rms(rendered)
        if rendered.shape!=stock_tail.shape or value<=0 or stock_rms<=0 or not np.isfinite(value):
            raise ValueError('bad unscaled donor render')
        reports.append(dict(fold=f,name=name,calibration_frames=[BEGIN,END],samples=len(rendered),
             stream_sha256=pin['stream_sha256'],stock_pcm_sha256=pin['stock_pcm_sha256'],
             stock_tail_s16le_sha256=raw(stock_tail),raw_tail_f64le_sha256=raw(rendered),
             full_direct22_sha256=raw(words[:,strong.VISIBLE]),full_carrier_sha256=carrier_hash,
             tail_eligible_words=int(eligible[BEGIN:].sum()),frozen_weights_sha256=fit['weights_sha256'],
             full_baseline_bands_sha256=raw(base),full_waveform_bands_sha256=raw(bands),
             stock_rms=stock_rms,rendered_rms=value,ratio=stock_rms/value))
    data.write(work/(name+'.json'),dict(protocol_sha256=PROTOCOL,source=name,folds=reports))
    print(f'{name} verified on all four receiver folds',flush=True)
    return reports


def fit(work, workers):
    check(HERE/'protocol.md',PROTOCOL)
    if (work/'calibration.json').exists():
        raise FileExistsError(work/'calibration.json')
    work.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(calibrate_donor,name,work) for name in data.DONORS]
        reports=[future.result() for future in futures]
    training=read(check(STUDY/'training.json',TRAINING))['folds']
    folds=[]
    for f,receipt in enumerate(training):
        rows=[r[f] for r in reports]
        if any(r['name']!=n or r['fold']!=f or r['samples']!=(END-BEGIN)*data.HOP
               for n,r in zip(data.DONORS,rows,strict=True)):
            raise ValueError('incorrect equal-duration donor cohort')
        gain=float(np.exp(np.median(np.log([r['ratio'] for r in rows]))))
        folds.append(dict(fold=f,target=receipt['target'],prior_gain=receipt['gain'],gain=gain,
             gain_db=float(20*np.log10(gain)),gain_change_db=float(20*np.log10(gain/receipt['gain'])),
             weights_sha256=receipt['weights_sha256'],donors=rows))
    data.write(work/'calibration.json',dict(protocol_sha256=PROTOCOL,script_sha256=digest(Path(__file__)),
               parent_training_sha256=TRAINING,seconds_per_donor=36,folds=folds))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--workers',type=int,choices=(1,2,3,4),default=3)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        fit(args.work,args.workers)
