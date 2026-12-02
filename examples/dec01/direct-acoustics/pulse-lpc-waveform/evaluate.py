"""Render observed EVS pulse tracks through donor-estimated causal LPC filters."""
import argparse
import ctypes
from dataclasses import dataclass
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

for name in ('OPENBLAS_NUM_THREADS','BLIS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'

import numpy as np
from pystoi import stoi
from scipy.linalg import solve
from scipy.io import wavfile
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT/'scripts'),str(HERE.parent/'speech-generalization')]
from prepare_korean import direct_words, VISIBLE
from physical_features import physical_features
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gains import joint_gains
from evs_direct_pulses import fixed_codebook_pulses
from receiver_acelp_layout import core_field_words

spec = importlib.util.spec_from_file_location('adaptive_carrier',HERE.parent/'adaptive-carrier/score_adaptive.py')
adaptive = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = adaptive
spec.loader.exec_module(adaptive)
PROTO = '9098ed16e2642dae162990d96cb3aa9cda05f37b3ea26c4d18a4daf67b70f905'
TRACE = np.dtype([('slot','<i4'),('filter','<f4',(6,17))])


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wave_hash(samples):
    return hashlib.sha256(np.ascontiguousarray(samples,dtype='<f8').tobytes()).hexdigest()


def step_down(filters):
    """Schur recursion for an all-pole denominator with leading coefficient one."""
    a = filters.astype(np.float64).copy()
    r = np.zeros(a.shape[:-1]+(16,))
    for order in range(16,0,-1):
        k = a[...,order].copy()
        if np.any(np.abs(k) >= 1):
            raise ValueError('unstable acoustic oracle filter')
        r[...,order-1] = k
        middle = a[...,1:order]
        a[...,1:order] = (middle-k[...,None]*middle[...,::-1])/(1-k[...,None]**2)
    return r


def step_up(reflection):
    a = np.zeros(reflection.shape[:-1]+(17,))
    a[...,0] = 1
    for order in range(1,17):
        k = reflection[...,order-1]
        a[...,order] = k
        a[...,1:order] += k[...,None]*a[...,1:order][...,::-1]
    return a


def permutations(modes,ordinal,key):
    order = np.arange(len(modes))
    for mode in np.unique(modes):
        at = np.flatnonzero(modes == mode)
        cycle = np.random.default_rng([20261202,443,key,ordinal,int(mode)]).permutation(at)
        order[cycle] = np.roll(cycle,1)
    np.testing.assert_array_equal(modes,modes[order])
    return order


def training_features(words):
    raw = physical_features(words,np.broadcast_to(VISIBLE,words.shape))
    at = np.maximum(np.arange(len(words))[:,None]+np.arange(-4,1),0)
    frames = raw[at]
    return np.column_stack((frames[:,-1],frames[:,-2],frames[:,-3],frames.mean(axis=1)))


@dataclass
class Source:
    name: str
    pcm: np.ndarray
    mode: np.ndarray
    slots: np.ndarray
    filters: np.ndarray
    features: np.ndarray
    excitation: np.ndarray
    shuffled_excitation: np.ndarray
    coverage: dict
    hashes: dict


def make_excitation(words,mode,slots,ordinal):
    mask = np.broadcast_to(VISIBLE,words.shape)
    equivalent = core_field_words(words,mask)
    carrier, feedback = adaptive.observed_inputs(equivalent,mask)
    pulses,tracks = fixed_codebook_pulses(equivalent,mask)
    np.testing.assert_array_equal(np.flatnonzero(carrier.eligible),slots)
    _,energy = scaled_innovation_energy(equivalent,mask)
    _,_,factor = joint_gains(equivalent,mask)
    assert np.isfinite(energy[slots]).all()
    seen = np.maximum.accumulate(np.where(np.isfinite(factor),np.arange(4),-1),axis=1)
    held = np.take_along_axis(factor,np.maximum(seen,0),axis=1)
    amplitude = np.where(seen>=0,held,1.)*np.power(10.,np.nan_to_num(energy.astype(float))[:,None]/20.)
    order = np.arange(len(words))
    order[slots] = slots[permutations(mode[slots],ordinal,14)]
    def generate(indices):
        raw = pulses[indices].astype(float)
        rms = np.sqrt((raw*raw).mean(axis=-1))
        scale = np.divide(amplitude*np.sqrt(tracks[indices].mean(axis=-1)),rms,
                          out=np.zeros_like(rms),where=rms>0)
        marked = adaptive.previous.Carrier((raw*scale[...,None]).reshape(-1,256),carrier.eligible,mode)
        return adaptive.resynthesize(marked,feedback).pulses.reshape(-1,4,64)
    eligible_subframes = np.broadcast_to(carrier.eligible[:,None],factor.shape)
    counts = dict(eligible_frames=len(slots),eligible_subframes=4*len(slots),
                  pulse_tracks=int(tracks.sum()),subframes_with_tracks=int(tracks.any(axis=2).sum()),
                  exact_gain_subframes=int(np.isfinite(factor).sum()),
                  held_innovation_factors=int((eligible_subframes & ~np.isfinite(factor) & (seen>=0)).sum()),
                  neutral_innovation_factors=int((eligible_subframes & (seen<0)).sum()),
                  unambiguous_lags=int(np.isfinite(feedback.lag).sum()),feedback_subframes=int(feedback.enabled.sum()),
                  changed_pulse_tuples=int(np.any(pulses[slots] != pulses[order[slots]],axis=(1,2)).sum()))
    return generate(np.arange(len(words))),generate(order),counts


