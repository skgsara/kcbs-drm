"""Route two frozen specialist waveforms using the observed EVS first-octet mode."""
import numpy as np


HOP = 640
REGISTERED_PROTOCOL = "a37abd9d20f0b2aebb86ce57dbc4e4fbf507e6d191aa07c62e2ec471f84a3bc8"


def proportions(modes):
    modes = np.asarray(modes)
    if modes.dtype != np.uint8 or modes.ndim != 1:
        raise ValueError("expected a one-dimensional uint8 first-octet sequence")
    if not len(modes):
        return np.empty(0, bool), np.empty(0, np.float64)
    indices = np.arange(len(modes))
    low, high = np.maximum(indices - 20, 0), np.minimum(indices + 21, len(modes))
    cumulative = np.concatenate(([0], np.cumsum(modes >= 0xf8, dtype=np.int64)))
    decisions = 5 * (cumulative[high] - cumulative[low]) >= 2 * (high - low)
    coefficients = np.array([1, 2, 3, 2, 1], dtype=np.float64) / 9
    centers = np.convolve(np.pad(decisions, (2, 2), mode="edge"), coefficients, mode="valid")
    # Represent the pure endpoints exactly, including across silent and clipped specialist samples.
    centers[np.isclose(centers, 1, rtol=0, atol=1e-15)] = 1.
    return decisions, centers


def mix(modes, speech, music):
    """Mix on one real contiguous run; integer specialist waveforms share a 32 kHz clock."""
    _, centers = proportions(modes)
    speech = np.asarray(speech)
    music = np.asarray(music)
    if (speech.dtype != np.dtype("<i2") or music.dtype != speech.dtype or music.shape != speech.shape
            or speech.shape not in ((len(centers), HOP), (len(centers) * HOP,))):
        raise ValueError("expected equally shaped signed PCM16, with 640 samples per received word")
    if not len(centers):
        return speech.copy(), centers
    s, m = speech.reshape(-1), music.reshape(-1)
    output = np.empty_like(s)
    center_times = (np.arange(len(centers)) + .5) * HOP
    for first in range(0, len(s), 512 * HOP):
        stop = min(first + 512 * HOP, len(s))
        alpha = np.interp(np.arange(first, stop) + .5, center_times, centers)
        values = (1 - alpha) * s[first:stop] + alpha * m[first:stop]
        output[first:stop] = np.clip(np.rint(values), -32768, 32767).astype("<i2")
    return output.reshape(speech.shape), centers
