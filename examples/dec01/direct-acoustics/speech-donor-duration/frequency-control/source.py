"""Offline frequency substitutions in the frozen, calibrated speech vocoder on one known reference."""

import argparse
from hashlib import sha256
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
DURATION = HERE.parent
ACOUSTICS = DURATION.parent
FREQUENCY_LIMITS_HZ = (500, 1500, 4000)
SLICES = ((0,5), (5,12), (12,19), (19,32))
PROTOCOL_SHA256 = 'a1949453b5cb4bc7e85f0e8c1d910885587dd3473281e8dbae6a987715cb0947'


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


duration = module('registered_duration_scoring', DURATION / 'score.py')
labels = module('registered_reference_mels', ACOUSTICS / 'speech-bound-features/labels.py')
a1, seoul, level = duration.a1, duration.seoul, duration.level
DEFAULT_WORK = duration.CACHE / 'speech-donor-duration'
SOURCES = tuple(row['source'] for row in a1.load(DURATION/'results.json')['sources'])


def band_hash(bands):
    return sha256(np.ascontiguousarray(bands, dtype='<f4').tobytes()).hexdigest()


def derive_conditions(prediction, truth):
    """Bit i supplies the reference log magnitudes of the complete i-th region."""
    for mask in range(16):
        bands = prediction.copy()
        for bit,(start,stop) in enumerate(SLICES):
            if mask & (1 << bit):
                bands[:,start:stop] = truth[:,start:stop]
        yield f'mask_{mask:02d}', bands
    pred64, true64 = prediction.astype(float), truth.astype(float)
    for percent in (25,50,75):
        alpha = percent / 100
        yield f'mix_{percent}', ((1-alpha)*pred64 + alpha*true64).astype(np.float32)


def evaluate_arm(bands, truth, carrier, eligible, fold, gain, pcm, seed, original_error):
    """Use the original renderer and its native FFT phases unchanged in all arms."""
    wave = a1.fusion.synthesize(bands, carrier, eligible, fold)[0]['normalized']
    scaled = wave * gain
    rounded = np.rint(scaled)
    integer = np.clip(rounded, -32767, 32767).astype('<i2')
    raw_stats = level.metrics(wave,pcm,seed)
    delivered = level.metrics(integer,pcm,seed)
    reference_rms = delivered['reference_rms_full_scale']
    calibrated_rms = float(np.sqrt(np.mean((scaled / 32768)**2)))
    error = float(np.sum((bands.astype(float) - truth)**2))
    over = int(np.count_nonzero(np.abs(scaled)>32768))
    saturated = int(np.count_nonzero(np.abs(rounded)>32767))
    remaining = error / original_error
    return dict(unscaled_estoi=raw_stats['estoi'], pcm16_estoi=delivered['estoi'],
                bands_sha256=band_hash(bands), unscaled_waveform_sha256=a1.causal.wave_hash(wave),
                calibrated_float_sha256=a1.causal.wave_hash(scaled),
                pcm_s16le_sha256=sha256(integer.tobytes()).hexdigest(), samples=len(wave),
                duration_exact=len(wave)==len(pcm), log_squared_error_sum=error,
                log_mse=error/bands.size, remaining_error_fraction=remaining,
                corrected_error_fraction=1-remaining, unscaled_rms_difference_db=raw_stats['rms_difference_db'],
                unscaled_peak_full_scale=raw_stats['peak_full_scale'], unscaled_above_full_scale=raw_stats['above_full_scale'],
                calibrated_rms_difference_db=float(20*np.log10(calibrated_rms/reference_rms)),
                calibrated_peak_full_scale=float(np.abs(scaled).max()/32768),
                calibrated_above_full_scale=over, calibrated_fraction_above_full_scale=over/len(pcm),
                pcm_rms_difference_db=delivered['rms_difference_db'], pcm_peak_full_scale=delivered['peak_full_scale'],
                pcm_saturated_samples=saturated, pcm_saturation_fraction=saturated/len(pcm),
                pcm_rail_samples=int(np.count_nonzero(np.abs(integer.astype(np.int32))==32767)))


def verify_endpoints(arms, candidate_pin, reference_pin, population):
    baseline, oracle = arms['mask_00'], arms['mask_15']
    for current, previous in (('bands_sha256','predicted_bands_sha256'),
                              ('unscaled_waveform_sha256','unscaled_waveform_sha256'),
                              ('calibrated_float_sha256','raw_float64_sha256'),
                              ('pcm_s16le_sha256','pcm_s16le_sha256'), ('samples','pcm_sample_count'),
                              ('calibrated_above_full_scale','raw_above_full_scale'),
                              ('pcm_saturated_samples','pcm_saturated_samples')):
        if baseline[current]!=candidate_pin[previous]:
            raise ValueError('candidate endpoint differs in '+current)
    if abs(baseline['pcm16_estoi']-candidate_pin['pcm16_estoi'])>1e-10:
        raise ValueError('candidate PCM16 eSTOI differs from the published recording')
    if population == 'a1':
        spectral = reference_pin['arms']['reference_bands']
        if oracle['bands_sha256']!=spectral['band_f32_sha256']:
            raise ValueError('reference band hash differs from the original A1 scorer')
        old = spectral['normalized']
        digest = old['waveform_sha256']
    else:
        old = reference_pin['arms']['true_bands']
        digest = old['wave_sha256']
    if oracle['unscaled_waveform_sha256'] != digest or abs(oracle['unscaled_estoi']-old['estoi'])>1e-10:
        raise ValueError('full-reference uncalibrated endpoint differs from original carrier benchmark')
    if baseline['remaining_error_fraction']!=1 or oracle['log_squared_error_sum']!=0:
        raise ValueError('incorrect endpoints of the spectral substitution')


