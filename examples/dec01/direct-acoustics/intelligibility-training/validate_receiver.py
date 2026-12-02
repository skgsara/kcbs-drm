"""Score two finished Hyun IQ receptions and verify the independent filler control."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = HERE.parent / 'partial-speech-rf'
sys.path.insert(0, str(OLD))
from verification import measured, tx

SIDE = ('a', 'b')
WAV_TYPES = {'uncalibrated': np.float32, 'calibrated': np.float32, 'estimated': np.int16}
SOURCE = 'librivox-ko-hyun-01'
RATE = 32000
SAMPLES_PER_FRAME = 640
WORK = ROOT / 'work/dec02-spectrum/intelligibility-training'


def provenance(runs, radio, model, frames):
    """Recheck native packet CRCs, both transmitters and all retrieved wave bytes."""
    records = [json.loads((run/'report.json').read_bytes()) for run in runs]
    control = json.loads((OLD/'radio.json').read_bytes())
    model_hash = tx.digest(model)
    direct, fillers, views = [], [], {}
    for side, run, report in zip(SIDE, runs, records, strict=True):
        ticks, words, filler, view = measured(radio/side, run/'native')
        if view != control['views'][side]:
            raise ValueError(f'actual {side} IQ, payload or demodulation differs from the published radio control')
        if (report['input_iq_sha256'] != view['iq_sha256']
                or report['model_sha256'] != model_hash
                or report['projection_sha256'] != view['full_projection_sha256']
                or (report['first_tick'], report['last_tick']) != (int(ticks[0]), int(ticks[-1]))
                or report['frame_count'] != len(words) or len(words) != frames
                or report['pcm_samples'] != SAMPLES_PER_FRAME*frames):
            raise ValueError(f'{side} receiver timeline, projection or frozen model differs')
        if not np.array_equal(filler, np.random.default_rng(tx.SEEDS[side]).integers(256, size=filler.shape, dtype=np.uint8)):
            raise ValueError(f'{side} filler differs from its independent generator')
        direct.append(words)
        fillers.append(filler)
        views[side] = view

    different = int(np.count_nonzero(fillers[0] != fillers[1]))
    if (views['a']['iq_sha256'] == views['b']['iq_sha256']
            or views['a']['native_msc_sha256'] == views['b']['native_msc_sha256']
            or different == 0 or different != control['differing_filler_octets']
            or not np.array_equal(direct[0], direct[1])):
        raise ValueError('expected distinct broadcasts with equal directly received words')
    for key in ('gain', 'prior_band_sha256', 'band_sha256', 'band_prefix_sha256', 'carrier_sha256'):
        if records[0][key] != records[1][key]:
            raise ValueError(f'{key} changed across independent input recordings')
    old = json.loads((OLD/'result.json').read_bytes())['receiver_render']
    if (records[0]['prior_band_sha256'] != old['band_sha256']
            or records[0]['carrier_sha256'] != old['carrier_sha256']):
        raise ValueError('receiver differs from the matched earlier Ridge or ordered carrier')

    samples, wav_hashes = {}, {}
    for arm, dtype in WAV_TYPES.items():
        paths = [run/(arm+'.wav') for run in runs]
        hashes = [tx.digest(p) for p in paths]
        waves = [wavfile.read(p) for p in paths]
        if hashes[0] != hashes[1] or any(digest != r['waveforms'][arm]['sha256']
                                         for digest, r in zip(hashes, records, strict=True)):
            raise ValueError(f'{arm} WAV files or receiver hashes disagree')
        if any(fs != RATE or s.dtype != dtype or s.shape != (SAMPLES_PER_FRAME*frames,)
               or not np.isfinite(s).all() for fs, s in waves):
            raise ValueError(f'{arm} WAV format, timeline or samples differ')
        np.testing.assert_array_equal(waves[0][1], waves[1][1])
        samples[arm] = waves[0][1]
        wav_hashes[arm] = hashes[0]
    return records[0], direct[0], samples, dict(views=views, differing_filler_octets=different,
            matching_direct_octets=int(direct[0].size), files_identical=wav_hashes,
            model_sha256=model_hash, prior_radio_receipt_sha256=tx.digest(OLD/'radio.json'))


def check_delivery(samples, gain):
    """Bound rounding error in the two diagnostic float WAVs before checking PCM saturation."""
    raw, scaled = samples['uncalibrated'], samples['calibrated']
    if not np.isfinite(gain) or gain <= 0:
        raise ValueError('expected a finite positive calibration gain')
    # Each WAV rounds a double-precision intermediate to float32. The receiver
    # applies its scalar and quantizer before this diagnostic file rounding.
    lo = np.nextafter(raw, np.float32(-np.inf)).astype(float) * gain
    hi = np.nextafter(raw, np.float32(np.inf)).astype(float) * gain
    if np.any((scaled < lo.astype(np.float32)) | (scaled > hi.astype(np.float32))):
        raise ValueError('calibrated samples do not match the fixed gain')
    lo = np.nextafter(scaled, np.float32(-np.inf)).astype(float) * 32768
    hi = np.nextafter(scaled, np.float32(np.inf)).astype(float) * 32768
    delivered = samples['estimated']
    if (np.any(delivered < np.clip(np.rint(lo), -32767, 32767))
            or np.any(delivered > np.clip(np.rint(hi), -32767, 32767))):
        raise ValueError('PCM delivery differs from nearest rounding and symmetric saturation')


def measure(samples, truth):
    signal = samples.astype(np.float64)
    if samples.dtype == np.int16:
        signal /= 32768
    rms = float(np.sqrt(np.mean(signal**2)))
    ref_rms = float(np.sqrt(np.mean(truth**2)))
    def estoi(wave):
        np.random.seed(20261206)
        return float(stoi(truth, wave, RATE, extended=True))
    metrics = dict(samples=len(signal), peak_full_scale=float(abs(signal).max()), rms_full_scale=rms,
                   reference_rms_full_scale=ref_rms, rms_difference_db=float(20*np.log10(rms/ref_rms)),
                   samples_above_full_scale=int(np.sum(abs(signal) > 1)),
                   eSTOI=estoi(signal), shifted_20s_eSTOI=estoi(np.roll(signal, 20*RATE)))
    if samples.dtype == np.int16:
        metrics['positive_rail_samples'] = int(np.sum(samples == 32767))
        metrics['negative_rail_samples'] = int(np.sum(samples == -32767))
    return metrics


def validate(args):
    source = next(row for row in json.loads((HERE/'a1-waveform.json').read_bytes())['folds']
                  if row['source'] == SOURCE)
    frames = tx.N_FRAMES
    report, words, samples, receipt = provenance((args.first, args.second), args.radio, args.model, frames)
    wanted_gain = next(row['gain'] for row in json.loads((args.work/'calibration.json').read_bytes())['folds']
                       if row['fold'] == 0)
    if report['gain'] != wanted_gain:
        raise ValueError('receiver did not use the donor-only Korean fold calibration')
    check_delivery(samples, wanted_gain)

    # Both receivers have finished and their outputs agree before any held-out
    # source labels or full-timeline spectral predictions enter the comparison.
    np.testing.assert_array_equal(words, tx.visible_words(args.reference.parent/'speech.192'))
    bands_path = args.work/'models'/(SOURCE+'.npz')
    if tx.digest(bands_path) != source['input_npz_sha256']:
        raise ValueError('whole-recording predictions differ from the published A1 comparison')
    with np.load(bands_path, allow_pickle=False) as store:
        full_bands = store['intelligibility']
    prefix = frames-5  # Ridge uses +1 frame, correction uses +4 of those Ridge frames.
    prefix_hash = sha256(np.ascontiguousarray(full_bands[:prefix], dtype='<f4').tobytes()).hexdigest()
    if report['band_prefix_sha256'] != prefix_hash:
        raise ValueError('received corrections differ from the complete-source prediction before the context boundary')
    if tx.digest(args.reference) != source['stock_pcm_sha256']:
        raise ValueError('unexpected Korean reference recording')
    truth = np.fromfile(args.reference, '<i2', count=frames*SAMPLES_PER_FRAME).astype(float)/32768
    if len(truth) != frames*SAMPLES_PER_FRAME:
        raise ValueError('incomplete reference PCM')
    metrics = {name:measure(wave, truth) for name, wave in samples.items()}
    result = dict(source=SOURCE, seconds=len(truth)/RATE, rate_hz=RATE, first_tick=report['first_tick'],
                  last_tick=report['last_tick'], alignment_samples=0, source_pcm_sha256=source['stock_pcm_sha256'],
                  source_stream_sha256=source['stream_sha256'], **receipt, gain=wanted_gain,
                  target_band_sha256=report['band_sha256'], exact_full_source_prefix_frames=prefix,
                  prefix_sha256=prefix_hash, delivered=metrics,
                  reaches_060=metrics['estimated']['eSTOI'] >= .60,
                  scorer_sha256=tx.digest(Path(__file__)))
    with args.output.open('x') as target:
        json.dump(result, target, indent=2, allow_nan=False)
        target.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('first', 'second', 'model', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--work', type=Path, default=WORK, help='training directory with fold predictions and gain receipt')
    parser.add_argument('--radio', type=Path, default=WORK.parent/'partial-speech-rf/radio')
    parser.add_argument('--reference', type=Path, default=tx.HYUN.parent/'clean.pcm')
    with threadpool_limits(limits=1):
        validate(parser.parse_args())