def prepare(fold,ordinal,cache,trace_cache):
    name = fold['target']
    source = cache/name
    stream,clean = source/'speech.192',source/'clean.pcm'
    trace,traced_pcm = trace_cache/name/'filters.bin',trace_cache/name/'traced.pcm'
    if file_hash(stream)!=fold['stream_sha256'] or any(file_hash(p)!=fold['pcm_sha256'] for p in (clean,traced_pcm)):
        raise ValueError('open source identity mismatch: '+name)
    words = direct_words(stream)
    mode = words[:,0]
    assert len(words) == fold['frames'] and not words[:,~VISIBLE].any()
    slots = np.flatnonzero(np.isin(mode & 0xfc,(0x50,0x98,0x58)))
    rows = np.fromfile(trace,TRACE)
    chosen = rows[np.isin(rows['slot'],slots)]
    np.testing.assert_array_equal(chosen['slot'],slots)
    assert np.all(chosen['filter'][:,:,0]==1.)
    filters = chosen['filter'][:,2:].astype(float)
    r = step_down(filters)
    np.testing.assert_allclose(step_up(r),filters,rtol=1e-9,atol=1e-9)
    excitation,shuffled,counts = make_excitation(words,mode,slots,ordinal)
    counts.update(frames=len(words),max_abs_stock_reflection=float(np.abs(r).max()))
    return Source(name,np.fromfile(clean,'<i2'),mode,slots,filters,training_features(words)[slots],
                  excitation,shuffled,counts,dict(source_sha256=fold['source_sha256'],stream_sha256=file_hash(stream),
                  stock_pcm_sha256=file_hash(clean),trace_sha256=file_hash(trace)))


def predict(donors,features):
    x = np.concatenate([s.features for s in donors]).astype(float)
    y = np.concatenate([np.arctanh(step_down(s.filters)).reshape(len(s.slots),64) for s in donors])
    mean,scale = x.mean(axis=0),np.maximum(x.std(axis=0),.05)
    x = np.clip((x-mean)/scale,-8,8)
    target = np.clip((features-mean)/scale,-8,8)
    clipped_mean = x.mean(axis=0)
    x -= clipped_mean
    gram = x.T@x
    gram.flat[::len(gram)+1] += 500.
    coeff = solve(gram,x.T@(y-y.mean(axis=0)),assume_a='pos')
    prediction = np.clip((target-clipped_mean)@coeff+y.mean(axis=0),y.min(axis=0),y.max(axis=0))
    return step_up(np.clip(np.tanh(prediction.reshape(-1,4,16)),-.995,.995))


