"""Score held-out acoustic envelopes on verified A1 speech carriers and noise phase."""
import argparse
from functools import partial
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
FUSION = ACOUSTICS / 'voiced-pitch/trajectory/band-fusion'
sys.path.insert(0, str(FUSION))
spec = importlib.util.spec_from_file_location('registered_band_fusion', FUSION/'score.py')
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)
causal = fusion.causal
PROTOCOL = '0bddefbf442cf72cdaf398ba3141fed37be9847f38f3504a705e02b1aebf225c'
DEFAULT_BANDS = fusion.ROOT/'work/dec02-pitch/trajectory/band-fusion/bands'


def load(path):
    return json.loads(path.read_bytes())


def write_json(path, data):
    with path.open('x') as target:
        json.dump(data, target, indent=2, allow_nan=False)
        target.write('\n')


def check_protocol():
    if causal.file_hash(HERE/'waveform-protocol.md') != PROTOCOL:
        raise ValueError('waveform scoring protocol mismatch')


def source_inputs(ref, bands_dir):
    directory = fusion.CACHE/ref['source']
    stream, pcm_file = directory/'speech.192', directory/'clean.pcm'
    if causal.file_hash(stream) != ref['stream_sha256'] or causal.file_hash(pcm_file) != ref['stock_pcm_sha256']:
        raise ValueError('unexpected held-out encoder or normal-delay stock PCM')
    words = causal.direct_words(stream)
    pcm = np.fromfile(pcm_file, '<i2')
    bands = np.load(bands_dir/(ref['source']+'.npy'), allow_pickle=False)
    if (not len(words) or words[:, ~causal.VISIBLE].any() or len(pcm) != 640*len(words)
            or bands.shape != (len(words), 32) or fusion.band_hash(bands) != ref['predicted_band_sha256']):
        raise ValueError('unexpected direct source or baseline spectral predictions')
    return words, pcm, bands


def render_carriers(work):
    previous = load(ACOUSTICS/'pulse-lpc-waveform/voiced/result.json')['folds']
    refs = load(ACOUSTICS/'speech-endpoint-control/receipt.json')['folds']
    published = load(FUSION/'result.json')['folds']
    work.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as scratch:
        native_render = causal.native_render(Path(scratch))
        training = [causal.prepare(row, i, fusion.CACHE, fusion.TRACES) for i, row in enumerate(refs)]
        for i, source in enumerate(training):
            ref = published[i]
            if source.name != ref['source'] or any(ref[key] != val for key, val in source.hashes.items()):
                raise ValueError('stock inputs differ from earlier development controls')
            words = causal.direct_words(fusion.CACHE/source.name/'speech.192')
            eligible = np.isin(words[:, 0] & 0xfc, (0x50, 0x98, 0x58))
            np.testing.assert_array_equal(np.flatnonzero(eligible), source.slots)
            filters = np.zeros((len(words), 4, 17))
            filters[:, :, 0] = 1
            # Target features depend only on direct words. Stock filters for training come from the other folds.
            donors = [d for d in training if d.name != source.name]
            filters[eligible] = causal.predict(donors, source.features)
            excitation, _ = fusion.trajectory.drive(words, i, previous[i])
            signal = native_render(excitation['ordered'], filters)
            carrier = resample_poly(lfilter([1.], [1., -.68], signal), 5, 2)
            if causal.wave_hash(carrier) != ref['carrier_sha256']['ordered']:
                raise ValueError('frozen VOICED carrier hash differs on '+source.name)
            with (work/(source.name+'.npz')).open('xb') as target:
                np.savez(target, carrier=carrier, eligible=eligible)


def measure(wave, pcm, ordinal, calibration):
    if wave.shape != pcm.shape or not np.isfinite(wave).all():
        raise ValueError('invalid whole-source waveform')
    np.random.seed(20261206+ordinal)
    estoi = float(causal.stoi(pcm.astype(float), wave, 32000, extended=True))
    curve = np.array(calibration['mean_estoi'])
    erasures = np.array(calibration['percent_erased'])
    if np.any(np.diff(curve) >= 0) or np.any(np.diff(erasures) <= 0):
        raise ValueError('nonmonotone source erasure calibration')
    equivalent = '>75' if estoi < curve[-1] else float(np.interp(estoi, curve[::-1], erasures[::-1]))
    rms = float(np.sqrt(np.mean(np.square(wave/32768))))
    reference_rms = float(np.sqrt(np.mean(np.square(pcm.astype(float)/32768))))
    over = int(np.sum(np.abs(wave) > 32768))
    return dict(estoi=estoi, equivalent_erasure_percent=equivalent, waveform_sha256=causal.wave_hash(wave),
                samples=len(wave), peak_full_scale=float(np.abs(wave).max()/32768),
                above_full_scale=over, fraction_above_full_scale=over/len(wave), rms_full_scale=rms,
                rms_difference_from_reference_db=float(20*np.log10(rms/reference_rms)))


def synthesize(bands, carrier, eligible, ordinal, pcm, calibration, clean_bands):
    if bands.shape != clean_bands.shape or not np.isfinite(bands).all():
        raise ValueError('invalid finite acoustic-band timeline')
    outputs, energy = fusion.synthesize(bands, carrier, eligible, ordinal)
    evaluate = partial(measure, pcm=pcm, ordinal=ordinal, calibration=calibration)
    # Remove frame level before measuring spectral-shape RMSE in natural log-amplitude units.
    diff = bands.astype(float) - clean_bands
    diff -= diff.mean(axis=1, keepdims=True)
    return dict(band_f32_sha256=fusion.band_hash(bands), log_band_range=[float(np.min(bands)),float(np.max(bands))],
                spectral_shape_rmse_db=float(20/np.log(10)*np.sqrt(np.mean(diff**2))),
                normalized=evaluate(outputs['normalized']), noise=evaluate(outputs['noise']), energy_check=energy)


