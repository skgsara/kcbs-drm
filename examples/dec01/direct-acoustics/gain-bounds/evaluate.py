"""Gain interval utility in an observed-pulse, causal all-pole speech waveform."""
import argparse
from dataclasses import dataclass,replace
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'

import numpy as np
from scipy.signal import lfilter,resample_poly
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
PREV=HERE.parent/'pulse-lpc-waveform/voiced'
spec=importlib.util.spec_from_file_location('voiced_factorial',PREV/'run.py')
voiced=importlib.util.module_from_spec(spec)
spec.loader.exec_module(voiced)
parent=voiced.parent
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_gains import _GAIN_TABLE

PROTO='f2fd7c676c0264b7674cc5f7640088f622994be4aed2d1228d4166f3eecb0a1f'


@dataclass
class Gains:
    bounds: object
    low: np.ndarray
    high: np.ndarray
    uniform: np.ndarray
    held: np.ndarray
    reference: np.ndarray
    layout: np.ndarray
    partial: np.ndarray


def gain_observations(words,reference):
    mask=np.broadcast_to(parent.VISIBLE,words.shape)
    bounds=joint_gain_bounds(words,mask)
    _,pitch,factor=parent.joint_gains(parent.core_field_words(words,mask),mask)
    seen=np.maximum.accumulate(np.where(np.isfinite(factor),np.arange(4),-1),axis=1)
    held=np.stack([np.take_along_axis(v,np.maximum(seen,0),axis=1) for v in (pitch,factor)],axis=-1).astype(float)
    held[...,0]=np.where(seen>=0,held[...,0],np.nan)
    held[...,1]=np.where(seen>=0,held[...,1],1)
    return Gains(bounds,np.stack((bounds.pitch_min,bounds.correction_min),axis=-1),
        np.stack((bounds.pitch_max,bounds.correction_max),axis=-1),
        np.stack((bounds.pitch_mean,bounds.correction_mean),axis=-1),held,reference,
        ((words[:,0]&0xfc)==0x58).astype(int),(bounds.visible_bits>0)&(bounds.visible_bits<6))


def donor_estimates(target,donors):
    conditioned=target.held.copy()
    pooled=target.held.copy()
    unconditional=_GAIN_TABLE.astype(float).mean(axis=0)
    for layout in (0,1):
        for sf in range(4):
            live=(target.layout==layout)&target.partial[:,sf]
            if not live.any():
                continue
            truth,keys=[],[]
            for d in donors:
                at=(d.layout==layout)&d.partial[:,sf]
                truth.append(d.reference[at,sf])
                keys.append(d.low[at,sf,0])
            truth,keys=np.concatenate(truth),np.concatenate(keys)
            pooled[live,sf]=(truth.sum(axis=0,dtype=float)+16*unconditional)/(len(truth)+16)
            # The lower pitch bound is monotonic in the visible code pattern for
            # the fixed mask of each public layout/subframe; no hidden input is used.
            target_keys=target.low[:,sf,0]
            for key in np.unique(target_keys[live]):
                train=truth[keys==key]
                use=live&(target_keys==key)
                conditioned[use,sf]=(train.sum(axis=0,dtype=float)+16*target.uniform[use,sf])/(len(train)+16)
    return conditioned,pooled


def arms(g,donors,mode,ordinal):
    conditioned,prior=donor_estimates(g,donors)
    at=g.partial[...,None]
    values=dict(hold=g.held,clipped=np.where(at,np.clip(g.held,g.low,g.high),g.held),
                midpoint=np.where(at,(g.low+g.high)/2,g.held),uniform=np.where(at,g.uniform,g.held),
                conditioned=conditioned,pooled_prior=prior)
    shuffled=conditioned.copy()
    for sf in range(4):
        for octet in np.unique(mode[g.partial[:,sf]]):
            for count in np.unique(g.bounds.visible_bits[g.partial[:,sf] & (mode==octet),sf]):
                positions=np.flatnonzero((mode==octet)&(g.bounds.visible_bits[:,sf]==count))
                cycle=np.random.default_rng([20261202,443,30,ordinal,int(octet),sf,int(count)]).permutation(positions)
                shuffled[cycle,sf]=conditioned[np.roll(cycle,1),sf]
    values['shuffled']=shuffled
    for name,component in (('conditioned_pitch_only',0),('conditioned_correction_only',1)):
        mixed=g.held.copy()
        mixed[...,component]=conditioned[...,component]
        values[name]=mixed
    return values


def gain_errors(g,values):
    out={}
    for bits in (1,4):
        use=g.bounds.visible_bits==bits
        truth=g.reference[use]
        assert np.isfinite(truth).all() and len(truth)
        out[str(bits)] = dict(subframes=int(use.sum()),
            pitch_hold_outside=float(np.mean((g.held[use,0]<g.low[use,0])|(g.held[use,0]>g.high[use,0]))),
            correction_hold_outside=float(np.mean((g.held[use,1]<g.low[use,1])|(g.held[use,1]>g.high[use,1]))),
            errors={name:dict(pitch_mae=float(np.abs(v[use,0]-truth[:,0]).mean()),
                correction_mae_db=float(np.abs(20*np.log10(v[use,1]/truth[:,1])).mean())) for name,v in values.items()})
    return out