def native_render(tmp):
    binary = tmp/'all_pole.so'
    subprocess.run(['cc','-O2','-std=c99','-shared','-fPIC',HERE/'all_pole.c','-o',binary],check=True)
    fn = ctypes.CDLL(str(binary)).synthesize
    ptr = np.ctypeslib.ndpointer(dtype=np.float64, flags='C_CONTIGUOUS')
    fn.argtypes = [ctypes.c_size_t,ptr,ptr,ptr]
    fn.restype = None
    def render(excitation,filters):
        out = np.empty(excitation.size)
        fn(excitation.size//64,np.ascontiguousarray(excitation),np.ascontiguousarray(filters),out)
        return out
    # Independent sample recurrence check including changes of coefficients.
    rng = np.random.default_rng(443)
    excitation = rng.normal(size=(8,64))
    filters = step_up(rng.uniform(-.12,.12,(8,16)))
    ref = np.zeros(excitation.size+16)
    for i,x in enumerate(excitation.ravel()):
        ref[i+16] = x-filters[i//64,1:]@ref[i:i+16][::-1]
    np.testing.assert_allclose(render(excitation,filters),ref[16:],rtol=1.e-12,atol=1.e-12)
    return render


def evaluate(output,cache,trace_cache,korean_wav=None):
    assert file_hash(HERE/'protocol.md') == PROTO
    ref = HERE.parent/'speech-endpoint-control/receipt.json'
    folds = json.loads(ref.read_bytes())['folds']
    sources = [prepare(fold,i,cache,trace_cache) for i,fold in enumerate(folds)]
    records = []
    with TemporaryDirectory() as tmp:
        render = native_render(Path(tmp))
        for i,source in enumerate(sources):
            donors = [s for s in sources if s is not source]
            pupil = predict(donors,source.features)
            order = permutations(source.mode[source.slots],i,13)
            arms = (('flat',None,source.excitation),('predicted',pupil,source.excitation),
                    ('predicted_lpc_shuffle',pupil[order],source.excitation),
                    ('pulse_shuffle',pupil,source.shuffled_excitation),
                    ('clean_lpc_oracle',source.filters,source.excitation),
                    ('oracle_lpc_shuffle',source.filters[order],source.excitation))
            metrics = {}
            for key,chosen,exc in arms:
                coefficients = np.zeros((len(source.mode),4,17))
                coefficients[...,0] = 1.
                if chosen is not None:
                    coefficients[source.slots] = chosen
                wave = resample_poly(lfilter([1.],[1.,-.68],render(exc,coefficients)),5,2)
                assert wave.shape == source.pcm.shape and np.isfinite(wave).all()
                np.random.seed(20261202+i)
                metrics[key] = dict(estoi=float(stoi(source.pcm.astype(float),wave,32000,extended=True)),
                    rms=float(np.sqrt(np.mean(wave**2))),peak=float(abs(wave).max()),
                    excitation_sha256=wave_hash(exc),lpc_sha256=wave_hash(coefficients),wave_sha256=wave_hash(wave))
                if korean_wav is not None and source.name == 'librivox-ko-hyun-01' and key == 'predicted':
                    # Listening copy in standard ADC units. Whole-clip eSTOI above uses the original doubles.
                    with korean_wav.open('xb') as destination:
                        wavfile.write(destination,32000,np.clip(np.rint(wave),-32768,32767).astype('<i2'))
            records.append(dict(target=source.name, donors=[s.name for s in donors],
                donor_frames=sum(len(s.slots) for s in donors),**source.hashes,coverage=source.coverage,arms=metrics))
            print(source.name,{k:round(v['estoi'],6) for k,v in metrics.items()},flush=True)
    scores = {k:np.array([r['arms'][k]['estoi'] for r in records]) for k in records[0]['arms']}
    median = {k:float(np.median(v)) for k,v in scores.items()}
    gains = {k:float(np.median(scores['predicted']-scores[k])) for k in ('flat','predicted_lpc_shuffle','pulse_shuffle')}
    accepted = (median['predicted']>=.60 and scores['predicted'][0]>=.60 and
                all(gains[k]>=.02 and np.all(scores['predicted']>scores[k]) for k in gains))
    dependencies = [Path(__file__),HERE/'all_pole.c',HERE/'protocol.md',ref,Path(adaptive.__file__),
                    HERE.parent/'speech-generalization/physical_features.py',HERE.parent/'speech-generalization/prepare_korean.py']
    dependencies += [ROOT/'scripts'/f for f in ('evs_direct_acoustics.py','evs_direct_gains.py','evs_direct_pulses.py',
                    'evs_direct_subframe_pitch.py','evs_direct_adaptive_filter.py','receiver_acelp_layout.py')]
    report = dict(folds=records,median_estoi=median,median_paired_predicted_gain=gains,
                  median_paired_oracle_vs_predicted=float(np.median(scores['clean_lpc_oracle']-scores['predicted'])),
                  demonstration_eligible=bool(accepted),hashes={str(p.relative_to(ROOT)):file_hash(p) for p in dependencies})
    with output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path,default=ROOT/'work/dec01-iq/issue4-acelp/run1')
    p.add_argument('--trace-cache',type=Path,default=ROOT/'work/dec01-iq/speech-endpoint-control')
    p.add_argument('--korean-wav',type=Path,help='save the donor-filter reconstruction of the open Hyun recording')
    args = p.parse_args()
    with threadpool_limits(limits=1):
        evaluate(args.output,args.cache,args.trace_cache,args.korean_wav)
