"""Validate timing from the phase-insensitive correlation of directly received EVS pulses."""
import argparse
import json
import importlib.util
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import hilbert, lfilter, resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('simulcast_signed_pulses', HERE.parent / 'pulse-timing/evaluate.py')
pulses = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pulses)

RATE = pulses.RATE
RADIUS = pulses.RADIUS
LAGS = np.arange(-RADIUS, RADIUS + 1)
SEARCH = np.abs(LAGS) <= .480 * RATE
PEOPLE = ['s01', 's06', 's11', 's16', 's21', 's26', 's31', 's36']
DELAYS_MS = [-180, 120, -90, 170, -130, 80, -60, 150]


def half(words, modes, audio, nominal, seed):
    rng = np.random.default_rng(seed)
    curves = np.zeros((100, len(LAGS)))
    counts = []
    for indices in np.array_split(np.arange(len(words)), 4):
        x = words[indices].astype(np.float32)
        n = x.size
        count = int(x.any(axis=1).sum())
        start = nominal + indices[0] * 256 - RADIUS
        reference = audio[start:start + n + 2 * RADIUS].astype(np.float32)
        if len(reference) != n + 2 * RADIUS or count == 0:
            raise ValueError('reference extent or received pulse support is insufficient')
        fft_len = next_fast_len(len(reference))
        ref = rfft(reference, fft_len)
        groups = [np.flatnonzero(modes[indices] == m) for m in np.unique(modes[indices])]
        order = np.arange(len(indices))
        for draw in range(len(curves)):
            if draw:
                for group in groups:
                    order[group] = rng.permutation(group)
            cross = ref * np.conj(rfft(x[order].ravel(), fft_len))
            linear = irfft(cross, fft_len)[:len(LAGS)] / (16 * count)
            curves[draw] += np.abs(hilbert(linear)) / 4
        counts.append(count)
    best = curves[:, SEARCH].max(axis=1)
    offset = LAGS[SEARCH][np.argmax(curves[0, SEARCH])]
    return dict(supported_words=counts, offset=int(offset), peak=float(best[0]),
                permutation_maxima=best[1:].tolist(), beats_shuffles=bool(best[0] > best[1:].max()))


def measure(x, modes, y, start, seed):
    blocks = []
    for i in range(2):
        idx = slice(i * 950, (i + 1) * 950)
        blocks.append(half(x[idx], modes[idx], y, start + i * 950 * 256, [20261202, 1003, seed, i]))
    difference = abs(blocks[0]['offset'] - blocks[1]['offset'])
    return dict(blocks=blocks, separation_samples=difference,
                supported=all(b['beats_shuffles'] for b in blocks) and difference <= .002 * RATE)


