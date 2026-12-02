"""Research renderer with explicitly addressed native phases and bounded field history."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import estimate_kcbs_speech as shipped
sys.path.insert(0, str(HERE.parent / "intelligibility-training"))
import receiver
from score_seoul import causal

BLOCK, HALO = 25, 24
HOP = 640


class Engine:
    def __init__(self):
        if shipped.digest(shipped.MODEL) != shipped.MODEL_SHA:
            raise ValueError("Unexpected base coefficients")
        self.profile, self.pin = shipped.load_waveform_profile()
        with np.load(shipped.MODEL, allow_pickle=False) as z:
            self.weights = {k:z[k] for k in z.files if k != "metadata"}
        self.corrector = receiver.Corrector(len(self.weights["mean"]), seed=0)
        self.corrector.weights = [self.profile[f"intelligibility_{i}"] for i in range(4)]

    def acoustic(self, words):
        w = self.weights
        known = np.broadcast_to(receiver.DIRECT, words.shape)
        x = receiver.spectral.acoustic_features(words, known)[:, w["band_keep"]]
        ridge = np.clip(x @ w["band_coef"].T + w["band_intercept"], w["band_low"], w["band_high"])
        x = receiver.feature_matrix(ridge, receiver.physical_features(words, known))
        x = np.clip((x - w["mean"]) / w["scale"], -6, 6)
        bands = self.corrector.forward(x, ridge)[0]
        bands = receiver.waveform_spectrum(bands, words[:, 0], self.profile)
        carrier, eligible = receiver.carrier_from_iq(words, w)
        return bands, carrier, eligible

    def waveform(self, values, first):
        """Use the original PCG stream at a specified word; normalize supported bins as shipped."""
        bands, carrier, eligible = values
        spec = receiver.spectral
        frames = np.lib.stride_tricks.sliding_window_view(np.pad(carrier, (HOP//2, HOP//2)), 2*HOP)[::HOP]
        bitgen = np.random.PCG64([20261202, 0])
        bitgen.advance(int(first) * (HOP + 1))
        rng = np.random.Generator(bitgen)
        merged = np.zeros(len(carrier) + HOP)
        norm = np.zeros_like(merged)
        for start in range(0, len(bands), 128):
            stop = min(start + 128, len(bands))
            magnitude = np.array([np.exp(np.interp(spec.BIN_MEL, spec.CENTERS, row)) for row in bands[start:stop]])
            angle = rng.uniform(-np.pi, np.pi, magnitude.shape)
            angle[:, [0,-1]] = np.where(angle[:, [0,-1]] >= 0, 0., np.pi)
            output = magnitude * np.exp(1j * angle)
            carrier_fft = np.fft.rfft(frames[start:stop] * spec.WINDOW)
            amplitude = np.abs(carrier_fft)
            peak = amplitude.max(axis=1)
            for bins in receiver.fusion.STUDIED:
                power = np.mean(amplitude[:, bins]**2, axis=1)
                target = np.mean(magnitude[:, bins]**2, axis=1)
                ix = np.flatnonzero(eligible[start:stop] & (power > (1e-8*peak)**2) & (power > 0))
                take = np.ix_(ix, bins)
                output[take] = carrier_fft[take] * np.sqrt(target[ix]/power[ix])[:, None]
            signal = np.fft.irfft(output, axis=1) * spec.WINDOW
            merged[start*HOP:stop*HOP] += signal[:, :HOP].ravel()
            merged[(start+1)*HOP:(stop+1)*HOP] += signal[:, HOP:].ravel()
            for row in range(start, stop):
                norm[row*HOP:(row+2)*HOP] += spec.WINDOW**2
        keep = slice(HOP//2, HOP//2 + len(carrier))
        raw = np.rint((merged[keep]/norm[keep]) * self.profile["gain"])
        return np.clip(raw, -32767, 32767).astype("<i2").reshape(-1, HOP)


def schedule(start, stop, aligned, a, b):
    """Block and context coordinates from the full run; a:b restricts saved output only."""
    width, halo, origin = (BLOCK, HALO, 0) if aligned else (6000, 50, start)
    first = origin + ((max(start, a) - origin) // width) * width
    for grid in range(first, min(stop, b), width):
        own_a, own_b = max(start, grid), min(stop, grid + width)
        read_a, read_b = max(start, own_a - halo), min(stop, own_b + halo)
        yield read_a, read_b, max(own_a, a), min(own_b, b)


def estimate(words, coords, engine, aligned, a, b, baseline=False):
    selected = (coords >= a) & (coords < b)
    ids = coords[selected]
    output = np.empty((len(ids), HOP), "<i2")
    original = np.empty_like(output) if baseline else None
    for run in np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1)+1):
        start, stop = int(coords[run[0]]), int(coords[run[-1]])+1
        if start >= b or stop <= a:
            continue
        for low, high, left, right in schedule(start, stop, aligned, a, b):
            q = int(run[0]) - start
            values = engine.acoustic(words[q+low:q+high])
            keep = slice(left-low, right-low)
            ix = int(np.searchsorted(ids,left))
            output[ix:ix+right-left] = engine.waveform(values, low)[keep]
            if baseline:
                original[ix:ix+right-left] = engine.waveform(values, 0)[keep]
    return output, original
