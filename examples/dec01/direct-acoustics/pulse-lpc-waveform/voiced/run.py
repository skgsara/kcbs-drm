"""Factorial test of received pulse samples and bounded acoustic pitch delays."""
import argparse
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'

import numpy as np
from scipy.signal import lfilter, resample_poly
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
ROOT = PARENT.parents[3]
spec = importlib.util.spec_from_file_location('causal_pulse_waveform',PARENT/'evaluate.py')
parent = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = parent
spec.loader.exec_module(parent)
from evs_voiced_pitch_bounds import voiced_pitch_bounds
from evs_direct_partial_pulses import partial_fixed_codebook_pulses

PROTOCOL = 'b047a1d7d73c752d30f9034563b2615dab5382fb227257e650afded1bce905bb'
LAGS = np.arange(32,233)


def autocorrelation(wave,centers):
    core = resample_poly(wave.astype(np.float64),2,5)
    x = core[(centers[:,None]-1)*256+np.arange(768)]
    x -= x.mean(axis=1,keepdims=True)
    energy = np.pad(np.cumsum(x*x,axis=1),((0,0),(1,0)))
    autocov = np.fft.irfft(np.abs(np.fft.rfft(x,n=1536,axis=1))**2,n=1536,axis=1)
    denom = np.sqrt(energy[:,768-LAGS]*np.maximum(energy[:,-1:]-energy[:,LAGS],0))
    corr = np.divide(autocov[:,LAGS],denom,out=np.zeros_like(denom),where=denom>0)
    peaks = np.zeros_like(corr,bool)
    peaks[:,1:-1] = (corr[:,1:-1] > corr[:,:-2]) & (corr[:,1:-1] >= corr[:,2:])
    best = np.where(peaks,corr,-np.inf).max(axis=1)
    chosen = peaks & (corr >= .9*best[:,None])
    peak = np.where(chosen.any(axis=1),chosen.argmax(axis=1),corr.argmax(axis=1))
    return corr,peak,energy[:,-1]>0


def pitch_metrics(wave, centers, ref_corr, ref_peak):
    corr,peak,active = autocorrelation(wave,centers)
    row = np.arange(len(centers))
    cents = 1200*np.abs(np.log2(LAGS[peak]/LAGS[ref_peak]))
    return dict(periodic_reference_windows=len(row),within_100_cents=float(np.mean(active & (cents<=100))),
                mean_abs_reference_lag_correlation_error=float(np.abs(corr[row,ref_peak]-ref_corr).mean()))


