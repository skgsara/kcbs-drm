"""Measure the signed contribution of physically complete KCBS ACELP tracks."""
from hashlib import blake2b
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[8]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_direct_pulses import fixed_codebook_pulses
from receiver_acelp_layout import core_field_words

# A 10 ms core transform has 100 Hz bin separation. Every band has at least
# two independent positive-frequency bins. No interpolated fine resolution.
BANDS = ((100, 300), (300, 600), (600, 900), (900, 1300),
         (1300, 1800), (1800, 2600), (2600, 3400))
FEATURE_NAMES = ('pulse_energy', 'first_subframe_energy_fraction',
                 'signed_dot_10ms', 'signed_dot_first_5ms', 'signed_dot_last_5ms',
                 *(f'pulse_power_fraction_{lo}_{hi}' for lo, hi in BANDS),
                 *(f'real_normalized_cross_power_{lo}_{hi}' for lo, hi in BANDS))


def _randomize(words, masks, pulses):
    # Only physically observed bytes and their mask select this word's
    # permutation. Hidden poison, row reordering and unrelated words cannot
    # change it. Use a separate affine permutation and sign mask per track.
    visible = np.ascontiguousarray(np.column_stack((np.where(masks, words, 0),
                                                   np.packbits(masks, axis=1))))
    seeds = b''.join(blake2b(row, digest_size=64, person=b'KCBS-pulse-v1').digest()
                     for row in visible)
    seed = np.frombuffer(seeds, dtype='<u4').reshape(-1, 4, 4, 1)
    position = np.arange(16, dtype=np.uint32)
    perm = ((2 * ((seed >> 4) & 7) + 1) * position + (seed & 15)) & 15
    sign = 1 - 2 * (((seed >> (16 + position)) & 1).astype(np.int8))
    tracks = pulses.reshape(-1, 4, 16, 4).swapaxes(2, 3)
    randomized = np.take_along_axis(tracks, perm, axis=-1) * sign
    return randomized.swapaxes(2, 3).reshape(pulses.shape)


def observed_tracks(words, mask, *, shuffled=False):
    """Return raw (N,4,64) contributions and exact (N,4,4) track flags.

    An unsupported track contributes zero to the partial sum. Its unknown
    samples have no acoustic interpretation and are marked only by the flags.
    The control preserves the 16-position absolute-value histogram of each
    track, including the decoder's ±2 value for two coincident pulses.
    """
    words, mask = np.asarray(words), np.asarray(mask)
    if words.ndim != 2:
        raise ValueError('expected an (N,33) native word matrix')
    pulse, tracks = fixed_codebook_pulses(core_field_words(words, mask), mask)
    if shuffled and len(words):
        pulse = _randomize(words, mask, pulse)
    return pulse, tracks


def _normalized_dot(pulse, carrier):
    denom = np.sqrt(np.sum(pulse*pulse, axis=-1) * np.sum(carrier*carrier, axis=-1))
    return np.divide(np.sum(pulse*carrier, axis=-1), denom, out=np.zeros_like(denom), where=denom > 0)


def _features(pulse, observed, carrier):
    power = (pulse*pulse).sum(axis=1)
    fraction = np.divide((pulse[:, :64]**2).sum(axis=1), power, out=np.zeros_like(power), where=power > 0)
    # Direct sample products use only coordinates on observed tracks in both
    # numerator and denominator. The complete station waveform is observable
    # independently and supplies the comparison spectrum below.
    weighted = np.where(observed, carrier, 0.)
    cols = [power, fraction, _normalized_dot(pulse, weighted),
            _normalized_dot(pulse[:, :64], weighted[:, :64]),
            _normalized_dot(pulse[:, 64:], weighted[:, 64:])]
    px = np.fft.rfft(pulse)
    cy = np.fft.rfft(carrier)
    pp = np.abs(px)**2
    cc = np.abs(cy)**2
    pc = (px * np.conj(cy)).real
    total = pp[:, 0] + pp[:, -1] + 2 * pp[:, 1:-1].sum(axis=1)
    coherence = []
    for lo, hi in BANDS:
        bins = slice(lo//100, hi//100)
        pband = pp[:, bins].sum(axis=1)
        denom = np.sqrt(pband * cc[:, bins].sum(axis=1))
        cols.append(np.divide(2*pband, total, out=np.zeros_like(total), where=total > 0))
        coherence.append(np.divide(pc[:, bins].sum(axis=1), denom, out=np.zeros_like(denom), where=denom > 0))
    return np.column_stack(cols + coherence)


def halfword_features(words, mask, carrier, *, shuffled=False):
    """Return 2N consecutive 10 ms rows with the same beginning as the carrier.

    Supply uint8 words and boolean physical masks (N,33), along with the
    aligned 32 kHz mono station carrier (640*N int16 samples or floats).
    No terminal centered-STFT endpoint is returned. `mode` is the original
    first-octet family (−1 when its octet is missing). Bit 4*s+t in `layout`
    signals complete track t of constituent 5 ms subframe s=0,1. `group`
    distinguishes original mode, halfword parity and the exact eight flags.
    """
    words, mask = np.asarray(words), np.asarray(mask)
    carrier = np.asarray(carrier)
    if carrier.shape != (640*len(words),) or (carrier.dtype != np.int16 and carrier.dtype.kind != 'f'):
        raise ValueError('expected 640 signed 32 kHz mono samples per 20 ms word')
    if carrier.dtype.kind == 'f' and not np.isfinite(carrier).all():
        raise ValueError('nonfinite station carrier')
    pulse, tracks = observed_tracks(words, mask, shuffled=shuffled)
    count = 2 * len(words)
    mode = np.repeat(np.where(mask[:, 0], (words[:, 0] & 252).astype(np.int16), -1), 2)
    known = tracks.reshape(count, 8)
    layout = np.packbits(known, axis=1, bitorder='little').ravel()
    coverage = known.sum(axis=1, dtype=np.uint8)
    group = (mode.astype(np.int32) + 1)*512 + (np.arange(count, dtype=np.int32)%2)*256 + layout
    result = np.zeros((count, len(FEATURE_NAMES)), dtype=np.float32)
    if count:
        # resample_poly compensates the symmetric FIR group delay so sample 0
        # is the same coordinate on both grids. A zero extension is used only
        # at the ends of the supplied recording, never at internal words.
        core = resample_poly(carrier.astype(np.float32), 2, 5).reshape(count, 128)
        right = pulse.reshape(count, 128)
        for start in range(0, count, 256):
            sel = slice(start, min(start+256, count))
            observed = np.tile(known[sel].reshape(-1, 2, 4), (1, 1, 16)).reshape(-1, 128)
            result[sel] = _features(right[sel].astype(np.float64), observed, core[sel].astype(np.float64))
    return dict(features=result, support=coverage > 0, coverage=coverage, mode=mode, layout=layout, group=group)
