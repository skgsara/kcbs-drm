"""Score held-out music predictions and two single-IQ projections against fixed references."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
AIR = ACOUSTICS/'on-air-music-quality'
HARMONIC = ACOUSTICS/'tcx-harmonic-carrier'
sys.path[:0] = [str(AIR), str(HARMONIC)]
import evaluate as history
import holdout
import predict as prior

HOP = prior.model.HOP
N_BANDS = prior.model.BANDS
SOURCES = tuple(name for name, _ in prior.DONORS)
CHANNELS = tuple(prior.PROJECTIONS)
NATIVE_RANGE = np.arange(2631293400, 2631294000, dtype=np.int64)
RAW_IQ = prior.model.ROOT/'work/dec01-iq/nov27-research'
BOOTSTRAPS = 10000
BLOCK_FRAMES = 50
CONTROL_ARMS = ('ridge', 'calibrated', 'mse', 'shuffle')


def load(path):
    return json.loads(path.read_bytes())


def array_hash(values):
    return sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def runs_for(coords):
    split = np.flatnonzero(np.diff(coords) != 1)+1
    return np.split(np.arange(len(coords)), split)


def check_native(work, channel, coords, words, raw_iq):
    iq = raw_iq/f'KCBS2_20261127T061722Z_{channel}kHz_IQ.wav'
    relative = Path(f'rf-{channel}/transport/direct-slots.npz')
    projection = work/'input/radio-reproduction'/relative
    pins = prior.PROJECTIONS[channel]
    if (prior.digest(iq), prior.digest(projection)) != pins:
        raise ValueError(f'{channel} IQ or fresh receiver projection changed')
    independent = work/'receptions'/relative
    if independent.exists() and prior.digest(independent) != pins[1]:
        raise ValueError('independent full receiver reproduction differs')
    with np.load(projection, allow_pickle=False) as z:
        mask = z['direct_octet_mask'][:, :, prior.VISIBLE].all(axis=2)
        independently_received = z['direct_octets'][mask].copy()
        independently_received[:, ~prior.VISIBLE] = 0
        ids = (20*z['ticks'][:,None].astype(np.int64)+np.arange(20))[mask]
    np.testing.assert_array_equal(ids, coords)
    np.testing.assert_array_equal(words, independently_received)
    return dict(iq=iq.name, iq_sha256=pins[0], validated_native_projection_sha256=pins[1])


def verify_model(work, name, model_dir, source_hash, rows):
    fold = 3 if name in CHANNELS else SOURCES.index(name)
    source_dir = work/'input'/('fold-rf' if fold == 3 else f'fold-{fold}')
    fit_path = model_dir/f'fit-{fold}.json'
    fit = load(fit_path)
    expected_donors = set(SOURCES)-{name}
    if (fit['fold'] != fold or set(fit['donors']) != expected_donors
            or fit['protocol_sha256'] != prior.digest(HERE/'protocol.md')
            or fit['weights_sha256'] != prior.digest(model_dir/f'weights-{fold}.npz')):
        raise ValueError(f'{name}: inconsistent fitted donors or registered protocol')
    for donor,data in fit['donors'].items():
        if (data['input_sha256'] != prior.digest(source_dir/(donor+'.npz'))
                or data['pcm_file_sha256'] != prior.digest(work/'input/pcm'/(donor+'.npy'))):
            raise ValueError(f'{name}: inconsistent donor material')
    output_hash = prior.digest(model_dir/(name+'.npz'))
    if fit['predictions'][name] != dict(input_sha256=source_hash,output_sha256=output_hash,rows=rows):
        raise ValueError(f'{name}: model prediction differs from frozen fit')
    return dict(predictions_sha256=output_hash, donor_fit_receipt_sha256=prior.digest(fit_path))


def source_rows(work, name, raw_iq):
    fold = 'rf' if name in CHANNELS else str(SOURCES.index(name))
    path = work/'input'/('fold-'+fold)/(name+'.npz')
    with np.load(path, allow_pickle=False) as z:
        coords, words, obs = z['coords'], z['words'], z['observed']
        modes, bands, score_mask = z['modes'], z['bands'], z['score_mask']
        reported_runs, interior = z['runs'], z['interior']
    if (coords.dtype != np.int64 or coords.ndim != 1 or np.any(np.diff(coords)<=0) or not len(coords)
            or words.dtype != np.uint8 or words.shape != (len(coords),33) or words[:,~prior.VISIBLE].any()
            or obs.dtype != bool or not np.array_equal(obs, np.broadcast_to(prior.VISIBLE, words.shape))
            or not np.array_equal(modes, words[:,0]) or bands.shape != (len(coords),N_BANDS) or bands.dtype != np.float32):
        raise ValueError(f'{name}: invalid benchmark coordinates, direct fields or baseline bands')
    runs = runs_for(coords)
    check = np.zeros(len(coords),bool)
    for run in runs:
        check[run[2:-2]] = True
    np.testing.assert_array_equal(interior, check)
    np.testing.assert_array_equal(reported_runs, [[int(r[0]),int(r[-1])+1] for r in runs])
    selected = np.flatnonzero(score_mask)
    scope = {}
    if name in CHANNELS:
        scope = check_native(work,name,coords,words,raw_iq)
        np.testing.assert_array_equal(coords[selected], NATIVE_RANGE)
        if not interior[selected].all():
            raise ValueError('the fixed RF excerpt is missing reception context')
    else:
        np.testing.assert_array_equal(coords, np.arange(len(coords)))
        np.testing.assert_array_equal(selected, coords)
    scope.update(feature_npz_sha256=prior.digest(path), available_frames=len(coords), continuous_runs=len(runs),
                 scored_coordinate_range=[int(coords[selected[0]]),int(coords[selected[-1]])])
    return coords, modes, bands, runs, selected, scope


def render(work, name, raw_iq, models):
    coords,modes,bands,runs,selected,scope = source_rows(work,name,raw_iq)
    matrices = {'ridge':bands}
    if models is not None:
        path = models/(name+'.npz')
        with np.load(path, allow_pickle=False) as z:
            if z['coordinates'].dtype != np.int64:
                raise ValueError('expected native int64 model coordinates')
            np.testing.assert_array_equal(coords, z['coordinates'])
            np.testing.assert_array_equal(bands,z['ridge'])
            matrices.update({k:z[k] for k in ('candidate','calibrated','mse')})
        scope.update(verify_model(work,name,models,scope['feature_npz_sha256'],len(coords)))
    # Match the original RF null, including the exact mode and all available frames.
    order = np.arange(len(coords))
    rng = np.random.default_rng([20261211,4])
    for m in np.unique(modes):
        at = np.flatnonzero(modes == m)
        order[at] = rng.permutation(at)
    np.testing.assert_array_equal(modes[order], modes)
    if models is not None:
        matrices['shuffle'] = matrices['candidate'][order]
    if name in CHANNELS:
        matrices['ridge_shuffle'] = bands[order]
    rendered = {}
    for k, x in matrices.items():
        if x.dtype.kind != 'f' or x.shape != bands.shape or not np.isfinite(x).all():
            raise ValueError(f'{name} {k}: invalid spectral matrix')
        wave = np.empty((len(coords), HOP))
        for r in runs:
            wave[r] = prior.synthesize(x[r], coords[r])
        if not np.isfinite(wave).all():
            raise ValueError('nonfinite synthesized waveform')
        rounded = np.rint(wave)
        rendered[k] = dict(samples=np.clip(rounded,-32768,32767).astype('<i2'), band_hash=array_hash(x[selected].astype('<f4')),
                           peak_full_scale=float(np.max(np.abs(wave[selected]))/32768),
                           float_rms=float(np.sqrt(np.mean((wave[selected]/32768)**2))),
                           clipping_samples=int(np.count_nonzero((rounded[selected]<-32768) | (rounded[selected]>32767))))
    scope['within_mode_permuted_rows'] = int((order!=np.arange(len(coords))).sum())
    return rendered, coords, selected, scope


def frequency_errors(x, target, width, centered):
    w = np.hanning(width).astype(np.float32)
    hz = np.fft.rfftfreq(width, 1/32000)
    low = (hz>=50) & (hz<8000)
    def db(frame):
        return 20*np.log10(np.abs(np.fft.rfft(frame.astype(np.float32)*w, axis=1))+1)
    delta = (db(x)-db(target))[:,low]
    if centered:
        delta -= delta.mean(axis=1,keepdims=True)
    return np.sqrt(np.mean(delta**2,axis=1))


def centered_shape(signal, target, xrows, yrows, active):
    # Score 40 ms only where the whole analysis window fits on both timelines.
    ok = active & (xrows>0) & (yrows>0) & (xrows+1<len(signal)) & (yrows+1<len(target))
    if not np.any(ok):
        raise ValueError('no complete independent 40 ms windows')
    offsets = np.arange(2*HOP)-HOP//2
    x = signal.ravel()[(xrows[ok]*HOP)[:,None]+offsets]
    y = target.ravel()[(yrows[ok]*HOP)[:,None]+offsets]
    return float(np.mean(frequency_errors(x,y,2*HOP,True))),int(ok.sum())


def compare(rendered, coords, selected, ref, ref_indices, scope, curve):
    selected_ref = ref[ref_indices]
    active = np.sum(selected_ref.astype(np.float32)**2,axis=1) > HOP*(32768*10**(-60/20))**2
    levels = float(np.sqrt(np.mean((selected_ref.astype(float)/32768)**2)))
    arms, losses = {}, {}
    for arm, bundle in rendered.items():
        q = bundle['samples']
        evaluated = q[selected]
        loss, count = history.lsd(evaluated,selected_ref)
        row = frequency_errors(evaluated,selected_ref,HOP,False)
        if not count or count != int(active.sum()) or not np.isclose(row[active].mean(),loss,atol=1e-6,rtol=0):
            raise ValueError('framewise LSD differs from the original A1 scorer')
        shape, n_shape = centered_shape(q,ref,selected,ref_indices,active)
        arms[arm] = dict(low_band_lsd_db=loss,active_frames=count,shape_40ms_low_band_db=shape,
                active_shape_frames=n_shape,clipped_samples=bundle['clipping_samples'],
                clipped_fraction=bundle['clipping_samples']/evaluated.size,peak_full_scale=bundle['peak_full_scale'],
                candidate_float_rms_full_scale=bundle['float_rms'], reference_rms_full_scale=levels,
                float_rms_difference_db=float(20*np.log10(bundle['float_rms']/levels)),
                predicted_log_bands_sha256=bundle['band_hash'], in_memory_waveform_sha256=array_hash(evaluated),
                equivalent_extra_erasure_percent='>75' if loss>curve[-1] else float(np.interp(loss,curve,history.PERCENT)),
                meets_25_percent=bool(loss<=curve[4]))
        losses[arm] = row
    out = dict(**scope, scored_frames=len(selected), arms=arms, erasure_percent=list(history.PERCENT),
               stock_lsd_low_erasure_curve_db=curve)
    if 'candidate' in arms:
        groups = np.arange(len(selected))//BLOCK_FRAMES
        if np.any(np.diff(coords[selected]) != 1):
            raise ValueError('block bootstrap requires a contiguous evaluation interval')
        n_blocks = int(groups[-1])+1
        sizes = np.bincount(groups[active],minlength=n_blocks)
        draws=np.random.default_rng([20261231,73,n_blocks]).integers(0,n_blocks,size=(BOOTSTRAPS,n_blocks))
        denominators = sizes[draws].sum(axis=1)
        paired = {}
        for arm in CONTROL_ARMS:
            delta = losses[arm].astype(float)-losses['candidate']
            block_sums = np.bincount(groups[active], weights=delta[active], minlength=n_blocks)
            boot = block_sums[draws].sum(axis=1)/denominators
            paired[arm] = dict(reduction_lsd_db=arms[arm]['low_band_lsd_db']-arms['candidate']['low_band_lsd_db'],
                               block_ci95_db=np.quantile(boot,[.025,.975]).tolist(),
                               reduction_40ms_shape_db=arms[arm]['shape_40ms_low_band_db']-arms['candidate']['shape_40ms_low_band_db'])
        out.update(paired=paired,bootstrap_block_frames=BLOCK_FRAMES,bootstrap_blocks=n_blocks,bootstrap_draws=BOOTSTRAPS)
    return out


def heldout(work, raw_iq, models, pin, cache):
    name = pin['target']
    rendered,coords,selected,scope = render(work,name,raw_iq,models)
    target = np.load(work/'input/pcm'/(name+'.npy'),allow_pickle=False)
    if target.dtype != np.int16 or target.shape != (len(coords),HOP) or array_hash(target) != pin['decoded_pcm_sha256']:
        raise ValueError('held-out stock comparison hash differs')
    curve_file = cache/(name+'.curves.json')
    curve = holdout.curve(curve_file,name)
    if prior.digest(curve_file)!=pin['calibration_sha256'] or curve!=pin['lsd_low_erasure_curve_db']:
        raise ValueError('holdout erasure calibration differs')
    scope.update(target=name,donors=pin['donors'], stock_pcm_sha256=pin['decoded_pcm_sha256'],
                 source_audio_sha256=pin['input_sha256'], source_stream_sha256=pin['encoder_stream_sha256'],
                 calibration_file_sha256=pin['calibration_sha256'])
    result = compare(rendered,coords,selected,target,selected,scope,curve)
    original, fresh = pin['arms']['noise'], result['arms']['ridge']
    if (fresh['predicted_log_bands_sha256']!=pin['predicted_spectrum_sha256']
            or fresh['in_memory_waveform_sha256']!=original['waveform_sha256']
            or fresh['low_band_lsd_db']!=original['lsd_low_db'] or fresh['active_frames']!=original['active_frames']):
        raise ValueError(name+' failed its source-disjoint baseline match')
    result['earlier_harmonic_carrier_lsd_db'] = pin['arms']['ordered']['lsd_low_db']
    return result


def historical(work,raw_iq,models):
    forecasts = {ch:render(work,ch,raw_iq,models) for ch in CHANNELS}
    # Both independent receiver predictions and every prospective waveform now exist. Only this stage opens the ledger and programme stream.
    ids,classes,pcm,blocks,good,ref_info = history.reference()
    old = load(AIR/'receipt.json')
    harmonic = load(HARMONIC/'receipt.json')
    if ref_info!=old['historical_reference']:
        raise ValueError('November historical provenance changed')
    fixed = np.arange(history.START,history.STOP)
    np.testing.assert_array_equal(ids[fixed],NATIVE_RANGE)
    ref = pcm.reshape(-1,HOP)
    reports = {}
    for ch,(rendered,coords,selected,scope) in forecasts.items():
        pin = old['receivers'][ch]
        curve = [pin['erasure_curve_lsd_db'][str(int(n))]['mean'] for n in history.PERCENT]
        source = compare(rendered,coords,selected,ref,fixed,scope,curve)
        for arm, original in (('ridge','ordered'),('ridge_shuffle','within_mode_shuffle')):
            for key in ('predicted_log_bands_sha256','in_memory_waveform_sha256','low_band_lsd_db','active_frames','clipped_fraction'):
                if source['arms'][arm][key] != pin['arms'][original][key]:
                    raise ValueError(f'{ch} {arm}: baseline mismatch in {key}')
        reports[ch] = source
        old_carrier = harmonic['receivers'][ch]
        if (old_carrier['scored_native_coordinate_ranges_inclusive'] != [scope['scored_coordinate_range']]
                or old_carrier['arms']['baseline']['in_memory_waveform_sha256']
                != source['arms']['ridge']['in_memory_waveform_sha256']):
            raise ValueError('different observation window or baseline for historical harmonic estimate')
        source['earlier_harmonic_carrier_lsd_db'] = old_carrier['arms']['ordered']['low_band_lsd_db']
    history.erasure_curves(blocks,good,pcm,reports,{ch:fixed for ch in reports})
    for ch, source in reports.items():
        if not source['strictly_increasing_calibration'] or source['erasure_curve_lsd_db']!=old['receivers'][ch]['erasure_curve_lsd_db']:
            raise ValueError(ch+' full-history stock erasure calibration changed')
    return reports,ref_info


def score(work,output,raw_iq,cache,models):
    pins = load(HARMONIC/'holdout-result.json')['folds']
    if tuple(r['target'] for r in pins) != SOURCES:
        raise ValueError('unexpected public holdouts')
    folds = {}
    for pin in pins:
        name = pin['target']
        folds[name] = heldout(work,raw_iq,models,pin,cache)
        print('Verified public holdout '+name,flush=True)
    radio,info = historical(work,raw_iq,models)
    report = dict(folds=folds,receivers=radio,historical_reference=info,primary_khz=3205,
                  original_broadcast_benchmark_sha256=prior.digest(AIR/'receipt.json'),
                  original_holdout_benchmark_sha256=prior.digest(HARMONIC/'holdout-result.json'),
                  scorer_sha256=prior.digest(Path(__file__)),protocol_sha256=prior.digest(HERE/'protocol.md'))
    if models is not None:
        paired = {k:np.array([folds[s]['paired'][k]['reduction_lsd_db'] for s in SOURCES]) for k in CONTROL_ARMS}
        median = {k:float(np.median(v)) for k,v in paired.items()}
        primary = radio['3205']['paired']
        report.update(holdout_median_paired_lsd_reduction_db=median,
                material_gain=bool(min(paired['ridge'])>0 and median['ridge']>=.1 and primary['ridge']['reduction_lsd_db']>=.1),
                beats_both_shape_controls=bool(all(median[k]>=.1 and primary[k]['reduction_lsd_db']>=.1 for k in ('mse','calibrated'))),
                primary_reaches_25_percent=radio['3205']['arms']['candidate']['meets_25_percent'],
                holdouts_reaching_25_percent=sum(f['arms']['candidate']['meets_25_percent'] for f in folds.values()))
    with output.open('x') as out:
        json.dump(report,out,allow_nan=False,indent=2)
        out.write('\n')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--models',type=Path,required=True,help='directory containing frozen fits and all held-out and RF predictions')
    p.add_argument('--iq',type=Path,default=RAW_IQ)
    p.add_argument('--a1',type=Path,default=prior.model.BASELINE)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        score(a.work,a.output,a.iq,a.a1,a.models)
