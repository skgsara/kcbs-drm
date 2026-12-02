"""Evaluate a fixed donor gain in float and deliver symmetric 16-bit PCM on eight held-out sources."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

import render_score as a1
import score_seoul as seoul


def stock_seoul_pcm(person, previous):
    stream = seoul.ROOT/'work/dec01-iq/seoul-speech/prepared'/person/'speech.192'
    pin = next(r for r in a1.load(seoul.ACOUSTICS/'seoul-temporal/receipt.json')['training_sources']
               if r['speaker'] == person)
    if seoul.digest(stream) != pin['stream_sha256']:
        raise ValueError(f'unexpected 240 s source for {person}')
    with TemporaryDirectory() as scratch:
        output = Path(scratch)/'stock.s16'
        subprocess.run([seoul.ROOT/'work/evs_gcc_independent/EVS_dec', '-q', '32', stream, output],
                       capture_output=True, check=True)
        if seoul.digest(output) != pin['stock_pcm_sha256'] or pin['stock_pcm_sha256'] != previous['original_240s_stock_pcm_sha256']:
            raise ValueError(f'stock comparison differs for {person}')
        return np.fromfile(output, '<i2', count=seoul.N*640)


def a1_wave(work, source):
    name = source['source']
    with np.load(work/'carriers'/(name+'.npz'), allow_pickle=False) as c:
        carrier, eligible = c['carrier'], c['eligible']
    model = work/'models'/(name+'.npz')
    if seoul.digest(model) != source['input_npz_sha256'] or a1.causal.wave_hash(carrier) != source['ordered_carrier_sha256']:
        raise ValueError(f'source inputs differ for {name}')
    with np.load(model, allow_pickle=False) as z:
        return z['intelligibility'], carrier, eligible


def seoul_wave(work, iq_root, frozen, source):
    name = source['speaker']
    native = iq_root/name/'rx/native'
    if seoul.digest(native/'direct-slots.npz') != source['projection_sha256']:
        raise ValueError(f'unexpected received projection for {name}')
    _, words = seoul.read_test_projection(native)
    with np.load(frozen, allow_pickle=False) as weights:
        carrier, eligible = seoul.carrier_from_iq(words, weights)
    if seoul.causal.wave_hash(carrier) != source['original_240s_carrier_sha256']:
        raise ValueError(f'carrier differs for {name}')
    model = work/'models'/(name+'.npz')
    meta = a1.load(work/'models/fold-0.json')
    if seoul.digest(model) != meta['predictions'][name]['sha256']:
        raise ValueError(f'unexpected correction model output for {name}')
    with np.load(model, allow_pickle=False) as z:
        return z['intelligibility'], carrier[:seoul.N*640], eligible[:seoul.N]


def metrics(wave, pcm, seed):
    if wave.shape != pcm.shape or not wave.size or not np.isfinite(wave).all():
        raise ValueError('non-finite or incomplete source waveform')
    wave = wave.astype(np.float64, copy=False)
    np.random.seed(seed)
    estoi = float(a1.causal.stoi(pcm.astype(np.float64), wave, 32000, extended=True))
    reference_rms = float(np.sqrt(np.mean((pcm.astype(np.float64)/32768)**2)))
    rms = float(np.sqrt(np.mean((wave/32768)**2)))
    over = int(np.sum(np.abs(wave) > 32768))
    difference = float(20*np.log10(rms/reference_rms))
    return dict(estoi=estoi, sample_count=len(wave), rms_full_scale=rms, reference_rms_full_scale=reference_rms,
                rms_difference_db=difference, rms_within_6_db=abs(difference) <= 6, peak_full_scale=float(np.max(np.abs(wave))/32768),
                above_full_scale=over, fraction_above_full_scale=over/len(wave),
                less_than_one_percent_above_full_scale=over/len(wave) < .01)


def deliver(wave, gain, pcm, seed, destination, expected_score):
    unchanged = metrics(wave, pcm, seed)
    if abs(unchanged['estoi']-expected_score) > 1e-10:
        raise ValueError('uncalibrated eSTOI does not reproduce')
    scaled = wave * gain
    raw = metrics(scaled, pcm, seed)
    raw['waveform_float64_sha256'] = a1.causal.wave_hash(scaled)
    rounded = np.rint(scaled)
    saturated = np.count_nonzero(np.abs(rounded) > 32767)
    integer = np.clip(rounded, -32767, 32767).astype('<i2')
    delivered = metrics(integer, pcm, seed)
    with destination.open('xb') as out:
        wavfile.write(out, 32000, integer)
    sample_rate, saved = wavfile.read(destination)
    if sample_rate != 32000 or saved.dtype != np.int16 or not np.array_equal(saved, integer):
        raise ValueError('PCM delivery failed its round trip')
    delivered.update(saturated_samples=int(saturated), saturation_fraction=float(saturated/len(integer)),
                     float_samples_beyond_symmetric_pcm=int(np.count_nonzero(np.abs(scaled) > 32767)),
                     amplitude_rail_samples=int(np.count_nonzero(np.abs(integer.astype(np.int32)) == 32767)),
                     pcm_s16le_sha256=sha256(integer.tobytes()).hexdigest(),
                     wav_file=destination.name, wav_sha256=seoul.digest(destination))
    return dict(unchanged=unchanged, calibrated_float=raw, delivered_pcm16=delivered)


def report_guards(rows):
    result = {}
    for arm in ('unchanged', 'calibrated_float', 'delivered_pcm16'):
        sections = {}
        for split in ('a1', 'seoul'):
            subset = [row for row in rows if row['population'] == split]
            scores = np.array([row[arm]['estoi'] for row in subset])
            gains = {key:scores-np.array([row[key+'_estoi'] for row in subset]) for key in ('ridge','mse')}
            sections[split] = dict(source_count=len(subset), median_estoi=float(np.median(scores)),
                    median_paired_gain_vs_ridge=float(np.median(gains['ridge'])),
                    median_paired_gain_vs_mse=float(np.median(gains['mse'])),
                    positive_on_all_vs_ridge=bool(np.all(gains['ridge'] > 0)),
                    all_rms_within_6_db=all(row[arm]['rms_within_6_db'] for row in subset),
                    all_under_one_percent_above_full_scale=all(row[arm]['less_than_one_percent_above_full_scale'] for row in subset),
                    sources_at_or_above_060=int(np.sum(scores >= .60)))
        s = sections['a1']
        gates = dict(a1_paired_gain_vs_mse_at_least_002=s['median_paired_gain_vs_mse'] >= .020,
                     a1_paired_gain_vs_ridge_at_least_002=s['median_paired_gain_vs_ridge'] >= .020,
                     a1_positive_gain_on_every_source_vs_ridge=s['positive_on_all_vs_ridge'],
                     seoul_positive_median_paired_gain_vs_ridge=sections['seoul']['median_paired_gain_vs_ridge'] > 0,
                     a1_amplitude=s['all_rms_within_6_db'], a1_fraction_above_full_scale=s['all_under_one_percent_above_full_scale'])
        sections['preregistered_material_conditions'] = gates
        sections['all_material_conditions'] = all(gates.values())
        sections['all_eight_level_guards'] = all(
            sections[split]['all_rms_within_6_db'] and sections[split]['all_under_one_percent_above_full_scale']
            for split in ('a1', 'seoul'))
        sections['material_and_all_eight_level_guards'] = sections['all_material_conditions'] and sections['all_eight_level_guards']
        korean = next(row for row in rows if row['source'] == 'librivox-ko-hyun-01')
        sections['a1_median_at_or_above_060'] = s['median_estoi'] >= .60
        sections['korean_a1_at_or_above_060'] = korean[arm]['estoi'] >= .60
        result[arm] = sections
    return result


def run(args):
    calibration = a1.load(args.calibration)
    if calibration.get('protocol_sha256') != seoul.digest(a1.HERE/'level-protocol.md'):
        raise ValueError('gain manifest differs from the frozen level protocol')
    gains = {row['fold']:float(row['gain']) for row in calibration['folds']}
    if len(calibration['folds']) != 4 or set(gains) != set(range(4)) or not all(np.isfinite(g) and g > 0 for g in gains.values()):
        raise ValueError('expected one positive finite donor gain per original fold')
    if seoul.digest(args.frozen_model) != a1.load(seoul.ACOUSTICS/'partial-speech-rf/model.json')['model_sha256']:
        raise ValueError('unexpected frozen English-donor carrier model')
    old_a1, old_seoul = a1.load(args.a1_receipt)['folds'], a1.load(args.seoul_receipt)['folds']
    if len(old_a1) != 4 or [r['speaker'] for r in old_seoul] != list(seoul.SPEAKERS):
        raise ValueError('original endpoint or prespecified held-out cohorts missing')
    args.wave_dir.mkdir(parents=True, exist_ok=False)
    rows = []
    for split, previous in (('a1',old_a1),('seoul',old_seoul)):
        for i, row in enumerate(previous):
            if split == 'a1':
                name, fold, seed = row['source'], i, 20261206+i
                bands, carrier, eligible = a1_wave(args.work, row)
                original = row['arms']['intelligibility']['normalized']
                hash_key = 'waveform_sha256'
                controls = {key:row['arms'][k]['normalized']['estoi'] for key,k in (('mse','mse'),('ridge','augmented_ridge'))}
            else:
                name, fold, seed = row['speaker'], 0, 20261202+i
                bands, carrier, eligible = seoul_wave(args.work, args.iq_root, args.frozen_model, row)
                original = row['arms']['intelligibility']
                hash_key = 'wave_sha256'
                controls = {key:row['arms'][key]['estoi'] for key in ('mse','ridge')}
            # Form the entire prospective waveform before opening that target's scoring reference.
            wave = a1.fusion.synthesize(bands, carrier, eligible, fold)[0]['normalized']
            wave_hash = a1.causal.wave_hash(wave)
            if wave_hash != original[hash_key]:
                raise ValueError('uncalibrated candidate waveform hash differs on '+name)
            if split == 'a1':
                source = a1.fusion.CACHE/name/'clean.pcm'
                if seoul.digest(source) != row['stock_pcm_sha256']:
                    raise ValueError('unexpected A1 scoring reference')
                pcm = np.fromfile(source,'<i2')
            else:
                pcm = stock_seoul_pcm(name, row)
            metrics_by_arm = deliver(wave, gains[fold], pcm, seed, args.wave_dir/(name+'.wav'), original['estoi'])
            rows.append(dict(population=split, source=name, calibration_fold=fold, gain=gains[fold],
                             unscaled_waveform_sha256=wave_hash, ridge_estoi=controls['ridge'], mse_estoi=controls['mse'],
                             **metrics_by_arm))
            print(f'Scored calibrated {name}', flush=True)
    result = dict(calibration_sha256=seoul.digest(args.calibration), a1_endpoint_sha256=seoul.digest(args.a1_receipt),
                  seoul_endpoint_sha256=seoul.digest(args.seoul_receipt), scorer_sha256=seoul.digest(Path(__file__)),
                  sources=rows, summary=report_guards(rows))
    a1.write_json(args.output, result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('work','calibration','a1_receipt','seoul_receipt','iq_root','frozen_model','wave_dir','output'):
        parser.add_argument(arg, type=Path)
    run(parser.parse_args())
