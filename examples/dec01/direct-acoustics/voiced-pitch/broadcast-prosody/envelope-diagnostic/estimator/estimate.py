"""Predict time-varying speech-band gains using only projected fields and signed audio."""
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from diagnose import CENTERS, FREQ, WINDOW, frames, taper
from forecast import ROOT, WORK, checked, read, save, sha

sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_fec import generic_fec_class
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_gsc_envelope import gsc_envelope
from evs_direct_lsf import midpoint_lsf_weights
from evs_gsc_codebooks import LOW_SHAPE_1, LOW_SHAPE_2, MEAN_CODEBOOK
from evs_lsf_endpoint_bounds import endpoint_bounds
from voiced import estimate_trajectory, generic_pitch_pairs, voiced_pitch_bounds

PIN = "d90be36903683164b943b210ee3b2df23757d69cd0acb158138011221f08e8ac"
OUT = WORK / "envelope-estimator"
BINS = (FREQ > 100) & (FREQ < 3400)
NODES = np.log(np.r_[100, CENTERS, 3400])
BLEND = np.array([np.interp(np.log(FREQ[BINS]), NODES, row) for row in np.eye(17)[1:-1]])
BAND_MASK = np.array([(FREQ >= f*2**(-1/6)) & (FREQ < f*2**(1/6)) for f in CENTERS], float)


def powers(wave):
    rows = frames(wave)
    out = np.empty((len(rows), len(CENTERS)))
    for i in range(0, len(rows), 256):
        z = np.fft.rfft(rows[i:i+256] * WINDOW)
        out[i:i+len(z)] = (z.real**2 + z.imag**2) @ BAND_MASK.T
    return out


def levels(energy):
    # Per-recording level calibration uses carrier power even on inference.
    mean = max(float(energy.sum(1).mean()), 1e-20)
    return 10 * np.log10(np.maximum(energy/mean, 1e-9))


def gain_features(words, masks):
    bits = np.unpackbits(words, axis=1)
    known = np.repeat(masks, 8, axis=1)
    family = words[:, 0] & 252
    b = words[:, 5]
    n = len(b)
    result = np.full((n, 9), np.nan)
    inactive = (family == 0x74) & masks[:, 0] & masks[:, 5]
    band = b & 15
    noisy = (family == 0x68) & masks[:, 0] & masks[:, 5] & ((b & 128) != 0)
    layouts = ((48, inactive & (band == 0)), (72, inactive & (band >= 1) & (band <= 10) & ((b & 16) == 0)),
               (156, noisy & (((b>>3) & 15) >= 1) & (((b>>3) & 15) <= 10)))
    for start, active in layouts:
        ii = np.flatnonzero(active)
        for offset, width, book, cols in ((0, 6, MEAN_CODEBOOK[:, None], slice(0, 1)),
                                          (6, 6, LOW_SHAPE_1, slice(1, 5)), (12, 5, LOW_SHAPE_2, slice(5, 9))):
            # Public 13.2 kbit/s SWB index order in lib_com/gs_gains.c.
            b0 = start+offset
            place = 1 << np.arange(width-1, -1, -1)
            val = bits[ii, b0:b0+width] @ place
            mask = known[ii, b0:b0+width] @ place
            for mk, v in np.unique(np.c_[mask, val & mask], axis=0):
                if mk:
                    keep = (mask == mk) & ((val & mask) == v)
                    rows = book[(np.arange(len(book)) & mk) == v]
                    result[ii[keep], cols] = rows.mean(axis=0)
    return result


