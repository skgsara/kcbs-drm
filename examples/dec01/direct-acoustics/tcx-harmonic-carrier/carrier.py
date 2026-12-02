"""Filter a noise carrier with the full union of directly observed long-term period bounds."""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "on-air-music-quality"))
import predict as prior
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields

model = prior.model
FIELDS = np.broadcast_to(prior.VISIBLE, (33,))
FREQUENCIES = np.fft.rfftfreq(model.WIDTH, 1 / model.RATE)


def field_evidence(words):
    """Return both received intervals in 12.8 kHz samples, or None if unavailable."""
    if words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8 or np.any(words[:, ~FIELDS]):
        raise ValueError("expected complete universal projection with zero-filled absent octets")
    result = []
    for word in words:
        observed = tcx_ltp_pitch_fields(word, FIELDS)
        result.append((observed["short_lag_samples"], observed["long_lag_samples"]) if observed else None)
    return result


def shuffle_evidence(evidence, modes):
    active = np.array([e is not None for e in evidence])
    result = list(evidence)
    for mode in np.unique(modes[active]):
        selected = np.flatnonzero(active & (modes == mode))
        donor = np.random.default_rng([20261216, int(mode)]).permutation(selected)
        for i, j in zip(selected, donor, strict=True):
            result[i] = evidence[j]
    return result


def period_union(evidence):
    (a, b), (c, d) = sorted(evidence)
    if not (0 < a < b and 0 < c < d):
        raise ValueError("invalid period intervals")
    return ((a, max(b, d)),) if c <= b else ((a, b), (c, d))


@lru_cache(maxsize=256)
def transfer(evidence):
    intervals = period_union(evidence)
    total = sum(b-a for a, b in intervals)
    response = np.ones(len(FREQUENCIES), dtype=np.complex128)
    for m in (1, 2, 3):
        for a, b in intervals:
            freq = FREQUENCIES * (m / 12800)
            response += (2**-m) * ((b-a) / total) * (
                np.exp(-1j * np.pi * freq * (a+b)) * np.sinc(freq * (b-a)))
    response[[0, -1]] = response[[0, -1]].real
    return response


def preserve_band_power(mag, response):
    before = np.bincount(model.BAND_ID, weights=mag**2, minlength=model.BANDS)
    after = np.bincount(model.BAND_ID, weights=(mag * np.abs(response))**2, minlength=model.BANDS)
    return response * np.sqrt(before / after)[model.BAND_ID]


def render(bands, coordinates, evidence):
    """One independently inferred contiguous run, rendered at the original fixed time origin."""
    if len(bands) != len(evidence) or len(bands) != len(coordinates) or np.any(np.diff(coordinates) != 1):
        raise ValueError("invalid evidence or noncontiguous coordinates")
    hop, width = model.HOP, model.WIDTH
    out = np.zeros(len(coordinates)*hop + hop)
    norm = np.zeros_like(out)
    for i, (band, coord, pair) in enumerate(zip(bands, coordinates, evidence, strict=True)):
        coord = int(coord)
        rng = np.random.default_rng([20261212, coord & 0xffffffff, coord >> 32])
        phase = rng.uniform(-np.pi, np.pi, len(model.BIN_MEL))
        phase[[0, -1]] = np.where(phase[[0, -1]] >= 0, 0., np.pi)
        mag = np.exp(np.interp(model.BIN_MEL, model.CENTERS, band))
        spectrum = mag * np.exp(1j*phase)
        if pair is not None:
            spectrum *= preserve_band_power(mag, transfer(pair))
        window = slice(i*hop, i*hop + width)
        out[window] += np.fft.irfft(spectrum) * model.WINDOW
        norm[window] += model.WINDOW**2
    keep = slice(hop//2, hop//2 + len(coordinates)*hop)
    return (out[keep] / norm[keep]).reshape(-1, hop)


def infer_one(fit, projection):
    # Reuse the exact prior IQ-only 32-band predictions and baseline waveform.
    baseline = prior.infer_one(fit, projection)
    coords = baseline["coordinates"]
    ordered = baseline["arms"]["ordered"]
    with np.load(projection, allow_pickle=False) as d:
        present = d["direct_octet_mask"][:, :, prior.VISIBLE].all(axis=2)
        ids = (d["ticks"].astype(np.int64)[:, None]*20 + np.arange(20))[present]
        if not np.array_equal(ids, coords):
            raise ValueError("spectrum and pitch coordinates differ")
        words = np.where(prior.VISIBLE, d["direct_octets"][present], np.uint8(0))
    modes = words[:, 0]
    evidence = field_evidence(words)
    shuffled = shuffle_evidence(evidence, modes)
    bands = ordered["log_bands"]
    arms = {"baseline": ordered}
    neighboring = np.zeros(len(coords), bool)
    active = np.array([p is not None for p in evidence])
    runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    for label, pairs in (("ordered", evidence), ("within_mode_shuffle", shuffled)):
        audio = np.empty_like(ordered["waveform"])
        for run in runs:
            first, stop = run[0], run[-1] + 1
            audio[run] = render(bands[run], coords[run], pairs[first:stop])
            eligible = active[run]
            neighboring[run] = eligible | np.r_[False, eligible[:-1]] | np.r_[eligible[1:], False]
        arms[label] = dict(log_bands=bands, waveform=audio)
    baseline.update(arms=arms, evidence=evidence, shuffled=shuffled, neighboring=neighboring, modes=modes)
    return baseline
