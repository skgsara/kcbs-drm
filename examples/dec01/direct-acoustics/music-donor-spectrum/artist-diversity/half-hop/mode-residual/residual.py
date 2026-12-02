"""Nonlinear TCX20 log-spectrum residual on overlapping signed 10 ms windows."""
import numpy as np

from prepare import h

EDGES = np.array([0, 2, 4, 7, 11, 16, 23, 32, 44, 59, 78, 101, 128, 159])
PASSBAND = np.clip((np.arange(1, 160)*50 - 450)/300, 0, 1)
LIMIT = np.log(2.5)
BLOCK = 512


def levels(wave):
    return np.log1p(np.abs(h.B._analysis(wave.ravel())[1:, 1:160]))


def features(wave, words):
    log = levels(wave)
    coarse = np.add.reduceat(log, EDGES[:-1], axis=1) / np.diff(EDGES)
    hops = np.arange(len(log))
    before, after = np.maximum(hops-1, 0), np.minimum(hops+1, len(log)-1)
    level = coarse.mean(axis=1, keepdims=True)
    shape = (coarse-level)/2
    first, b5, b6 = words[hops//2][:, [0, 5, 6]].astype(int).T
    gain_a, gain_b = (b5 & 127), ((b5 & 63) << 1) + (b6 >> 7)
    noise_a, noise_b = b6 >> 5, (b6 >> 4) & 7
    lt_a, lt_b = (b6 >> 4) & 1, (b6 >> 3) & 1
    direct = np.column_stack((np.eye(4)[first & 3], gain_a/64-1, gain_b/64-1,
                              np.abs(gain_a-gain_b)/64, gain_a == gain_b, noise_a/4-1, noise_b/4-1,
                              np.abs(noise_a-noise_b)/4, noise_a == noise_b, lt_a, lt_b, lt_a == lt_b))
    linear = np.column_stack((shape, (level-8)/3, (coarse[after]-coarse[before])/2,
                              (coarse[before]+coarse[after])/2-coarse, direct, hops % 2))
    linear = np.clip(linear, -5, 5)
    rng = np.random.default_rng(26937)
    directions = rng.standard_normal((linear.shape[1], 96)) / np.sqrt(linear.shape[1])
    bias = rng.uniform(-1, 1, 96)
    return np.column_stack((linear, np.tanh(linear @ directions + bias))), log


def train_rows(signed, words, stock):
    predictors, current = features(signed, words)
    target = levels(stock)
    coords = np.arange(len(current))
    raw = np.pad(stock.ravel().astype(float), (0,320))
    frames = np.lib.stride_tricks.sliding_window_view(raw,640)[::320]
    audible = np.mean(frames**2, axis=1) > (32768*.001)**2
    mask = (coords//2 < len(words)-1) & (coords//2 % 2 == 0) & (words[coords//2,0] >= 0xfc) & audible
    return predictors[mask], (target-current)[mask]


def prediction(x, model):
    return (x - model["mean"]) / model["scale"] @ model["coeff"] + model["offset"]


def fade(active):
    weights = np.broadcast_to(active[:,None], (len(active),640)).astype(float).ravel()
    edges = np.flatnonzero(np.diff(np.r_[False, active, False])).reshape(-1, 2)
    ramp = np.sin(np.linspace(0, np.pi/2, 80))**2
    for first, last in edges:
        weights[first*640:first*640+80] = ramp
        weights[last*640-80:last*640] = ramp[::-1]
    return weights


def synthesize(wave, gain, active):
    baseline = wave.ravel().astype(float)
    weight = fade(active)
    spectrum = h.B._analysis(baseline)
    part = spectrum[1:-1, 1:160]
    old = np.abs(part)
    new = np.expm1(np.maximum(0, np.log1p(old) + gain[:-1]))
    # Synthesize only the difference. Unity gain reproduces the exact signed input.
    residual = np.zeros_like(spectrum)
    residual[1:-1, 1:160] = (new-old) * h.B._phase(part)
    window = h.B.SCORE_WINDOW**2
    norm = np.zeros((len(spectrum)+1)*320)
    norm[:-320] = np.tile(window[:320], len(spectrum))
    norm[320:] += np.tile(window[320:], len(spectrum))
    values = baseline + weight*h.B._inverse(residual, norm)
    return np.clip(np.rint(values), -32768, 32767).astype("<i2").reshape(-1,640)


def adjustment(wave, words, ids, model, arm):
    """Compute only the bounded spans needed for each chronological block or roll."""
    if arm == "renderer":
        return np.broadcast_to(model["offset"], (len(ids),159))
    if arm == "shuffle":
        ids = (ids-200) % (2*len(wave))
    boundaries = np.r_[0, np.flatnonzero(np.diff(ids) != 1)+1, len(ids)]
    parts = []
    for a, b in zip(boundaries[:-1], boundaries[1:], strict=True):
        grid = ids[a:b]
        lo = max(0, grid[0]//2-2)
        hi = min(len(wave), grid[-1]//2+3)
        x, _ = features(wave[lo:hi], words[lo:hi])
        d = prediction(x[grid-2*lo], model)
        if arm == "shuffle":
            d[words[grid//2,0] < 0xfc] = 0
        parts.append(d)
    return np.concatenate(parts)


def render(wave, words, model, strength, arm="corrected"):
    if wave.shape != (len(words),640) or words.shape[1] != 33 or wave.dtype != np.int16:
        raise ValueError("Signed baseline and native words differ")
    result = np.empty_like(wave)
    active = words[:,0] >= 0xfc
    for first in range(0, len(wave), BLOCK):
        last = min(len(wave), first+BLOCK)
        lo, hi = max(0, first-2), min(len(wave), last+2)
        ids = np.arange(2*lo, 2*hi)
        predicted = adjustment(wave, words, ids, model, arm)
        delta = predicted - .5*predicted.mean(axis=1, keepdims=True)
        gain = strength * np.clip(delta, -LIMIT, LIMIT) * PASSBAND
        gain[~active[ids//2]] = 0
        y = synthesize(wave[lo:hi], gain, active[lo:hi])
        result[first:last] = y[first-lo:last-lo]
    if not np.array_equal(wave[~active], result[~active]):
        raise ValueError("Changed PCM outside TCX20 words")
    return result
