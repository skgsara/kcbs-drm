"""Factor the published decoder-only music distance into three offline oracle controls."""
import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
TRAIN=HERE.parent/'music-waveform-training'
sys.path.insert(0,str(TRAIN))
import score_music as bench

PROTOCOL='37e49d0d2e2f0712a8bf98daa373506318f237ff9c61ec6ad0eaf109419da3e9'
PREVIOUS='6bb042653973148e61779f52faa66c53610af3f55375173b5056a7c30b30258b'
model=bench.prior.model
ROOT=model.ROOT
HOP=model.HOP
BINS=np.arange(model.WIDTH//2+1)
GROUPS=[np.flatnonzero(model.BAND_ID==i) for i in range(32)]
digest=bench.prior.digest
read=bench.load
raw=bench.array_hash


@dataclass
class Forecast:
    coords: np.ndarray
    bands: np.ndarray
    scored_pcm: np.ndarray
    guard: int
    pins: dict


def freeze(work,name,previous):
    """Validate prediction files, model split and received coordinates without loading reference PCM."""
    radio=name in bench.CHANNELS
    f=3 if radio else bench.SOURCES.index(name)
    registered=previous['receivers' if radio else 'folds'][name]
    coords,_,ridge,runs,selected,scope=bench.source_rows(work,name,bench.RAW_IQ)
    path=work/'models'/(name+'.npz')
    fit_file=work/'models'/f'fit-{f}.json'
    fit=read(fit_file)
    if (digest(path)!=registered['predictions_sha256'] or digest(fit_file)!=registered['donor_fit_receipt_sha256']
            or scope['feature_npz_sha256']!=registered['feature_npz_sha256']
            or set(fit['donors'])!=set(bench.SOURCES)-{name}
            or fit['weights_sha256']!=digest(work/'models'/f'weights-{f}.npz')
            or fit['predictions'][name]!=dict(rows=len(coords),input_sha256=scope['feature_npz_sha256'],output_sha256=digest(path))):
        raise ValueError('different fitted receiver or source split for '+name)
    with np.load(path,allow_pickle=False) as z:
        np.testing.assert_array_equal(coords,z['coordinates'])
        np.testing.assert_array_equal(ridge,z['ridge'])
        bands=z['candidate']
    wave=np.empty((len(coords),HOP),dtype=np.float64)
    for r in runs:
        wave[r]=bench.prior.synthesize(bands[r],coords[r])
    q=np.clip(np.rint(wave[selected]),-32768,32767).astype('<i2')
    expected=registered['arms']['candidate']
    if raw(bands[selected])!=expected['predicted_log_bands_sha256'] or raw(q)!=expected['in_memory_waveform_sha256']:
        raise ValueError('published prediction or scored PCM differs for '+name)
    guard=int(radio)
    ids=np.arange(selected[0]-guard,selected[-1]+guard+1)
    np.testing.assert_array_equal(coords[ids],np.arange(coords[ids[0]],coords[ids[-1]]+1))
    return Forecast(coords[ids],bands[ids],q,guard,dict(fit_sha256=digest(fit_file),
                    estimate_archive_sha256=digest(path),model_sha256=fit['weights_sha256'],
                    prediction_pcm_s16le_sha256=raw(q),held_out_donors=list(fit['donors']),**scope))


def interpolate(bands):
    return np.stack([np.exp(np.interp(model.BIN_MEL,model.CENTERS,b)) for b in bands])


def phasors(coords):
    ph=np.empty((len(coords),len(BINS)),complex)
    for i,coord in enumerate(coords):
        c=int(coord)
        rng=np.random.default_rng([20261212,c&0xffffffff,c>>32])
        angle=rng.uniform(-np.pi,np.pi,len(BINS))
        angle[[0,-1]]=np.where(angle[[0,-1]]>=0,0.,np.pi)
        ph[i]=np.exp(1j*angle)
    return ph


def analyze(ref,guard):
    # Only the registered reference segment enters. Extra analysis guards see zero outside it.
    pad=HOP//2+guard*HOP
    full=np.pad(ref.ravel(),(pad,pad))
    frames=np.lib.stride_tricks.sliding_window_view(full,model.WIDTH)[::HOP]
    return np.fft.rfft(frames*model.WINDOW,axis=1)


def synthesize(mag,phase,guard):
    frames=np.fft.irfft(mag*phase,axis=1)*model.WINDOW
    n=len(frames)
    wave=np.zeros((n+1)*HOP)
    norm=np.zeros_like(wave)
    wave[:-HOP]+=frames[:,:HOP].ravel()
    wave[HOP:]+=frames[:,HOP:].ravel()
    for i in range(n):
        norm[i*HOP:(i+2)*HOP]+=model.WINDOW**2
    left=HOP//2+guard*HOP
    right=left+(n-2*guard)*HOP
    out=wave[left:right]/norm[left:right]
    if not np.isfinite(out).all():
        raise ValueError('invalid oracle waveform')
    return out.reshape(-1,HOP)


def summary(wave,ref,active,curve,baseline_loss,guard):
    quantized=np.clip(np.rint(wave),-32768,32767).astype('<i2')
    loss,n=bench.history.lsd(quantized,ref)
    by_frame=bench.frequency_errors(quantized,ref,HOP,False)
    if n!=active.sum() or not np.isclose(loss,by_frame[active].mean(),rtol=0,atol=1e-6):
        raise ValueError('frame activity or spectral distance differs from the published metric')
    inner=active.copy()
    if guard:
        inner[[0,-1]]=False
    ref_rms=np.sqrt(np.mean(ref.astype(float)**2))
    wave_rms=np.sqrt(np.mean(wave**2))
    clip=(np.rint(wave)<-32768)|(np.rint(wave)>32767)
    return dict(low_band_lsd_db=loss,active_frames=n,inner_lsd_db=float(np.mean(by_frame[inner])),
           inner_active_frames=int(inner.sum()),peak_full_scale=float(np.max(np.abs(wave))/32768),
           raw_rms_difference_db=float(20*np.log10(wave_rms/ref_rms)),clipped_samples=int(np.sum(clip)),
           equivalent_erasure_percent='>75' if loss>curve[-1] else float(np.interp(loss,curve,bench.history.PERCENT)),
           meets_25_percent=bool(loss<=curve[4]),
           fraction_of_baseline_to_25pct_gap_closed=float((baseline_loss-loss)/(baseline_loss-curve[4])),
           waveform_s16le_sha256=raw(quantized)),by_frame


def subband_shape(mag,coarse,subdivisions):
    out=coarse.copy()
    groups=[g for parent in GROUPS for g in np.array_split(parent,min(len(parent),subdivisions))]
    for g in groups:
        energies=np.sum(mag[:,g]**2,axis=1)
        slope=np.sqrt(energies/np.sum(coarse[:,g]**2,axis=1))
        out[:,g]*=slope[:,None]
    return out,len(groups)


def paired(losses,active):
    block=np.arange(len(active))//50
    n=int(block[-1])+1
    count=np.bincount(block,weights=active,minlength=n)
    idx=np.random.default_rng([20261231,73,n]).integers(n,size=(10000,n))
    totals=count[idx].sum(axis=1)
    if np.any(totals==0):
        raise ValueError('empty active block bootstrap')
    out={}
    for name,lo,hi in (('coarse_at_flat_random',0,1),('shape_at_predicted_random',0,2),
                       ('phase_at_predicted_flat',0,4),('shape_at_true_coarse_random',1,3),
                       ('phase_at_true_bins',3,7),('coarse_at_true_shape_phase',6,7)):
        values=(losses[lo].astype(float)-losses[hi].astype(float))[active]
        sums=np.bincount(block[active],weights=values,minlength=n)
        draws=sums[idx].sum(axis=1)/totals
        out[name]=dict(from_mask=lo,to_mask=hi,reduction_db=float(values.mean()),
                       block_ci95_db=np.quantile(draws,[.025,.975]).tolist())
    return out


def evaluate(name,forecast,ref,previous):
    if ref.dtype!=np.int16 or ref.shape!=forecast.scored_pcm.shape or not np.isfinite(ref).all():
        raise ValueError('oracle reference shape or timeline mismatch')
    spec=analyze(ref,forecast.guard)
    mag=np.abs(spec)
    true_phase=np.exp(1j*np.angle(spec))
    noise=phasors(forecast.coords)
    if spec.shape!=noise.shape:
        raise ValueError('incomplete guarded analysis timeline')
    bands=np.stack([np.log(np.maximum(np.sqrt(np.mean(mag[:,g]**2,axis=1)),1)) for g in GROUPS],axis=1).astype(np.float32)
    coarse=interpolate(bands)
    pred=interpolate(forecast.bands)
    shape=mag/coarse
    active=np.sum(ref.astype(np.float32)**2,axis=1)>HOP*(32768*10**(-60/20))**2
    curve=previous['stock_lsd_low_erasure_curve_db']
    frozen=previous['arms']['candidate']
    arms,losses={},{}
    for mask in range(8):
        magnitude=coarse if mask&1 else pred
        if mask&2:
            magnitude=magnitude*shape
        phase=true_phase if mask&4 else noise
        wave=synthesize(magnitude,phase,forecast.guard)
        entry,losses[mask]=summary(wave,ref,active,curve,frozen['low_band_lsd_db'],forecast.guard)
        arms[f'mask_{mask}']=entry
        if mask in (0,7):
            truth=ref if mask==7 else forecast.scored_pcm
            np.testing.assert_array_equal(np.clip(np.rint(wave),-32768,32767).astype('<i2'),truth)
            if mask==0 and entry['low_band_lsd_db']!=frozen['low_band_lsd_db']:
                raise ValueError('receiver candidate scoring mismatch')
    counts={}
    for split in (2,4):
        corrected,counts[str(split)]=subband_shape(mag,coarse,split)
        for key,p in (('random',noise),('true',true_phase)):
            wave=synthesize(corrected,p,forecast.guard)
            arms[f'split_{split}_{key}'],_=summary(wave,ref,active,curve,frozen['low_band_lsd_db'],forecast.guard)
    values={i:arms[f'mask_{i}']['low_band_lsd_db'] for i in range(8)}
    allocations={1:[],2:[],4:[]}
    for order in permutations((1,2,4)):
        m=0
        for bit in order:
            allocations[bit].append(values[m]-values[m|bit])
            m|=bit
    attribution={k:float(np.mean(allocations[b])) for k,b in (('coarse_envelope',1),('within_band_shape',2),('phase',4))}
    if not np.isclose(sum(attribution.values()),values[0]-values[7],atol=1e-9,rtol=0):
        raise ValueError('factor reductions do not account for the total distance')
    print(name,*(f'{values[k]:.3f}' for k in (0,1,3,4,5,7)),flush=True)
    return dict(source=name,frames=len(ref),samples=ref.size,guard_words_per_side=forecast.guard,
                oracle_reference_pcm_sha256=raw(ref),true_32_bands_including_guards_sha256=raw(bands),
                estimated_32_bands_including_guards_sha256=raw(forecast.bands),provenance=forecast.pins,
                curve_25pct_db=curve[4],curve_75pct_db=curve[-1],subband_counts=counts,
                native_candidate_pcm_exact=True,oracle_identity_pcm_exact=True,
                arms=arms,paired=paired(losses,active),mean_marginal_reduction_db=attribution)


def run(work,output):
    if digest(HERE/'oracle-protocol.md')!=PROTOCOL or digest(TRAIN/'result.json')!=PREVIOUS:
        raise ValueError('changed protocol or previous baseline')
    old=read(TRAIN/'result.json')
    forecasts={name:freeze(work,name,old) for name in (*bench.SOURCES,*bench.CHANNELS)}
    print('All five direct-input forecast waveforms reproduce their frozen hashes.',flush=True)
    folds={}
    for name in bench.SOURCES:
        p=old['folds'][name]
        ref=np.load(work/'input/pcm'/(name+'.npy'),allow_pickle=False)
        if raw(ref)!=p['stock_pcm_sha256']:
            raise ValueError('different held-out stock PCM')
        folds[name]=evaluate(name,forecasts[name],ref,p)
    ids,classes,pcm,_,_,reference=bench.history.reference()
    if reference!=old['historical_reference']:
        raise ValueError('offline historical reference metadata differs')
    cut=slice(bench.history.START,bench.history.STOP)
    np.testing.assert_array_equal(ids[cut],bench.NATIVE_RANGE)
    ref=pcm.reshape(-1,HOP)[cut].copy()
    del pcm
    channels={n:evaluate(n,forecasts[n],ref,old['receivers'][n]) for n in bench.CHANNELS}
    primary=channels['3205']
    if any(primary['arms'][k]!=channels['6140']['arms'][k] for k in primary['arms']):
        raise ValueError('separate RF forecasts do not reproduce oracle comparisons')
    report=dict(protocol_sha256=PROTOCOL,original_benchmark_sha256=PREVIOUS,scorer_sha256=digest(Path(__file__)),
           mask_bits=dict(true_coarse_envelope=1,true_within_band_shape=2,true_bin_phase=4),
           historical_reference=reference,radio_reference_frames_by_evidence=dict(Counter(classes[cut])),
           held_out=folds,radio=channels,primary_khz=3205)
    with output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--work',type=Path,default=ROOT/'work/dec02-spectrum/music-waveform-training')
    args=p.parse_args()
    with threadpool_limits(limits=1):
        run(args.work,args.output)
