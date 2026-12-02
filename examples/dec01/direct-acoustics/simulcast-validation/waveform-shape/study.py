"""Native IQ receipts, shared permutations and final-PCM spectral measurements."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROTOCOL = "aee595e1a64f7eab411cbe1495baab358b98ccdfd96da101a11dec620767241f"
PROJECTION = "a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e"
EDGES = (200, 350, 500, 700, 950, 1250, 1650, 2150, 2800, 3400)
HOP = 640


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def observed(root, model=None):
    """Load only the 6140 receiver and the previously pinned DRM IQ."""
    if digest(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("protocol differs")
    spec = importlib.util.spec_from_file_location("prior_simulcast_estimate", HERE.parent / "predict.py")
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    if model is not None and digest(model) != prior.MODEL_HASH:
        raise ValueError("speech weights differ")
    prior.validate_capture(root / "6140-12k.cf32", root / "receiver")
    words, projection = prior.extract(root / "receiver")
    if projection != PROJECTION or words.shape != (1902, 33):
        raise ValueError("native projection differs")
    return words


def permutations(words):
    yield words
    modes = words[1:-1, 0]
    groups = [np.flatnonzero(modes == mode) + 1 for mode in np.unique(modes)]
    rng = np.random.Generator(np.random.PCG64(2026120201))
    for _ in range(39):
        order = np.arange(len(words))
        for group in groups:
            order[group] = rng.permutation(group)
        changed = words[order]
        if not np.array_equal(changed[:, 0], words[:, 0]):
            raise AssertionError("mode changed")
        yield changed


def wave_shape(fs):
    if fs.dtype != np.float32 or fs.shape != (1902*HOP,) or not np.isfinite(fs).all():
        raise ValueError("expected final 32 kHz full-scale float32 mono PCM with both context slots")
    windows = np.lib.stride_tricks.sliding_window_view(fs, 2*HOP)[HOP//2::HOP][:1900]
    if windows.shape != (1900, 2*HOP):
        raise ValueError("invalid native-rate analysis grid")
    power = np.abs(np.fft.rfft(windows * np.hanning(2*HOP), axis=1)) ** 2
    hz = np.fft.rfftfreq(2*HOP, 1 / 32000)
    b = np.stack([np.log(np.maximum(1e-12, power[:, (hz >= lo) & (hz < hi)].mean(axis=1)))
                  for lo, hi in zip(EDGES[:-1], EDGES[1:])], axis=1)
    return (b - b.mean(axis=1, keepdims=True)).reshape(190, 10, 9).mean(axis=1)


def pcm_hash(fs):
    return sha256(np.asarray(fs, dtype="<f4").tobytes()).hexdigest()


def store_arm(out, name, shapes, wave_hashes, peaks):
    matrix = np.stack(shapes)
    if matrix.shape != (40, 190, 9) or len(wave_hashes) != 40 or len(peaks) != 40:
        raise ValueError("incomplete paired controls")
    np.savez_compressed(out / (name + ".npz"), shape=matrix, wave_sha256=wave_hashes, peak=peaks)


def write_json(path, value):
    with path.open("x") as file:
        json.dump(value, file, indent=2, allow_nan=False)
        file.write("\n")