def score_one(ref, ordinal, cache, models, bands_dir, calibration):
    name = ref['source']
    words, pcm, baseline = source_inputs(ref, bands_dir)
    visible = np.isin(words[:, 0] & 0xfc, (0x50, 0x98, 0x58))
    with np.load(cache/(name+'.npz'), allow_pickle=False) as archive:
        carrier, eligible = archive['carrier'], archive['eligible']
    if (carrier.shape != pcm.shape or carrier.dtype != np.float64 or eligible.dtype != np.bool_
            or not np.array_equal(eligible, visible) or int(eligible.sum()) != ref['eligible_frames']
            or causal.wave_hash(carrier) != ref['carrier_sha256']['ordered']):
        raise ValueError('cached source carrier or timing changed')
    clean_bands = fusion.spectral.spectral_labels(pcm)
    estimates = {'augmented_ridge': baseline}
    record = dict(source=name, stream_sha256=ref['stream_sha256'], stock_pcm_sha256=ref['stock_pcm_sha256'],
                  ordered_carrier_sha256=ref['carrier_sha256']['ordered'], frames=len(words), eligible_frames=int(eligible.sum()))
    if models is not None:
        model_path = models/(name+'.npz')
        with np.load(model_path, allow_pickle=False) as inputs:
            for arm in ('intelligibility', 'mse'):
                bands = inputs[arm]
                if bands.dtype.kind != 'f' or bands.shape != baseline.shape or not np.isfinite(bands).all():
                    raise ValueError(f'invalid {arm} band matrix for {name}')
                estimates[arm] = bands
        record['input_npz_sha256'] = causal.file_hash(model_path)
        perm = causal.permutations(words[:, 0], ordinal, 764)
        estimates['intelligibility_shuffled'] = estimates['intelligibility'][perm]
        estimates['reference_bands'] = clean_bands
        record['shuffled_rows_moved'] = int(np.sum(perm != np.arange(len(perm))))
        record['shuffle_order_sha256'] = sha256(perm.astype('<i8').tobytes()).hexdigest()
    record['arms'] = {}
    for arm, bands in estimates.items():
        metrics = synthesize(bands, carrier, eligible, ordinal, pcm, calibration, clean_bands)
        if arm == 'augmented_ridge':
            for method, previous in (('normalized','ordered_normalized'),('noise','noise')):
                old = ref['arms'][previous]
                if (metrics[method]['waveform_sha256'] != old['wave_sha256']
                        or abs(metrics[method]['estoi']-old['estoi']) > 1e-10):
                    raise ValueError('previous baseline waveform or eSTOI changed on '+name)
        record['arms'][arm] = metrics
    return record


def run(cache, output, bands, models=None):
    check_protocol()
    published = load(FUSION/'result.json')
    calibration = load(ACOUSTICS/'speech-calibration.json')
    folds = []
    for i, (ref, curve) in enumerate(zip(published['folds'], calibration, strict=True)):
        if ref['source'] != curve['target']:
            raise ValueError('reference and calibration order differ')
        folds.append(score_one(ref, i, cache, models, bands, curve))
        print(f"Scored {ref['source']}", flush=True)
    scores = {arm:{carrier:np.array([f['arms'][arm][carrier]['estoi'] for f in folds]) for carrier in ('normalized','noise')}
              for arm in folds[0]['arms']}
    median = {arm:{k:float(np.median(vals)) for k,vals in controls.items()} for arm,controls in scores.items()}
    if abs(median['augmented_ridge']['normalized']-published['median_estoi']['ordered_normalized']) > 1e-10:
        raise ValueError('published four-source median changed')
    result = dict(protocol_sha256=PROTOCOL, scorer_sha256=causal.file_hash(Path(__file__)),
                  reference_fusion_sha256=causal.file_hash(FUSION/'result.json'), folds=folds, median_estoi=median)
    if models is not None:
        comparisons = {base:{k:scores['intelligibility'][k]-scores[base][k] for k in scores[base]}
                       for base in ('mse', 'augmented_ridge', 'intelligibility_shuffled')}
        result['median_paired_estoi_gain'] = {base:{k:float(np.median(v)) for k,v in d.items()} for base,d in comparisons.items()}
        levels = [f['arms']['intelligibility']['normalized'] for f in folds]
        result['a1_material_conditions_met'] = bool(
            np.all(comparisons['augmented_ridge']['normalized'] > 0)
            and all(np.median(comparisons[k]['normalized']) >= .020 for k in ('augmented_ridge','mse'))
            and all(abs(row['rms_difference_from_reference_db']) <= 6
                    and row['fraction_above_full_scale'] < .01 for row in levels))
        result['reaches_roadmap_speech_scores'] = bool(median['intelligibility']['normalized'] >= .60 and
                                                      scores['intelligibility']['normalized'][0] >= .60)
    write_json(output, result)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='action', required=True)
    for name in ('prepare','baseline','score'):
        cmd = commands.add_parser(name)
        cmd.add_argument('cache', type=Path)
        if name == 'score':
            cmd.add_argument('models', type=Path)
        cmd.add_argument('output', type=Path)
        cmd.add_argument('--bands', type=Path, default=DEFAULT_BANDS, help='frozen augmented-ridge band matrices')
    args = p.parse_args()
    with threadpool_limits(limits=1):
        check_protocol()
        if args.action == 'prepare':
            render_carriers(args.cache)
        run(args.cache, args.output, args.bands, getattr(args, 'models', None))
