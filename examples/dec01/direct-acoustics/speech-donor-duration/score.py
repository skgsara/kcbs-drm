"""Score frozen speech spectra on the original IQ carrier and symmetric PCM16 playback."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import warnings

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'intelligibility-training'
sys.path.insert(0, str(PRIOR))
import level_score as level

a1, seoul = level.a1, level.seoul
ROOT = seoul.ROOT
CACHE = ROOT / 'work/dec02-spectrum'
ARMS = ('prior', 'matched', 'candidate', 'shuffled')
BLOCK_SAMPLES = 5 * 32000
DRAWS = 10000


def conditions(source, fold, reference, args):
    """Obtain the original pulse carrier and old spectrum without reading target PCM."""
    name = source['source']
    if source['population'] == 'a1':
        bands, carrier, eligible = level.a1_wave(args.original_work, reference)
        stream = a1.fusion.CACHE / name / 'speech.192'
        if seoul.digest(stream) != reference['stream_sha256']:
            raise ValueError('changed registered A1 source: '+name)
        modes = a1.causal.direct_words(stream)[:, 0]
        info = dict(stock_pcm_sha256=reference['stock_pcm_sha256'], stream_sha256=reference['stream_sha256'])
    else:
        native = args.iq_root / name
        if seoul.digest(native / 'challenge.wav') != reference['iq_sha256']:
            raise ValueError('different source IQ for ' + name)
        bands, carrier, eligible = level.seoul_wave(args.original_work, args.iq_root, args.carrier_model, reference)
        _, words = seoul.read_test_projection(native / 'rx/native')
        modes = words[:len(bands), 0]
        info = dict(iq_sha256=reference['iq_sha256'], direct_projection_sha256=reference['projection_sha256'],
                    original_240s_stock_pcm_sha256=reference['original_240s_stock_pcm_sha256'])
    if not np.isfinite(carrier).all() or len(carrier) != len(bands)*640:
        raise ValueError('invalid original carrier for ' + name)
    info.update(carrier_sha256=a1.causal.wave_hash(carrier), carrier_eligible_frames=int(eligible.sum()),
                frames=len(bands), calibration_fold=fold, gain=source['gain'])
    return bands, carrier, eligible, modes, info


def predictions(args, name, fold, original, donors, modes):
    folder = args.work / 'out'
    fit_path = folder / f'fold-{fold}.json'
    pred_path = folder / (name + '.npz')
    meta = a1.load(fit_path)
    old_fit = a1.load(args.original_work / 'models' / f'fold-{fold}.json')
    if (meta['fold'] != fold or meta['target'] != old_fit['target']
            or set(meta['donors']) != set(donors)
            or meta['protocol_sha256'] != seoul.digest(HERE / 'protocol.md')
            or meta['previous_weights_sha256'] != old_fit['weights_sha256']
            or meta['new_weights_sha256'] != seoul.digest(folder / f'weights-{fold}.npz')):
        raise ValueError(f'changed training receipt, weights, donor roster or protocol for {name}')
    receipt = meta['predictions'][name]
    if receipt['sha256'] != seoul.digest(pred_path) or receipt['frames'] != len(original):
        raise ValueError('changed prediction file for ' + name)
    with np.load(pred_path, allow_pickle=False) as archive:
        bands = {arm: archive[arm] for arm in ARMS}
    for arm,b in bands.items():
        if b.dtype != np.float32 or b.shape != original.shape or not np.isfinite(b).all():
            raise ValueError(f'{name}/{arm}: expected finite float32[N,32] bands')
    np.testing.assert_array_equal(original, bands['prior'])
    order = np.arange(len(modes))
    rng = np.random.default_rng([20261206,93,fold])
    for mode in np.unique(modes):
        selected = np.flatnonzero(modes == mode)
        order[selected] = rng.permutation(selected)
    np.testing.assert_array_equal(bands['candidate'][order], bands['shuffled'])
    return bands, dict(fit_receipt_sha256=seoul.digest(fit_path), predictions_sha256=receipt['sha256'])


def render(bands, carrier, eligible, fold, gain):
    wave = a1.fusion.synthesize(bands, carrier, eligible, fold)[0]['normalized']
    raw = wave * gain
    if not np.isfinite(raw).all() or not raw.size:
        raise ValueError('invalid calibrated waveform')
    rounded = np.rint(raw)
    pcm = np.clip(rounded, -32767, 32767).astype('<i2')
    count = int(np.count_nonzero(np.abs(raw) > 32768))
    saturated = int(np.count_nonzero(np.abs(rounded) > 32767))
    buf = BytesIO()
    wavfile.write(buf, 32000, pcm)
    return pcm, dict(unscaled_waveform_sha256=a1.causal.wave_hash(wave), raw_float64_sha256=a1.causal.wave_hash(raw),
                     raw_rms_full_scale=float(np.sqrt(np.mean((raw/32768)**2))),
                     raw_peak_full_scale=float(np.abs(raw).max()/32768), raw_above_full_scale=count,
                     raw_fraction_above_full_scale=count / len(pcm), raw_below_one_percent=count / len(pcm) < .01,
                     pcm_saturated_samples=saturated, pcm_saturation_fraction=saturated / len(pcm),
                     pcm_rail_samples=int(np.count_nonzero(np.abs(pcm.astype(np.int32)) == 32767)),
                     predicted_bands_sha256=sha256(bands.astype('<f4',copy=False).tobytes()).hexdigest(),
                     pcm_s16le_sha256=sha256(pcm.tobytes()).hexdigest(), wav_sha256=sha256(buf.getvalue()).hexdigest())


def chunk_scores(pcm, rendered, seed):
    """Nonoverlapping complete five-second windows. Mark insufficient speech as unscorable."""
    scores = []
    for t in range(len(pcm) // BLOCK_SAMPLES):
        selected = slice(t*BLOCK_SAMPLES, (t+1)*BLOCK_SAMPLES)
        with warnings.catch_warnings():
            warnings.filterwarnings('error', message='Not enough STFT frames.*', category=RuntimeWarning)
            np.random.seed(seed+t)
            try:
                value = a1.causal.stoi(pcm[selected].astype(float), rendered[selected].astype(float), 32000, extended=True)
            except RuntimeWarning as warn:
                if not str(warn).startswith('Not enough STFT frames'):
                    raise
                value = None
        scores.append(None if value is None or not np.isfinite(value) else float(value))
    return scores


def paired_chunks(rows, fold):
    result = {}
    values = {key:np.asarray(row['five_second_estoi'], dtype=float) for key,row in rows.items()}
    for arm in ('prior', 'matched', 'shuffled'):
        delta = values['candidate'] - values[arm]
        good = np.isfinite(delta)
        observed = delta[good]
        lo_hi = None
        if len(observed) >= 2:
            rng = np.random.default_rng([20270104, fold, len(observed)])
            samples = rng.choice(observed, (DRAWS,len(observed)), replace=True).mean(axis=1)
            lo_hi = np.quantile(samples,[.025,.975]).tolist()
        result[arm] = dict(valid_chunk_count=int(good.sum()), total_complete_chunks=len(good),
                           mean_paired_chunk_estoi_gain=float(observed.mean()) if len(observed) else None,
                           chunk_mean_bootstrap_ci95=lo_hi, bootstrap_draws=DRAWS if lo_hi else 0,
                           whole_pcm16_estoi_gain=rows['candidate']['pcm16_estoi'] - rows[arm]['pcm16_estoi'])
    return result


def verify_original(result, pin):
    pcm, raw = pin['delivered_pcm16'], pin['calibrated_float']
    for field, archived in (
        ('unscaled_waveform_sha256',pin['unscaled_waveform_sha256']), ('raw_float64_sha256',raw['waveform_float64_sha256']),
        ('wav_sha256',pcm['wav_sha256']), ('pcm_s16le_sha256',pcm['pcm_s16le_sha256']),
        ('pcm_saturated_samples',pcm['saturated_samples']), ('pcm_rail_samples',pcm['amplitude_rail_samples']),
        ('raw_above_full_scale',raw['above_full_scale']), ('pcm_sample_count',pcm['sample_count'])):
        if result[field] != archived:
            raise ValueError(f'{pin["source"]}: original {field} differs from published calibration')
    for field,archived in (('pcm16_estoi',pcm['estoi']), ('pcm_rms_difference_db',pcm['rms_difference_db']),
                           ('raw_rms_difference_db',raw['rms_difference_db']),('raw_peak_full_scale',raw['peak_full_scale'])):
        if abs(result[field]-archived) > 1e-10:
            raise ValueError(f'{pin["source"]}: original {field} differs from published calibration')


def evaluate(args, source, pin, ordinal, donors):
    name = source['source']
    fold = source['calibration_fold']
    seed = (20261206+fold) if source['population']=='a1' else (20261202+ordinal)
    original,carrier,eligible,modes,info = conditions(source, fold, pin, args)
    bands = {'prior':original}
    if not args.prior_only:
        bands, inputs = predictions(args, name, fold, original, donors, modes)
        info.update(inputs)
    renders = {arm:render(values,carrier,eligible,fold,source['gain']) for arm,values in bands.items()}
    # All prospective sounds for this source are finalized before loading its scoring reference.
    if source['population']=='a1':
        source_path = a1.fusion.CACHE / name / 'clean.pcm'
        if seoul.digest(source_path) != pin['stock_pcm_sha256']:
            raise ValueError('wrong stock reference for ' + name)
        ref = np.fromfile(source_path, '<i2')
    else:
        ref = level.stock_seoul_pcm(name, pin)
    arms = {}
    for arm,(pcm,record) in renders.items():
        playback = level.metrics(pcm, ref, seed)
        raw_level = float(20*np.log10(record['raw_rms_full_scale']/playback['reference_rms_full_scale']))
        record.update(pcm16_estoi=playback['estoi'], pcm_sample_count=len(pcm),
                      pcm_rms_difference_db=playback['rms_difference_db'], pcm_rms_within_6_db=playback['rms_within_6_db'],
                      stock_rms_full_scale=playback['reference_rms_full_scale'], raw_rms_difference_db=raw_level,
                      raw_rms_within_6_db=bool(abs(raw_level)<=6), duration_exact=len(ref)==len(pcm),
                      five_second_estoi=chunk_scores(ref,pcm,seed))
        arms[arm] = record
    verify_original(arms['prior'], source)
    info.update(source=name,population=source['population'],arms=arms,scored_stock_pcm_sha256=sha256(ref.tobytes()).hexdigest(),
                incomplete_tail_seconds=(len(ref)%BLOCK_SAMPLES)/32000)
    if not args.prior_only:
        info['paired'] = paired_chunks(arms, fold)
    return info


def summarize(rows):
    by_source = {row['source']:row for row in rows}
    primary = by_source['librivox-ko-hyun-01']
    seoul_rows = [by_source[s] for s in seoul.SPEAKERS]
    compare = lambda r,k: r['paired'][k]['whole_pcm16_estoi_gain']
    medians = {arm:float(np.median([compare(r,arm) for r in seoul_rows])) for arm in ('prior','matched','shuffled')}
    guards = {r['source']:all((a['duration_exact'],a['raw_below_one_percent'],a['raw_rms_within_6_db'],a['pcm_rms_within_6_db']))
              for r in rows for a in [r['arms']['candidate']]}
    gates = dict(korean_at_least_001_vs_prior=compare(primary,'prior') >= .010,
                 korean_at_least_001_vs_matched=compare(primary,'matched') >= .010,
                 seoul_median_at_least_001_vs_prior=medians['prior'] >= .010,
                 seoul_median_at_least_001_vs_matched=medians['matched'] >= .010,
                 seoul_at_least_three_positive_vs_prior=sum(compare(r,'prior')>0 for r in seoul_rows)>=3,
                 five_korean_candidate_duration_and_level_guards=all(guards[r['source']] for r in [primary,*seoul_rows]))
    result = dict(median_seoul_estoi={k:float(np.median([r['arms'][k]['pcm16_estoi'] for r in seoul_rows])) for k in ARMS},
                  median_paired_seoul_gain=medians,individual_candidate_guards=guards,gates=gates,
                  passes_engineering_gate=all(gates.values()),korean_target_060=primary['arms']['candidate']['pcm16_estoi']>=.60)
    a1rows = [r for r in rows if r['population']=='a1']
    if len(a1rows)==4:
        result['a1_median_estoi'] = {k:float(np.median([r['arms'][k]['pcm16_estoi'] for r in a1rows])) for k in ARMS}
        result['a1_median_paired_gain'] = {k:float(np.median([compare(r,k) for r in a1rows])) for k in ('prior','matched','shuffled')}
        result['a1_sources_above_prior'] = sum(compare(r,'prior')>0 for r in a1rows)
        result['a1_median_reaches_060'] = result['a1_median_estoi']['candidate'] >= .60
        result['a1_packaging_performance_gate'] = (result['a1_sources_above_prior'] >= 3
                and all(result['a1_median_paired_gain'][k]>0 for k in ('prior','matched')))
    return result


def main(args):
    published = a1.load(PRIOR / 'calibrated-receipt.json')
    old_a1, old_seoul = PRIOR/'a1-waveform.json', PRIOR/'seoul-waveform.json'
    checks = ((PRIOR/'calibration.json','calibration_sha256'), (old_a1,'a1_endpoint_sha256'), (old_seoul,'seoul_endpoint_sha256'))
    if any(seoul.digest(path)!=published[key] for path,key in checks):
        raise ValueError('published carrier, calibration or source comparison changed')
    if seoul.digest(args.carrier_model) != a1.load(HERE.parent/'partial-speech-rf/model.json')['model_sha256']:
        raise ValueError('changed original English-only carrier model')
    gains = [r['gain'] for r in a1.load(PRIOR/'calibration.json')['folds']]
    rows = []
    for source in published['sources']:
        name,fold = source['source'],source['calibration_fold']
        if fold and not args.all_a1:
            continue
        if gains[fold] != source['gain']:
            raise ValueError('different donor gain')
        if source['population']=='a1':
            pin = a1.load(old_a1)['folds'][fold]
            if pin['source']!=name:
                raise ValueError('incorrect A1 source order')
            ordinal=fold
        else:
            ordinal=seoul.SPEAKERS.index(name)
            pin=a1.load(old_seoul)['folds'][ordinal]
            if pin['speaker']!=name:
                raise ValueError('incorrect Seoul speaker order')
        donors = a1.load(args.original_work/'models'/f'fold-{fold}.json')['donors']
        rows.append(evaluate(args,source,pin,ordinal,donors))
        print(name, {k:round(v['pcm16_estoi'],7) for k,v in rows[-1]['arms'].items()},flush=True)
    report=dict(scorer_sha256=seoul.digest(Path(__file__)),published_calibration_sha256=seoul.digest(PRIOR/'calibrated-receipt.json'),
                sources=rows,chunk_uncertainty='Percentile interval on mean paired within-source five-second eSTOI differences. '
                'Whole-recording eSTOI is scored separately. Final incomplete chunks and chunks without sufficient speech are excluded.')
    if not args.prior_only:
        report.update(protocol_sha256=seoul.digest(HERE/'protocol.md'),summary=summarize(rows))
    a1.write_json(args.output, report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--prior-only',action='store_true',help='reproduce published carrier and PCM16 scoring without accessing new predictions')
    parser.add_argument('--all-a1',action='store_true',help='also compare three source-disjoint English A1 folds')
    parser.add_argument('--original-work',type=Path,default=CACHE/'intelligibility-training')
    parser.add_argument('--iq-root',type=Path,default=CACHE/'korean-word-wave')
    parser.add_argument('--carrier-model',type=Path,default=CACHE/'partial-speech-rf/model.npz')
    with threadpool_limits(limits=1):
        main(parser.parse_args())