def controls(projections, originals):
    manifest = json.loads((pulses.ACOUSTICS / 'vowel-korean/result.json').read_bytes())['provenance']
    radios = json.loads((pulses.ACOUSTICS / 'korean-word-rf/waveform/result.json').read_bytes())['speakers']
    results = {}
    for i, person in enumerate(PEOPLE):
        projection = projections / person / 'rx/native/direct-slots.npz'
        pcm = originals / person / 'input.pcm'
        if (pulses.preparation.sha256(projection) != radios[person]['native_projection_sha256']
                or pulses.preparation.sha256(pcm) != manifest[person]['files']['input.pcm']):
            raise ValueError('Seoul source or received projection differs')
        with np.load(projection, allow_pickle=False) as z:
            rows = ~np.isin((z['ticks'] // 3) >> 16, [0x0f80, 0x0f81])
            mask = z['direct_octet_mask'][rows]
            if (mask.shape != (600, 20, 33) or not np.array_equal(mask, np.broadcast_to(pulses.VISIBLE, mask.shape))
                    or not np.all(np.diff(z['ticks'][rows]) == 1)):
                raise ValueError('four-minute IQ projection has gaps')
            words = np.where(mask, z['direct_octets'][rows], 0).reshape(-1, 33)[5050:6950]
        original = np.fromfile(pcm, '<i2').astype(float) / 32768
        raw = resample_poly(original, 2, 5)
        # Work only on the required 40 seconds. Nominal second 1 is second 101 on the transmitted input.
        raw = raw[100 * RATE:140 * RATE]
        delay = DELAYS_MS[i] * RATE / 1000
        drift = (-1)**i * 30e-6
        grid = np.arange(len(raw))
        t0 = RATE
        source = t0 + (grid - t0 - delay) / (1 + drift)
        y = (-1)**i * lfilter([.6, 1], [1, .6], np.interp(source, grid, raw))
        noise = np.random.default_rng([20261202, 1007, i]).normal(size=len(y))
        y += noise * np.sqrt(np.mean(y**2) / np.mean(noise**2)) * 10**(-15/20)
        row = measure(pulses.pulse_words(words), words[:, 0], pulses.filtered(y), t0, i)
        expected = delay + np.array([9.5, 28.5]) * RATE * drift
        error = [b['offset'] for b in row['blocks']] - expected
        row.update(expected_delays=expected.tolist(), error_samples=error.tolist(), accurate=bool(np.max(abs(error)) <= .002 * RATE),
                   iq_projection_sha256=radios[person]['native_projection_sha256'], original_pcm_sha256=manifest[person]['files']['input.pcm'])
        results[person] = row
    accepted = [r for r in results.values() if r['supported']]
    return results, len(accepted) >= 7 and all(r['accurate'] for r in accepted)


def quality(waves, am, rate, offset):
    from pystoi import stoi
    am_at = 70.74 + 19 + np.arange(19 * 32000) / 32000 + offset / RATE
    reference = np.interp(am_at * rate, np.arange(len(am)), am)
    results = {}
    for name, wave in waves.items():
        estimate = wave[19 * 32000:]
        results[name] = {}
        for key, ref in [('aligned', reference), ('shifted', np.roll(reference, 5 * 32000))]:
            np.random.seed(20261202)
            results[name][key] = float(stoi(ref, estimate, 32000, extended=True))
    return results


def main():
    root = pulses.ROOT
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--study', type=Path, default=root / 'work/dec02-spectrum/simulcast-validation')
    p.add_argument('--model', type=Path, default=root / 'work/dec02-spectrum/partial-speech-rf/model.npz')
    p.add_argument('--projections', type=Path, default=root / 'work/dec02-spectrum/korean-word-wave')
    p.add_argument('--originals', type=Path, default=root / 'work/dec01-iq/seoul-speech/prepared')
    args = p.parse_args()
    x, modes, waves = pulses.broadcast_inputs(args.study / 'receiver', args.model)
    digest = pulses.preparation.sha256
    result = dict(protocol_sha256=digest(HERE / 'protocol.md'), scorer_sha256=digest(Path(__file__)),
                  previous_measure_sha256=digest(Path(pulses.__file__)), drm_projection_sha256=pulses.PROJECTION,
                  model_sha256=pulses.MODEL, signed_pulses_sha256=pulses.fingerprint(x),
                  waveform_sha256={k:pulses.fingerprint(v) for k,v in waves.items()})
    result['controls'], passed = controls(args.projections, args.originals)
    result.update(controls_passed=passed, am_opened=passed)
    if passed:
        reference = args.study / 'comparison/6100.wav'
        if digest(reference) != pulses.AM:
            raise ValueError('AM reference checksum differs')
        am, rate = sf.read(reference)
        if rate != 12000 or am.ndim != 1:
            raise ValueError('AM reference sample rate or number of channels differs')
        timing = measure(x, modes, pulses.filtered(resample_poly(am, 16, 15)), round(70.74 * RATE), 8)
        result.update(am_sha256=pulses.AM, broadcast_timing=timing)
        if timing['supported']:
            result['waveform_estoi_against_am_last_19s'] = quality(waves, am, rate, timing['blocks'][0]['offset'])
    with args.output.open('x') as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