def synth_inputs(source,words,ordinal):
    mode = words[:,0]
    mask = np.broadcast_to(parent.VISIBLE,words.shape)
    equivalent = parent.core_field_words(words,mask)
    carrier,feedback = parent.adaptive.observed_inputs(equivalent,mask)
    full,tracks = parent.fixed_codebook_pulses(equivalent,mask)
    partial,sample_mask = partial_fixed_codebook_pulses(equivalent,mask)
    track_mask = np.tile(tracks,(1,1,16))
    assert np.all(sample_mask[track_mask])
    np.testing.assert_array_equal(full[track_mask],partial[track_mask])
    assert not np.any(partial[~sample_mask])
    _,energy = parent.scaled_innovation_energy(equivalent,mask)
    _,_,factor = parent.joint_gains(equivalent,mask)
    seen = np.maximum.accumulate(np.where(np.isfinite(factor),np.arange(4),-1),axis=1)
    held = np.take_along_axis(factor,np.maximum(seen,0),axis=1)
    amplitude = np.where(seen>=0,held,1.)*np.power(10.,np.nan_to_num(energy.astype(float))[:,None]/20.)
    lo,hi,change = voiced_pitch_bounds(words,mask)
    midpoint = (lo+hi)/2
    exact = np.isfinite(change[:,1:])
    np.testing.assert_array_equal(np.diff(midpoint,axis=1)[exact],change[:,1:][exact])
    enabled = (~np.isfinite(feedback.lag) & np.isfinite(midpoint) & (hi-lo<=16) &
               (feedback.selector>=0) & (feedback.gain_source>=0) & carrier.eligible[:,None])
    bounded = replace(feedback,lag=np.where(enabled,midpoint,feedback.lag),enabled=feedback.enabled|enabled)
    shuffled_lag = bounded.lag.copy()
    for sub in range(4):
        for octet in np.unique(mode[enabled[:,sub]]):
            at = np.flatnonzero(enabled[:,sub] & (mode == octet))
            cycle = np.random.default_rng([20261202,443,21,ordinal,int(octet),sub]).permutation(at)
            shuffled_lag[cycle,sub] = bounded.lag[np.roll(cycle,1),sub]
    wrong_pitch = replace(bounded,lag=shuffled_lag)
    order = np.arange(len(words))
    slots = source.slots
    order[slots] = slots[parent.permutations(mode[slots],ordinal,14)]
    def excitation(raw,fb,selection):
        rms = np.sqrt((full[selection].astype(float)**2).mean(axis=-1))
        gain = np.divide(amplitude*np.sqrt(tracks[selection].mean(axis=-1)),rms,
                         out=np.zeros_like(rms),where=rms>0)
        marked = parent.adaptive.previous.Carrier((raw[selection]*gain[...,None]).reshape(-1,256),carrier.eligible,mode)
        return parent.adaptive.resynthesize(marked,fb).pulses.reshape(-1,4,64)
    aligned = np.arange(len(words))
    exc = dict(old=excitation(full,feedback,aligned),extra=excitation(partial,feedback,aligned),
               bounded=excitation(full,bounded,aligned),both=excitation(partial,bounded,aligned),
               pulse_shuffle=excitation(partial,bounded,order),pitch_shuffle=excitation(partial,wrong_pitch,aligned))
    np.testing.assert_array_equal(exc['old'],source.excitation)
    additional = sample_mask & ~track_mask
    nonzero = additional & (partial != 0)
    counts = dict(additional_observed_samples=int(additional.sum()),additional_nonzero_samples=int(nonzero.sum()),
                  frames_with_added_nonzero=int(nonzero.any(axis=(1,2)).sum()),old_feedback=int(feedback.enabled.sum()),
                  extra_bounded_feedback=int(enabled.sum()),extra_delay_by_subframe=enabled.sum(axis=0).tolist(),
                  exact_changes_checked=int(exact.sum()),changed_shuffled_midpoints=int((enabled & (bounded.lag!=shuffled_lag)).sum()))
    return exc,counts


