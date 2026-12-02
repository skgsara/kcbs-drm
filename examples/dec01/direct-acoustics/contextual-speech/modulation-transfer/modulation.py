"""Estimate cross-band speech-envelope modulation with preserved acoustic phase."""
import numpy as np
from scipy.fft import rfft, irfft
from scipy.signal.windows import hann

RATE, HOP, FRAME = 32000, 320, 1280
CENTERS = 125 * 2 ** (np.arange(19) / 3)
FREQ = np.fft.rfftfreq(FRAME, 1 / RATE)
WINDOW = np.sqrt(hann(FRAME, sym=False)).astype(np.float32)
SELECT = [np.flatnonzero((FREQ >= fc / 2**(1/6)) & (FREQ < fc * 2**(1/6))) for fc in CENTERS]
MODULATION = np.digitize(np.fft.rfftfreq(128, HOP / RATE), [2.5, 5, 10, 20])
TAPER = np.sqrt(hann(128, sym=False))
BANDS = len(CENTERS)
# Linear interpolation in log acoustic frequency, with zero correction outside the fitted range.
INTERPOLATE = np.stack([np.interp(np.log(np.maximum(1., FREQ)), np.log(CENTERS), row,
                                  left=0, right=0) for row in np.eye(BANDS)])


def spectral_frames(wave):
    padded = np.pad(np.asarray(wave, np.float32), FRAME // 2)
    return np.lib.stride_tricks.sliding_window_view(padded, FRAME)[::HOP]


def envelopes(wave):
    frames = spectral_frames(wave)
    out = np.empty((len(frames), BANDS))
    for a in range(0, len(frames), 512):
        chunk = frames[a:a+512]
        power = np.abs(rfft(chunk * WINDOW)) ** 2
        out[a:a+len(chunk)] = np.column_stack([0.5 * np.log(np.maximum(1, power[:, ix].mean(axis=1))) for ix in SELECT])
    return out


def modulation_windows(features):
    tail = (-len(features)) % 64
    padded = np.pad(features, ((64, 64 + tail), (0, 0)), mode="edge")
    for i in range(0, len(padded) - 127, 64):
        segment = padded[i:i+128]
        centered = segment - segment.mean(axis=0)
        yield i, rfft(TAPER[:, None] * centered, axis=0)


def fit(pairs):
    xx = np.zeros((5, BANDS, BANDS), complex)
    xy = np.zeros_like(xx)
    for source, target in pairs:
        for (_, x), (_, y) in zip(modulation_windows(source), modulation_windows(target), strict=True):
            for group in range(5):
                select = (MODULATION == group) & (np.arange(65) > 0)
                band = x[select]
                xx[group] += band.conj().T @ band
                xy[group] += band.conj().T @ (y[select] - band)
    return np.array([np.linalg.solve(a + 0.1 * a.trace().real / BANDS * np.eye(BANDS), b)
                     for a, b in zip(xx, xy, strict=True)])


def correction(features, weights):
    length = len(features)
    accum = np.zeros((length + 256, BANDS))
    norm = np.zeros(len(accum))
    for i, freq in modulation_windows(features):
        delta = np.einsum("ij,ijk->ik", freq, weights[MODULATION])
        delta[0] = 0
        rep = irfft(delta, n=128, axis=0) * TAPER[:, None]
        accum[i:i+128] += rep
        norm[i:i+128] += TAPER * TAPER
    take = slice(64, 64 + length)
    return np.clip(0.5 * accum[take] / norm[take, None], -6 * np.log(10) / 20, 6 * np.log(10) / 20)


def resynthesize(wave, adjustment):
    frames = spectral_frames(wave)
    length = len(wave) + FRAME
    total = np.zeros(length)
    norm = np.zeros(length)
    for a in range(0, len(frames), 512):
        chunk = frames[a:a+512]
        change = np.exp(adjustment[a:a+len(chunk)] @ INTERPOLATE)
        samples = irfft(rfft(chunk * WINDOW) * change, n=FRAME) * WINDOW
        for i in range(0, FRAME, HOP):
            start = a * HOP + i
            end = start + len(chunk) * HOP
            total[start:end] += samples[:, i:i+HOP].ravel()
            norm[start:end] += np.tile(WINDOW[i:i+HOP]**2, len(chunk))
    take = slice(FRAME // 2, FRAME // 2 + len(wave))
    return total[take] / norm[take]


def predict(wave, weights):
    if wave.ndim != 1 or wave.dtype != np.int16 or len(wave) % 640:
        raise ValueError("Expected whole signed 20 ms words at 32 kHz")
    results = {arm: np.zeros_like(wave) for arm in ("candidate", "reversed")}
    limited = {arm: 0 for arm in results}
    received = np.any(wave.reshape(-1, 640), axis=1)
    cuts = np.flatnonzero(np.diff(np.r_[False, received, False])).reshape(-1, 2)
    for first, end in cuts:
        sl = slice(first * 640, end * 640)
        part = wave[sl]
        change = correction(envelopes(part), weights)
        for arm, values in (("candidate", change), ("reversed", change[::-1])):
            output = np.rint(resynthesize(part, values))
            limited[arm] += int(np.sum(np.abs(output) > 31456))
            results[arm][sl] = np.clip(output, -31456, 31456).astype(np.int16)
    return results, limited