def evaluate(name, work):
    if name not in SOURCES:
        raise ValueError('source outside the eight registered recordings')
    if seoul.digest(HERE/'protocol.md') != PROTOCOL_SHA256:
        raise ValueError('frequency comparison protocol differs from the registration')
    candidate_file = DURATION/'results.json'
    row, = [r for r in a1.load(candidate_file)['sources'] if r['source']==name]
    population, fold = row['population'], row['calibration_fold']
    ordinal = fold if population=='a1' else seoul.SPEAKERS.index(name)
    seed = (20261206 if population=='a1' else 20261202) + ordinal
    old_receipt = duration.PRIOR / ('a1-waveform.json' if population=='a1' else 'seoul-waveform.json')
    old = a1.load(old_receipt)['folds'][ordinal]
    if name != old['source' if population=='a1' else 'speaker']:
        raise ValueError('old reference and source differ')
    args = SimpleNamespace(original_work=duration.CACHE/'intelligibility-training',
                           iq_root=duration.CACHE/'korean-word-wave',
                           carrier_model=duration.CACHE/'partial-speech-rf/model.npz')
    if seoul.digest(args.carrier_model) != a1.load(ACOUSTICS/'partial-speech-rf/model.json')['model_sha256']:
        raise ValueError('different English donor carrier model')
    _,carrier,eligible,_,info = duration.conditions(row,fold,old,args)
    if (info['carrier_sha256']!=row['carrier_sha256'] or info['carrier_eligible_frames']!=row['carrier_eligible_frames']):
        raise ValueError('ordered carrier differs from the original candidate')
    path = Path(work)/'out'/(name+'.npz')
    if seoul.digest(path)!=row['predictions_sha256']:
        raise ValueError('new candidate differs from the frozen donor-duration fit')
    with np.load(path,allow_pickle=False) as archive:
        prediction = archive['candidate']
    if (prediction.shape!=(row['frames'],32) or prediction.dtype!=np.float32 or not np.isfinite(prediction).all()
            or band_hash(prediction)!=row['arms']['candidate']['predicted_bands_sha256']):
        raise ValueError('candidate mel inputs differ from prior evaluation')

    # No reference is opened until the frozen prediction and ordered IQ or A1 carrier have been verified.
    truth = labels.load_mel(name,len(prediction),evaluation=True)
    label_pin = a1.load(ACOUSTICS/'speech-bound-features/results.json')['sources'][name]['target_sha256']
    if band_hash(truth) != label_pin:
        raise ValueError('target mel magnitudes differ from the independently pinned spectral study')
    if population=='a1':
        pcm_file = a1.fusion.CACHE/name/'clean.pcm'
        if seoul.digest(pcm_file)!=row['scored_stock_pcm_sha256']:
            raise ValueError('unexpected A1 PCM scoring reference')
        pcm = np.fromfile(pcm_file,'<i2')
    else:
        pcm = level.stock_seoul_pcm(name,old)
    pcm_digest = sha256(pcm.tobytes()).hexdigest()
    if pcm_digest!=row['scored_stock_pcm_sha256'] or len(pcm)!=640*len(truth):
        raise ValueError('wrong score interval or reference sample content')
    centers_hz = 700*np.expm1(np.log(10)*a1.fusion.spectral.CENTERS/2595)
    group = np.searchsorted(FREQUENCY_LIMITS_HZ,centers_hz,side='right')
    np.testing.assert_array_equal(group,np.repeat(np.arange(4),[end-start for start,end in SLICES]))
    error = float(np.sum((prediction.astype(float)-truth)**2))
    if not np.isfinite(error) or error<=0:
        raise ValueError('registration requires a finite nonzero starting mel error')
    arms = {key:evaluate_arm(bands,truth,carrier,eligible,fold,row['gain'],pcm,seed,error)
            for key,bands in derive_conditions(prediction,truth)}
    verify_endpoints(arms,row['arms']['candidate'],old,population)
    return dict(source=name,population=population,frames=len(prediction),samples=len(pcm),gain=row['gain'],
                calibration_fold=fold,estoi_seed=seed,protocol_sha256=PROTOCOL_SHA256,source_sha256=seoul.digest(Path(__file__)),
                candidate_receipt_sha256=seoul.digest(candidate_file),reference_receipt_sha256=seoul.digest(old_receipt),
                prediction_file_sha256=row['predictions_sha256'],carrier_sha256=info['carrier_sha256'],
                scored_stock_pcm_sha256=pcm_digest,band_centers_hz=centers_hz.tolist(),
                region_band_ranges=[list(pair) for pair in SLICES],arms=arms)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name',choices=SOURCES)
    parser.add_argument('--work',type=Path,default=DEFAULT_WORK)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        result = evaluate(args.name,args.work)
    a1.write_json(args.output,result)
