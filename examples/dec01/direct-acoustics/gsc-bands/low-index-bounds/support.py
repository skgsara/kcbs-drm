"""Joint support for the first eight INACTIVE GSC bands from masked codec words."""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_gsc_codebooks import BAND_MEANS, LOW_SHAPE_1, LOW_SHAPE_2, MEAN_CODEBOOK, MEAN_OFFSET
from evs_direct_gsc_envelope import BAND_EDGES_HZ

TILT = np.arange(8, dtype=np.float32) * np.float32(3.5 / 20) / 16
MEANS = MEAN_CODEBOOK + MEAN_OFFSET[0]
SHAPES = (LOW_SHAPE_1 + BAND_MEANS[:4], LOW_SHAPE_2 + BAND_MEANS[4:8])


def fields(words, masks):
    """Emit accepted row, first bit, followed by (known-bit mask, observed value) per index."""
    words = np.asarray(words)
    masks = np.asarray(masks, dtype=bool)
    if words.dtype != np.uint8 or words.ndim != 2 or words.shape[1] != 33 or words.shape != masks.shape:
        raise ValueError("Expected 33 octets and one validity flag per octet")
    eligible = masks[:, 0] & masks[:, 5] & ((words[:, 0] & 0xfc) == 0x74)
    band = words[:, 5] & 15
    no_pitch = eligible & (band == 0)
    adaptive = eligible & ((words[:, 5] & 16) == 0) & (band >= 1) & (band <= 10)
    row = np.flatnonzero(no_pitch | adaptive)
    start = np.where(no_pitch[row], 48, 72)
    signatures = np.empty((len(row), 6), dtype=np.uint8)
    for i, (offset, width) in enumerate(((0, 6), (6, 6), (12, 5))):
        pos = start[:, None] + offset + np.arange(width)
        weights = 1 << np.arange(width-1, -1, -1)
        octets = words[row[:, None], pos // 8]
        bits = (octets >> (7-pos%8)) & 1
        known = masks[row[:, None], pos // 8]
        signatures[:, 2*i] = known @ weights
        signatures[:, 2*i+1] = (known & bits) @ weights
    return row, start, signatures


def indices(width, mask, value):
    ix = np.arange(1 << width)
    return ix[(ix & mask) == value]


@lru_cache(maxsize=2048)
def factors(key):
    """Return exact float32 factor tables [mean, selector, band], sharing the same mean index."""
    mm, mv, am, av, bm, bv = key
    m = indices(6, mm, mv)
    a = indices(6, am, av)
    b = indices(5, bm, bv)
    if not len(m) or not len(a) or not len(b):
        raise ValueError("Empty selector support")
    parts = []
    for f, codes in enumerate((a, b)):
        level = MEANS[m, None] - TILT[4*f:4*f+4]
        parts.append(SHAPES[f][codes][None, :, :] + level[:, None, :])
    return m, a, b, parts[0], parts[1]


def joint(key):
    """Materialize legal 8-vectors only, for one triple of selector fragments."""
    means, a, b, left, right = factors(key)
    shape = (len(means), len(a), len(b), 4)
    return np.concatenate((np.broadcast_to(left[:, :, None, :], shape),
                           np.broadcast_to(right[:, None, :, :], shape)), axis=-1).reshape(-1, 8)


@lru_cache(maxsize=2048)
def moments(key):
    """Count multiplicities over indices, preserving joint mean/selector covariance."""
    support = joint(key).astype(np.float64)
    center = support.mean(axis=0)
    centered = support - center
    return dict(count=len(support), minimum=support.min(axis=0), maximum=support.max(axis=0),
                levels=np.array([len(np.unique(col)) for col in support.T]), centroid=center,
                covariance=(centered.T @ centered) / len(support))