def native_features(w, m, coords):
    family = w[:, 0] & 252
    mode = w[:, 0] >> 3
    families = m[:, 0, None] & (mode[:, None] == np.arange(32))
    fec = generic_fec_class(w, m)
    _, energy = scaled_innovation_energy(w, m)
    _, lsf = midpoint_lsf_weights(w, m)
    low, high, _ = endpoint_bounds(w, m, coords)
    g = joint_gain_bounds(w, m)
    relative, absolute = gsc_envelope(w, m)
    base = gain_features(w, m)
    p, q, _ = voiced_pitch_bounds(w, m)
    pitched = np.isfinite(p).all(1)
    period = np.full(len(w), np.nan)
    period[pitched] = estimate_trajectory(coords[pitched], p[pitched], q[pitched])[:, -1]
    generic = generic_pitch_pairs(w, m)[:, :, -1]
    exact = np.isfinite(generic).all(1) & (generic[:, 0] == generic[:, 1])
    period[exact] = generic[exact, 0]
    support = m[:, 0] & m[:, 6] & m[:, 5] & (family == 0xfc)
    early = (w[:, 5] & 127).astype(float)
    late = 2*(w[:, 5] & 63) + (w[:, 6]>>7)
    tcx = np.where(support, .5*(early+late), np.nan)
    group = np.column_stack((energy, period, tcx, base, relative[:, :8], absolute[:, 8:12],
                             g.pitch_mean, g.correction_mean))
    mode_features = np.column_stack((families, fec[:, None] == np.arange(4), m.mean(1)))
    compact = np.column_stack((mode_features, placeholders(group)))
    # Current endpoint intervals are in Hz. Midpoint and width can differ
    # meaningfully even if the endpoints span several neighboring formants.
    fine = placeholders(np.column_stack((lsf, .5*(low+high), high-low, g.visible_bits)))
    return np.column_stack((compact, fine)), compact, pitched | exact


def placeholders(values):
    return np.column_stack((np.nan_to_num(values), np.isfinite(values)))


def observation(path, first, words):
    with np.load(path, allow_pickle=False) as z:
        ticks = z["ticks"].astype(np.int64)
        raw = z["direct_octets"].reshape(-1, 33)
        mask = z["direct_octet_mask"].reshape(-1, 33)
        c = (20*ticks[:, None] + np.arange(20)).ravel()
    if not np.all(np.diff(c) > 0):
        raise ValueError("Unordered native coordinates")
    i = c - int(first)
    keep = (i >= 0) & (i < words)
    w = np.zeros((words, 33), np.uint8)
    m = np.zeros_like(w, bool)
    w[i[keep]] = raw[keep]
    m[i[keep]] = mask[keep]
    w[~m] = 0
    return w, m, np.arange(words, dtype=np.int64) + int(first)


def design(carrier, native, first):
    wave = wavfile.read(carrier, mmap=True)[1]
    if wave.dtype != np.int16 or len(wave) % 640:
        raise ValueError("Expected 32 kHz signed native word audio")
    w, m, c = observation(native, first, len(wave)//640)
    word, compact, pitch = native_features(w, m, c)
    en = powers(wave)
    log = levels(en)
    n = len(w)
    hop = np.arange(2*n+1)
    t = np.minimum(hop//2, n-1)
    # At word boundaries include both adjacent sides; the fit learns
    # their contribution to each centered 40 ms analysis window.
    neighbors = [compact[np.clip(t+d, 0, n-1)] for d in (-2, -1, 1, 2)]
    envelope = [log, np.gradient(log, axis=0)]
    for width in (5, 21, 51):
        sm = uniform_filter1d(log, width, axis=0, mode="nearest")
        envelope.append(log-sm)
    feature = np.column_stack((word[t], *neighbors, *envelope, hop%2, pitch[t])).astype(np.float32)
    eligible = (m.any(1) & wave.reshape(-1, 640).any(1))
    return feature, eligible[t], pitch[t], en, wave


def waveform(wave, db, active):
    # Bound synthesis memory on long recordings by processing batches of frames.
    rows = frames(wave)
    if db.shape != (len(rows), len(CENTERS)):
        raise ValueError("Gain schedule differs from native audio clock")
    output = np.zeros(len(wave)+1280)
    norm = np.zeros_like(output)
    for i in range(0, len(rows), 256):
        block = rows[i:i+256]
        z = np.fft.rfft(block*WINDOW)
        z[:, BINS] *= np.power(10., (np.clip(db[i:i+len(z)], -18, 18) @ BLEND)/20)
        time = np.fft.irfft(z) * WINDOW
        for j, x in enumerate(time, i):
            output[320*j:320*j+1280] += x
            norm[320*j:320*j+1280] += WINDOW**2
    y = output[640:640+len(wave)] / norm[640:640+len(wave)]
    eligible_words = active[::2][:-1]
    y = wave+taper(eligible_words)*(y-wave)
    peak = float(abs(y).max(initial=0))
    factor = min(1., 31456 / max(1., peak))
    val = np.rint(y*factor).astype("<i2")
    silent = ~wave.reshape(-1, 640).any(1)
    health = dict(gain=factor, peak=int(abs(val.astype(np.int32)).max(initial=0)),
                  filled_silent_words=int(val.reshape(-1, 640)[silent].any(1).sum()),
                  rails=int(((val == -32768) | (val == 32767)).sum()))
    return val, health