def check(output,cache,trace_cache):
    assert parent.file_hash(HERE/'protocol.md') == PROTOCOL
    orig = json.loads((PARENT/'result.json').read_bytes())
    refs = json.loads((PARENT.parent/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    sources = [parent.prepare(f,i,cache,trace_cache) for i,f in enumerate(refs)]
    rows = []
    with TemporaryDirectory() as tmp:
        render = parent.native_render(Path(tmp))
        for i,(source,original) in enumerate(zip(sources,orig['folds'],strict=True)):
            words = parent.direct_words(cache/source.name/'speech.192')
            exc,counts = synth_inputs(source,words,i)
            pupil = parent.predict([other for other in sources if other is not source],source.features)
            order = parent.permutations(source.mode[source.slots],i,13)
            filters = {}
            for name,known in (('predicted',pupil),('oracle',source.filters),('flat',None),
                               ('predicted_shuffled',pupil[order]),('oracle_shuffled',source.filters[order])):
                a = np.zeros((len(words),4,17))
                a[...,0] = 1
                if known is not None:
                    a[source.slots] = known
                filters[name] = a
            voiced = (source.mode & 0xfc) == 0x58
            centers = np.flatnonzero(voiced[:-2] & voiced[1:-1] & voiced[2:])+1
            corrs,peaks,active = autocorrelation(source.pcm,centers)
            strength = corrs[np.arange(len(centers)),peaks]
            accepted = active & (strength>=.60)
            counts.update(voiced_frames=int(voiced.sum()),three_voiced_centers=len(centers),
                          reference_periodic_centers=int(accepted.sum()))
            assert accepted.any()
            centers,strength,peaks = centers[accepted],strength[accepted],peaks[accepted]
            arms = [(f'{acoustic}_{signal}',acoustic,signal) for acoustic in ('predicted','oracle')
                    for signal in ('old','extra','bounded','both')]
            arms += [('flat_both','flat','both'),('predicted_lpc_shuffle','predicted_shuffled','both'),
                     ('oracle_lpc_shuffle','oracle_shuffled','both'),('pulse_shuffle','predicted','pulse_shuffle'),
                     ('pitch_shuffle','predicted','pitch_shuffle')]
            result = {}
            for name,filter_name,exc_name in arms:
                lpc,drive = filters[filter_name],exc[exc_name]
                wave = resample_poly(lfilter([1.],[1.,-.68],render(drive,lpc)),5,2)
                assert wave.shape == source.pcm.shape and np.isfinite(wave).all()
                np.random.seed(20261202+i)
                value = float(stoi(source.pcm.astype(float),wave,32000,extended=True))
                result[name] = dict(estoi=value,wave_sha256=parent.wave_hash(wave),lpc_sha256=parent.wave_hash(lpc),
                                    excitation_sha256=parent.wave_hash(drive),**pitch_metrics(wave,centers,strength,peaks))
                if exc_name == 'old':
                    previous = original['arms']['predicted' if filter_name=='predicted' else 'clean_lpc_oracle']
                    assert result[name]['wave_sha256'] == previous['wave_sha256'] and abs(value-previous['estoi'])<1e-10
            print(source.name,{key:round(result[key]['estoi'],5) for key in result},counts,flush=True)
            rows.append(dict(target=source.name,coverage=counts,arms=result,**source.hashes))
    def values(arm,metric='estoi'):
        return np.array([r['arms'][arm][metric] for r in rows])
    contrast = {}
    for acoustic in ('predicted','oracle'):
        old,extra,bounded,both = [values(f'{acoustic}_{k}') for k in ('old','extra','bounded','both')]
        contrast[acoustic] = {k:float(np.median(d)) for k,d in (
            ('extra_minus_old',extra-old),('bounded_minus_old',bounded-old),('both_minus_old',both-old),
            ('factorial_interaction',both-extra-bounded+old))}
    comparisons = ('predicted_old','predicted_lpc_shuffle','pulse_shuffle','pitch_shuffle')
    ordered = values('predicted_both')
    margin = {k:float(np.median(ordered-values(k))) for k in comparisons}
    pitch_gain = values('predicted_both','within_100_cents')-values('predicted_old','within_100_cents')
    useful = (all(v>=.02 for v in margin.values()) and np.all(ordered>values('predicted_old'))
              and pitch_gain[0]>0 and np.median(pitch_gain)>0)
    hashes = [Path(__file__),HERE/'protocol.md',PARENT/'evaluate.py',PARENT/'result.json',
              ROOT/'scripts/evs_voiced_pitch_bounds.py',ROOT/'scripts/evs_direct_partial_pulses.py']
    receipt = dict(folds=rows,median_estoi={k:float(np.median(values(k))) for k in rows[0]['arms']},
        median_paired_estoi_contrasts=contrast,median_paired_combined_gain=margin,
        per_fold_periodicity_fraction_gain=pitch_gain.tolist(),material_waveform_improvement=bool(useful),
        radio_eligible=bool(useful and np.median(ordered)>=.60 and ordered[0]>=.60),
        hashes={str(p.relative_to(ROOT)):parent.file_hash(p) for p in hashes})
    with output.open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path,default=ROOT/'work/dec01-iq/issue4-acelp/run1')
    p.add_argument('--trace-cache',type=Path,default=ROOT/'work/dec01-iq/speech-endpoint-control')
    args=p.parse_args()
    with threadpool_limits(limits=1):
        check(args.output,args.cache,args.trace_cache)