def prepare_path(words):
    mask=np.broadcast_to(parent.VISIBLE,words.shape)
    eq=parent.core_field_words(words,mask)
    carrier,fb=parent.adaptive.observed_inputs(eq,mask)
    full,tracks=parent.fixed_codebook_pulses(eq,mask)
    partial,_=voiced.partial_fixed_codebook_pulses(eq,mask)
    lo,hi,_=voiced.voiced_pitch_bounds(words,mask)
    use=(~np.isfinite(fb.lag)&np.isfinite(lo)&(hi-lo<=16)&(fb.selector>=0)&(fb.gain_source>=0)&carrier.eligible[:,None])
    fb=replace(fb,lag=np.where(use,(lo+hi)/2,fb.lag),enabled=fb.enabled|use)
    _,energy=parent.scaled_innovation_energy(eq,mask)
    energy_scale=np.power(10.,np.nan_to_num(energy.astype(float))[:,None]/20.)
    pulse_rms=np.sqrt((full.astype(float)**2).mean(axis=-1))
    fraction=np.sqrt(tracks.mean(axis=-1))
    def excitation(gain):
        scale=np.divide((gain[...,1]*energy_scale)*fraction,pulse_rms,out=np.zeros_like(pulse_rms),where=pulse_rms>0)
        marked=parent.adaptive.previous.Carrier((partial*scale[...,None]).reshape(-1,256),carrier.eligible,words[:,0])
        return parent.adaptive.resynthesize(marked,replace(fb,gain=gain[...,0])).pulses.reshape(-1,4,64)
    return excitation,fb.enabled


def run(work,output):
    assert parent.file_hash(HERE/'protocol.md')==PROTO
    original=json.loads((PREV/'result.json').read_bytes())
    stock=json.loads((HERE/'stock.json').read_bytes())
    refs=json.loads((HERE.parent/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    cache=ROOT/'work/dec01-iq/issue4-acelp/run1'
    trace=ROOT/'work/dec01-iq/speech-endpoint-control'
    sources=[parent.prepare(f,i,cache,trace) for i,f in enumerate(refs)]
    inputs=[parent.direct_words(cache/s.name/'speech.192') for s in sources]
    gains=[]
    for s,words in zip(sources,inputs,strict=True):
        with np.load(work/f'{s.name}.npz',allow_pickle=False) as data:
            reference=np.stack((data['pitch'],data['correction']),axis=-1)
        import hashlib
        assert hashlib.sha256(reference.astype('<f4').tobytes()).hexdigest()==stock['controls'][s.name]['stock_gain_sha256']
        gains.append(gain_observations(words,reference))
    records=[]
    with TemporaryDirectory() as tmp:
        render=parent.native_render(Path(tmp))
        for i,(s,words,g) in enumerate(zip(sources,inputs,gains,strict=True)):
            variants=arms(g,[o for j,o in enumerate(gains) if j!=i],s.mode,i)
            excitation,feedback=prepare_path(words)
            predicted=parent.predict([x for x in sources if x is not s],s.features)
            coeffs={}
            for tag,chosen in (('predicted',predicted),('oracle',s.filters)):
                a=np.zeros((len(words),4,17))
                a[...,0]=1
                a[s.slots]=chosen
                coeffs[tag]=a
            vo=g.layout==1
            centers=np.flatnonzero(vo[:-2]&vo[1:-1]&vo[2:])+1
            c,p,a=voiced.autocorrelation(s.pcm,centers)
            strength=c[np.arange(len(p)),p]
            active=a&(strength>=.6)
            centers,strength,p=centers[active],strength[active],p[active]
            metrics={}
            for label,v in variants.items():
                drive=excitation(v)
                for tag,lpc in coeffs.items():
                    if tag=='oracle' and label not in ('hold','conditioned'):
                        continue
                    wave=resample_poly(lfilter([1.],[1.,-.68],render(drive,lpc)),5,2)
                    assert np.isfinite(wave).all() and wave.shape==s.pcm.shape
                    np.random.seed(20261202+i)
                    score=float(stoi(s.pcm.astype(float),wave,32000,extended=True))
                    metrics[tag+'_'+label]=dict(estoi=score,wave_sha256=parent.wave_hash(wave),
                        excitation_sha256=parent.wave_hash(drive),**voiced.pitch_metrics(wave,centers,strength,p))
                    if label=='hold':
                        ref=original['folds'][i]['arms'][tag+'_both']
                        assert parent.wave_hash(wave)==ref['wave_sha256'] and abs(score-ref['estoi'])<1.e-10
            records.append(dict(target=s.name,stock_pcm_sha256=s.hashes['stock_pcm_sha256'],
                errors=gain_errors(g,variants),partial_feedback_subframes=int((g.partial&feedback).sum()),arms=metrics))
            print(s.name,{k:round(x['estoi'],4) for k,x in metrics.items()},flush=True)
    scores={k:np.array([r['arms'][k]['estoi'] for r in records]) for k in records[0]['arms']}
    outcome=scores['predicted_conditioned']
    differences={k:outcome-scores['predicted_'+k] for k in ('hold','pooled_prior','shuffled')}
    passed=all(np.median(d)>=.02 and d.min()>0 for d in differences.values())
    files=(Path(__file__),HERE/'protocol.md',HERE/'stock.json',PREV/'run.py',PREV/'result.json',ROOT/'scripts/evs_direct_gain_bounds.py')
    result=dict(folds=records,median_estoi={k:float(np.median(s)) for k,s in scores.items()},
        median_paired_gain_of_conditioned={k:float(np.median(d)) for k,d in differences.items()},
        material_waveform_gain=bool(passed),radio_eligible=bool(passed and np.median(outcome)>=.60 and outcome[0]>=.60),
        hashes={str(p.relative_to(ROOT)):parent.file_hash(p) for p in files})
    with output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stock_cache',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        run(a.stock_cache,a.output)
