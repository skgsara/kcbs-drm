"""Measure signed-pulse timing on known inputs, then conditionally compare the original AM capture."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, lfilter, resample_poly, sosfiltfilt
import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
sys.path[:0] = [str(ROOT / 'scripts'), str(ACOUSTICS / 'partial-speech-rf')]
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from receiver_acelp_layout import core_field_words
from render import infer

spec = importlib.util.spec_from_file_location('public_audio_preparation', ACOUSTICS / 'score.py')
preparation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preparation)
VISIBLE = np.arange(33) % 3 != 1
RATE, BLOCK, RADIUS = 12800, 475, 6400
FIRST_TICK = 3 * 43914151
PROJECTION = 'a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e'
MODEL = '872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30'
AM = 'c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'


def fingerprint(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def pulse_words(words):
    known = np.broadcast_to(VISIBLE, words.shape)
    x, mask = partial_fixed_codebook_pulses(core_field_words(words, known), known)
    x = np.where(mask, x, 0).reshape(len(words), 256).astype(float)
    norm = np.linalg.norm(x, axis=1)
    return np.divide(x, norm[:, None], out=np.zeros_like(x), where=norm[:, None] > 0)


def filtered(audio):
    sos = butter(4, (250, 3200), fs=RATE, btype='bandpass', output='sos')
    y = lfilter([1., -.9], [1.], sosfiltfilt(sos, audio))
    rms = np.sqrt(np.maximum(0, uniform_filter1d(y**2, 256, mode='nearest')))
    return y / np.maximum(rms, 1e-9)


def block_result(x, modes, y, nominal, seed):
    n = x.size
    reference = y[nominal - RADIUS:nominal + n + RADIUS]
    if len(reference) != n + 2 * RADIUS:
        raise ValueError('reference does not span the complete lag search')
    fft_length = next_fast_len(len(reference))
    spectrum = rfft(reference, fft_length)
    supported = int(x.any(axis=1).sum())
    if not supported:
        raise ValueError('no signed pulses in the block')
    def curve(sequence):
        # Non-wrapped lags 0..len(reference)-n are an ordinary linear dot product.
        corr = irfft(spectrum * np.conj(rfft(sequence.ravel(), fft_length)), fft_length)
        return corr[:2 * RADIUS + 1] / (16 * supported)
    values = curve(x)
    peak = int(np.argmax(abs(values)))
    runner = float(np.max(abs(values[np.abs(np.arange(len(values)) - peak) >= 256])))
    rng = np.random.default_rng(seed)
    groups = [np.flatnonzero(modes == m) for m in np.unique(modes)]
    null = []
    for _ in range(39):
        order = np.arange(len(x))
        for group in groups:
            order[group] = rng.permutation(group)
        null.append(float(np.max(abs(curve(x[order])))))
    score = float(abs(values[peak]))
    return dict(pulse_words=supported, peak_offset_samples=peak - RADIUS, signed_peak=float(values[peak]),
                strongest_other_frame=runner, shuffle_maxima=null,
                above_thresholds=score > .018 and score - runner >= .010 and score > max(null))


def measure(x, modes, y, start, seed):
    rows = []
    for i in range(4):
        sub = slice(i * BLOCK, (i + 1) * BLOCK)
        rows.append(block_result(x[sub], modes[sub], y, start + i * BLOCK * 256, [20261202, 788, seed, i]))
    offsets = np.array([r['peak_offset_samples'] for r in rows])
    drift = float((offsets[1] - offsets[0]) * 1e6 / (BLOCK * 256))
    predicted = offsets[0] + np.arange(4) * (offsets[1] - offsets[0])
    error = offsets - predicted
    signs = np.sign([r['signed_peak'] for r in rows])
    passed = (all(r['above_thresholds'] for r in rows) and np.all(signs == signs[0])
              and abs(drift) <= 150 and np.max(abs(error[2:])) <= .002 * RATE)
    return dict(blocks=rows, polarity=int(signs[0]), drift_ppm=drift,
                held_out_peak_errors_samples=error[2:].tolist(), passed=bool(passed))


def open_controls(cache):
    pins = json.loads((ACOUSTICS / 'issue4-acelp/result.json').read_bytes())['sources']
    result = {}
    with TemporaryDirectory() as tmp:
        for i, ((name, filename, seconds), pin) in enumerate(zip(preparation.SOURCES, pins, strict=True)):
            folder = Path(tmp) / name
            folder.mkdir()
            src = cache / 'sources' / name / filename
            if preparation.sha256(src) != pin['source_sha256']:
                raise ValueError('original speech source checksum differs')
            stream = preparation.create_stream(src, seconds, ROOT / 'work/evs_gcc_independent/EVS_cod', folder)
            if preparation.sha256(stream) != pin['stream_sha256']:
                raise ValueError('original speech encoding differs')
            rows = np.fromfile(stream, '<u2').reshape(-1, 266)
            start = (len(rows) - 4 * BLOCK) // 2
            subset = rows[start:start + 4 * BLOCK, 2:]
            words = np.zeros((len(subset), 33), np.uint8)
            words[:, VISIBLE] = np.packbits(subset[:, np.repeat(VISIBLE, 8)] == 0x81, axis=1)
            original = np.fromfile(folder / 'encoder-input.pcm', '<i2').astype(float) / 32768
            y = resample_poly(original, 2, 5)
            sign = (-1)**i
            noise = np.random.default_rng([20261202, 815, i]).normal(size=len(y))
            y = sign * y + noise * np.sqrt(np.mean(y**2) / np.mean(noise**2)) * 10**(-15/20)
            data = measure(pulse_words(words), words[:, 0], filtered(y), start * 256, i)
            data.update(expected_polarity=sign, source_sha256=pin['source_sha256'], stream_sha256=pin['stream_sha256'])
            result[name] = data
    polarities = {r['expected_polarity'] * r['polarity'] for r in result.values()}
    median_delays = [np.median([b['peak_offset_samples'] for b in r['blocks']]) for r in result.values()]
    return result, all(r['passed'] for r in result.values()) and len(polarities) == 1 and np.ptp(median_delays) <= 256


def broadcast_inputs(native, model):
    projection = native / 'transport/direct-slots.npz'
    if preparation.sha256(projection) != PROJECTION or preparation.sha256(model) != MODEL:
        raise ValueError('DRM input or donor model checksum differs')
    with np.load(projection, allow_pickle=False) as z:
        known = z['direct_octet_mask'][:, :, VISIBLE].all(axis=2)
        row, slot = np.nonzero(known)
        coordinates = (z['ticks'][row] - FIRST_TICK) * 20 + slot
        words = z['direct_octets'][row, slot]
    for run in np.split(np.arange(len(words)), np.flatnonzero(np.diff(coordinates) != 1) + 1):
        if len(run) and coordinates[run[0]] <= 3800 and coordinates[run[-1]] >= 5699:
            first = 3800 - int(coordinates[run[0]])
            subset = words[run][first:first + 1900]
            waves, _, _ = infer(words[run], model)
            waves = {k: v[first * 640:(first + 1900) * 640] for k, v in waves.items()}
            return pulse_words(subset), subset[:, 0], waves
    raise ValueError('the complete registered DRM interval was not received in one run')


def quality(waves, audio, am_rate, timing):
    from pystoi import stoi
    offset = np.array([b['peak_offset_samples'] for b in timing['blocks'][:2]], dtype=float)
    t = np.arange(19 * 32000) / 32000 + 19
    correction = offset[0] + (t - 4.75) * (offset[1] - offset[0]) / 9.5
    am_seconds = 70.74 + t + correction / RATE
    def sample(a, seed):
        np.random.seed(seed)
        return float(stoi(a, wave, 32000, extended=True))
    out = {}
    for key, full in waves.items():
        wave = full[19 * 32000:]
        reference = np.interp(am_seconds * am_rate, np.arange(len(audio)), audio) * timing['polarity']
        out[key] = dict(estoi_vs_am=sample(reference, 20261202),
                        estoi_vs_am_shifted_5s=sample(np.roll(reference, 5 * 32000), 20261202))
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--study', type=Path, default=ROOT / 'work/dec02-spectrum/simulcast-validation')
    p.add_argument('--model', type=Path, default=ROOT / 'work/dec02-spectrum/partial-speech-rf/model.npz')
    p.add_argument('--sources', type=Path, default=ROOT / 'work/dec01-iq/a1-baseline')
    args = p.parse_args()
    x, modes, waves = broadcast_inputs(args.study / 'receiver', args.model)
    result = dict(protocol_sha256=preparation.sha256(HERE / 'protocol.md'), scorer_sha256=preparation.sha256(Path(__file__)),
                  drm_projection_sha256=PROJECTION, signed_pulses_sha256=fingerprint(x), model_sha256=MODEL,
                  drm_waveform_sha256={k:fingerprint(v) for k,v in waves.items()})
    result['controls'], result['controls_passed'] = open_controls(args.sources)
    result['controls_passed'] = bool(result['controls_passed'])
    result['broadcast_am_opened'] = result['controls_passed']
    if result['controls_passed']:
        path = args.study / 'comparison/6100.wav'
        if preparation.sha256(path) != AM:
            raise ValueError('comparison AM waveform differs')
        am, sample_rate = sf.read(path)
        if sample_rate != 12000 or am.ndim != 1:
            raise ValueError('unexpected AM demodulation format')
        y = filtered(resample_poly(am, 16, 15))
        timing = measure(x, modes, y, round(70.74 * RATE), 4)
        result.update(am_sha256=AM, broadcast_timing=timing)
        if timing['passed']:
            result['quality_on_last_19s'] = quality(waves, am, sample_rate, timing)
    with args.output.open('x') as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + '\n')
