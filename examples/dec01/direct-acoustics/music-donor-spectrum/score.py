"""Score frozen seven-donor, three-donor and shuffled music estimates on fixed reference clocks."""
import argparse
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work/dec02-spectrum'
TRAIN = WORK / 'music-waveform-training'
MONTAGE = WORK / 'programme-selection/source-trained/controls'
FORECAST = WORK / 'music-donor-spectrum/forecasts'
PROTOCOL = 'c5046038725b6ad7cb9f85b367fd17edf3dd554bacb26a19c2db277f87055443'
PRIOR_RESULT = 'b8d067c440f651abbe1ccc1c04377b1c7e6c46509fd6fa4708f51fc6f83f61ad'
MONTAGE_SEAL = 'd3a38bb2619c470e7f717e27347cdaf0c16e3539d470299748356969306f8ac7'
MONTAGE_STOCK = 'e1047fd0f94733ae28711f88825ca1b640204f9818c3b1a867a66d5e00d68f8f'
FOLDS = ('librosa-brahms','librosa-fishin','librosa-vibeace')
RF = ('3205','6140')
VARIANTS = ('montage-a','montage-b')
ARMS = ('baseline','three','candidate','shuffle')
MUSIC = ('quartet','djembe','choir','nocturne')
HOP = 640
spec = importlib.util.spec_from_file_location('prior_music_metrics', HERE.parent/'music-waveform-training/score_music.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)


def digest(path):
    with path.open('rb') as file:
        return file_digest(file,'sha256').hexdigest()


def raw(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def checked(path, pin):
    if digest(path)!=pin:
        raise ValueError(f'Sealed input changed: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def freeze(folder):
    checked(HERE/'protocol.md',PROTOCOL)
    seal=read(folder/'seal.json')
    if (seal['protocol_sha256']!=PROTOCOL or set(seal['sources'])!=set(FOLDS+RF+VARIANTS)
            or seal['forecast_sha256']!=digest(HERE/'forecast.py')
            or seal['fit_manifest_sha256']!=digest(folder.parent/'models/manifest.json')):
        raise ValueError('Incomplete forecast cohort')
    # Require every complete file to match its entry before loading any waveform reference.
    for entry in seal['sources'].values():
        checked(folder/entry['file'],entry['sha256'])
    prior=read(checked(HERE.parent/'music-error-budget/result.json',PRIOR_RESULT))
    authored=read(checked(MONTAGE/'seal.json',MONTAGE_SEAL))
    registry=read(checked(HERE.parent/'programme-selection/source-trained/fit.json',
                          '5a06efc352da6cbf39e4ad360f4a5137b3022eefc312ff3e01196a59ae427035'))['training_sources']
    donors={name for name,row in registry.items() if row['kind']=='music'}
    generation=read(checked(MONTAGE/'generation.json',authored['generation_sha256']))
    held_original={s['source_sha256'] for s in generation['segments'] if s['kind']=='music'}
    new_donor_hashes={registry[n]['original_sha256'] for n in donors-set(FOLDS)}
    if len(donors)!=7 or held_original & new_donor_hashes:
        raise ValueError('Repeated original file between new donor and held-out montage')
    fit=read(folder.parent/'models/manifest.json')
    if fit['protocol_sha256']!=PROTOCOL or fit['input_sha256']!=digest(folder.parent/'donors/manifest.json'):
        raise ValueError('Unexpected fit or donor registration')
    inputs={}
    for name, entry in seal['sources'].items():
        expected_fold=FOLDS.index(name) if name in FOLDS else 3
        if (entry['fold']!=expected_fold or set(entry['donors'])!=donors-{name}
                or set(entry['three_donors'])!=set(FOLDS)-{name}):
            raise ValueError(f'Wrong source-exclusion fold for {name}')
        for model,key,source_key in [('candidate','weights_sha256','donors'),('three','three_weights_sha256','three_donors')]:
            fit_row=fit['fits'][f'{expected_fold}-{model}']
            if entry[key]!=fit_row['sha256'] or set(entry[source_key])!=set(fit_row['donors']):
                raise ValueError('Forecast and fitted model use different training sources')
            checked(folder.parent/'models'/f'{expected_fold}-{model}.npz',entry[key])
        if name in VARIANTS:
            arm=authored['variants'][name[-1]]
            with np.load(checked(MONTAGE/arm['file'],arm['sha256']),allow_pickle=False) as z:
                coords,words,previous=z['coords'],z['words'],z['music']
            selected=np.arange(len(coords))
            np.testing.assert_array_equal(coords,np.arange(90000000,90004680))
            for k,v in [('coords',coords),('words',words),('music',previous)]:
                if raw(v)!=arm['arrays_sha256'][k]:
                    raise ValueError('Changed established mixed-source specialist')
            expected_hash=raw(previous)
        else:
            coords,_,_,_,selected,identity=old.source_rows(TRAIN,name,old.RAW_IQ)
            expected_source=prior['receivers' if name in RF else 'folds'][name]
            fold_dir='fold-rf' if name in RF else f'fold-{expected_fold}'
            with np.load(checked(TRAIN/'input'/fold_dir/(name+'.npz'),identity['feature_npz_sha256']),allow_pickle=False) as data:
                words=data['words']
            if identity['feature_npz_sha256']!=expected_source['feature_npz_sha256']:
                raise ValueError('Earlier projection input differs')
            expected=expected_source['arms']['coarse']
            expected_hash=expected['in_memory_waveform_sha256']
        if entry['words_sha256']!=raw(words):
            raise ValueError(f'Wrong direct-word checksum for {name}')
        with np.load(folder/entry['file'],allow_pickle=False) as z:
            if z['score_mask'].dtype!=bool:
                raise ValueError('Score mask must be boolean')
            np.testing.assert_array_equal(z['coordinates'],coords)
            np.testing.assert_array_equal(np.flatnonzero(z['score_mask']),selected)
            arms={k:z[k] for k in ARMS}
            clips={k:z[k+'_clip_count'] for k in ARMS}
        if raw(arms['baseline'][selected])!=expected_hash or (name in VARIANTS and not np.array_equal(arms['baseline'],previous)):
            raise ValueError(f'Previous signed specialist baseline did not reproduce at {name}')
        if entry['rows']!=len(coords) or entry['scored_rows']!=len(selected):
            raise ValueError('Sealed forecast counts differ')
        for k in ARMS:
            if raw(arms[k][selected])!=entry['signed_scored_pcm_sha256'][k]:
                raise ValueError('Scored signed waveform differs from forecast seal')
            if arms[k].dtype!=np.int16 or arms[k].shape!=(len(coords),HOP):
                raise ValueError(f'Wrong signed sample count at {name}/{k}')
            if clips[k].dtype.kind not in 'iu' or clips[k].shape!=(len(coords),) or np.any((clips[k]<0)|(clips[k]>HOP)):
                raise ValueError(f'Invalid pre-clipping count at {name}/{k}')
            rails=((arms[k]==-32768)|(arms[k]==32767)).sum(axis=1)
            if np.any(clips[k]>rails):
                raise ValueError('More clipped samples than signed integer rails')
        inputs[name]=(coords,selected,arms,clips)
    equal={}
    for label,(a,b) in [('nov27',RF),('montage',VARIANTS)]:
        ca,ia,aa,_=inputs[a]
        cb,ib,ab,_=inputs[b]
        np.testing.assert_array_equal(ca[ia],cb[ib])
        equal[label]={k:bool(np.array_equal(aa[k][ia],ab[k][ib])) for k in ARMS}
    return inputs,prior,equal,seal


def activity(y):
    return np.sum(y.astype(np.float32)**2,axis=1)>HOP*(32768*10**(-60/20))**2


def score_one(item,target,ix,iy,within_segment=False):
    coords,_,arms,clipped=item
    if len(ix)!=len(iy) or not np.all(np.diff(coords[ix])==1):
        raise ValueError('Scoring needs a consecutive native interval')
    source=target[iy]
    active=activity(source)
    groups=np.arange(len(ix))//50
    blocks=int(groups[-1])+1
    sizes=np.bincount(groups[active],minlength=blocks)
    rng=np.random.default_rng([20261231,73,blocks])
    draw=rng.integers(0,blocks,size=(10000,blocks))
    den=sizes[draw].sum(axis=1)
    if not active.any() or np.any(den==0):
        raise ValueError('Empty reference activity in bootstrap')
    result={}
    errors={}
    for k in ARMS:
        samples=arms[k][ix]
        loss,count=old.history.lsd(samples,source)
        errs=old.frequency_errors(samples,source,640,False).astype(float)
        if count!=int(active.sum()) or abs(errs[active].mean()-loss)>2e-6:
            raise ValueError('Frame-wise and official spectral distance disagree')
        shifted,shift_n=old.history.lsd(samples.ravel()[320:-320].reshape(-1,640),source.ravel()[320:-320].reshape(-1,640))
        if within_segment:
            rows=np.arange(len(ix))
            shape,n_shape=old.centered_shape(samples,source,rows,rows,active)
        else:
            shape,n_shape=old.centered_shape(arms[k],target,ix,iy,active)
        norm=samples.astype(float)/32768
        result[k]=dict(low_band_lsd_db=loss,shifted_10ms_lsd_db=shifted,shifted_active_frames=shift_n,
            centered_40ms_shape_db=shape,centered_active_frames=n_shape,
            pcm_rms_dbfs=float(10*np.log10(np.mean(norm**2))),pcm_peak_dbfs=float(20*np.log10(np.abs(norm).max())),
            clipped_samples=int(clipped[k][ix].sum()),signed_rail_samples=int(((samples==-32768)|(samples==32767)).sum()),
            scored_pcm_s16le_sha256=raw(samples))
        errors[k]=errs
    gains={}
    for k in ('baseline','shuffle','three'):
        delta=errors[k]-errors['candidate']
        sums=np.bincount(groups[active],weights=delta[active],minlength=blocks)
        gains[k]=dict(reduction_db=result[k]['low_band_lsd_db']-result['candidate']['low_band_lsd_db'],
                paired_95pct_db=np.quantile(sums[draw].sum(axis=1)/den,[.025,.975]).tolist(),
                shifted_reduction_db=result[k]['shifted_10ms_lsd_db']-result['candidate']['shifted_10ms_lsd_db'],
                centered_shape_reduction_db=result[k]['centered_40ms_shape_db']-result['candidate']['centered_40ms_shape_db'])
    return dict(native_word_half_open=[int(coords[ix[0]]),int(coords[ix[-1]])+1],frames=len(ix),active=int(active.sum()),
                reference_pcm_rms_dbfs=float(10*np.log10(np.mean((source.astype(float)/32768)**2))),
                bootstrap_blocks=blocks,bootstrap_draws=len(draw),arms=result,candidate_gain_over=gains)


def run(folder):
    inputs,prior,equal,seal=freeze(folder)
    scores={}
    wave_source=read(checked(HERE.parent/'music-waveform-training/result.json',prior['old_results_sha256']))
    for name in FOLDS:
        target=np.load(TRAIN/'input/pcm'/(name+'.npy'),allow_pickle=False)
        if raw(target)!=wave_source['folds'][name]['stock_pcm_sha256']:
            raise ValueError('Public A1 reference changed')
        item=inputs[name]
        ids=item[1]
        scores[name]=score_one(item,target,ids,item[0][ids])
    ids,_,wav,_,_,provenance=old.history.reference()
    if provenance!=prior['historical_reference']:
        raise ValueError('Historical music reconstruction differs')
    target=wav.reshape(-1,HOP)
    left,right=provenance['fixed_reference_samples']
    iy=np.arange(left//HOP,right//HOP)
    for name in RF:
        item=inputs[name]
        ix=item[1]
        np.testing.assert_array_equal(item[0][ix],ids[iy])
        scores[name]=score_one(item,target,ix,iy)
    for name in FOLDS+RF:
        row=scores[name]
        control=row['arms']['baseline']
        expected=prior['receivers' if name in RF else 'folds'][name]['arms']['coarse']
        for current,published in [('low_band_lsd_db','low_band_lsd_db'),('shifted_10ms_lsd_db','half_hop_shifted_lsd_db'),
                                  ('centered_40ms_shape_db','shape_40ms_low_band_db'),('scored_pcm_s16le_sha256','in_memory_waveform_sha256')]:
            if control[current]!=expected[published]:
                raise ValueError(f'{name}: earlier {published} did not reproduce')
        if row['active']!=expected['active_frames']:
            raise ValueError('Published active frame count differs')
    meta=read(checked(MONTAGE/'reference.json',MONTAGE_STOCK))
    montage=np.load(checked(MONTAGE/meta['stock_file'],meta['stock_sha256']),allow_pickle=False)
    if raw(montage)!=meta['stock_pcm_sha256']:
        raise ValueError('Mixed-programme stock output differs')
    target=montage.reshape(-1,640)
    for n in VARIANTS:
        cut={}
        for segment in meta['segments']:
            if segment['kind']!='music':
                continue
            ix=np.arange(segment['start_word'],segment['end_word'])
            cut[segment['source']]=score_one(inputs[n],target,ix,ix,within_segment=True)
        if set(cut)!=set(MUSIC):
            raise ValueError('Missing registered held-out music segment')
        scores[n]=cut
    def delta(row):
        return row['candidate_gain_over']['baseline']['reduction_db']
    radio=scores['3205']
    a1=[delta(scores[name]) for name in FOLDS]
    fresh=[delta(scores[VARIANTS[0]][name]) for name in MUSIC]
    gates=dict(radio_gain_at_least_half_db=delta(radio)>=.5,
               repeated_radio_pcm=equal['nov27']['candidate'],repeated_montage_pcm=equal['montage']['candidate'],
               four_montage_median_gain_at_least_minus_point_two_db=float(np.median(fresh))>=-.2,
               no_increase_primary_saturated_samples=radio['arms']['candidate']['clipped_samples']<=radio['arms']['baseline']['clipped_samples'])
    threshold=prior['receivers']['3205']['stock_lsd_low_erasure_curve_db'][4]
    return dict(protocol_sha256=PROTOCOL,scoring_code_sha256=digest(Path(__file__)),complete_forecast_sha256=digest(folder/'seal.json'),
            verified_forecast_archives=len(inputs),previous_signed_baselines_verified=len(inputs),
            independent_receptions_equal=equal,model_fingerprints={n:{k:seal['sources'][n][k] for k in ('fold','donors','three_donors','weights_sha256','three_weights_sha256')} for n in inputs},
            historical_reference=provenance,sources=scores,primary_radio_gain_db=delta(radio),
            median_a1_gain_db=float(np.median(a1)),median_four_fresh_music_gain_db=float(np.median(fresh)),
            passing_transfer_criteria=gates,passes_transfer_gate=all(gates.values()),
            radio_25_percent_erasure_db=threshold,primary_reaches_25_percent=radio['arms']['candidate']['low_band_lsd_db']<=threshold)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--forecasts',type=Path,default=FORECAST)
    p.add_argument('--output',type=Path,default=HERE/'results.json')
    a=p.parse_args()
    with threadpool_limits(limits=1):
        result=run(a.forecasts)
    with a.output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')
