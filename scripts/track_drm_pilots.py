"""Center a DRM A/B recording from its three standard frequency-reference pilots."""
from itertools import combinations

import numpy as np
import soundfile as sf

from resample_iq import pcm16_container


def pilot_offsets(iq):
    """Measure a common offset when at least two reference peaks agree within 0.75 Hz."""
    observations = []
    with sf.SoundFile(iq) as src:
        if src.channels != 2:
            raise ValueError("pilot tracking requires centered complex IQ")
        rate, frames = src.samplerate, src.frames
        window = 2 * rate
        nfft = 4 * rate
        hann = np.hanning(window)
        for start in range(0, frames - window + 1, window):
            samples = src.read(window, dtype="float64")
            signal = samples[:, 0] + 1j * samples[:, 1]
            if len(signal) != window or not np.isfinite(signal).all():
                raise ValueError("invalid pilot window")
            spectrum = np.abs(np.fft.fft(signal * hann, nfft)) ** 2
            offsets = []
            for nominal in (750, 2250, 3000):
                center = 4 * nominal
                peak = center - 140 + int(np.argmax(spectrum[center-140:center+141]))
                bins = np.arange(center - 240, center + 241)
                floor = np.median(spectrum[bins[np.abs(bins - peak) > 12]])
                if floor <= 0 or spectrum[peak] < 10 * floor:
                    continue
                left, middle, right = np.log(np.maximum(1e-100, spectrum[peak-1:peak+2]))
                curvature = 2 * (left - 2 * middle + right)
                fraction = (left - right) / curvature if curvature else 0.0
                offsets.append((peak + np.clip(fraction, -.5, .5)) / 4 - nominal)
            pairs = [pair for pair in combinations(offsets, 2) if abs(pair[0] - pair[1]) <= .75]
            if pairs:
                pair = max(pairs, key=lambda q: sum(abs(v - np.mean(q)) <= .75 for v in offsets))
                support = [v for v in offsets if abs(v - np.mean(pair)) <= .75]
                observations.append((np.median(support), np.ptp(support)))
    qualified = len(observations) >= max(5, .25 * (frames // window))
    report = dict(sample_rate=rate, frames=frames, complete_pilot_windows=frames // window,
                  qualified_pilot_windows=len(observations), pilot_qualified=qualified)
    if not qualified:
        return None, report
    offsets, spreads = np.asarray(observations).T
    survey = np.quantile(offsets, [.05, .5, .95]).tolist()
    report.update(pilot_common_hz_p05_p50_p95=survey, median_qualified_pilot_spread_hz=float(np.median(spreads)),
                  pilot_median_absolute_deviation_hz=float(np.median(np.abs(offsets - survey[1]))))
    return survey[1], report


def derotate(iq, out, offset_hz):
    """Subtract the measured carrier offset on the native clock and retain sample zero."""
    phase = 0.0
    clipped = 0
    with sf.SoundFile(iq) as src, sf.SoundFile(out, "w", src.samplerate, 2, subtype="PCM_16",
                                             format=pcm16_container(src.frames)) as dst:
        for first in range(0, src.frames, 2 * src.samplerate):
            size = min(2 * src.samplerate, src.frames - first)
            samples = src.read(size, dtype="float64")
            if len(samples) != size or not np.isfinite(samples).all():
                raise ValueError("invalid IQ samples during pilot correction")
            hz = np.full(size, offset_hz)
            turns = np.cumsum(np.r_[0., hz / src.samplerate]) + phase
            signal = (samples[:, 0] + 1j * samples[:, 1]) * np.exp(-2j * np.pi * turns[:-1])
            phase = turns[-1] % 1
            rotated = np.column_stack((signal.real, signal.imag))
            clipped += int(np.count_nonzero((rotated < -1) | (rotated > 32767/32768)))
            dst.write(np.clip(np.rint(rotated * 32768), -32768, 32767).astype(np.int16))
        if dst.tell() != src.frames:
            raise ValueError("sample count changed during pilot correction")
    return clipped
