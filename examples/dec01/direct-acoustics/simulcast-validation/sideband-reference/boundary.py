"""Replay the registered interior window using only the first six seconds of AM IQ."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import hilbert, welch
from threadpoolctl import threadpool_limits

from receive_am import DELTA, FS, HERE, check_region, digest, dump, filt
from score import COUNT, PLAYBACK, PULSES, extract, timing, waveform_quality

REGISTRATION = 'b2fff411ef80c3f2d0f5a212920c7227b0298abe46b29b2c1c7c067f53d7e061'


def receive_prefix(source):
    # Read exactly the prefix. Filter state, the Hilbert transform and every RF
    # weight are local to this single six-second array.
    iq = np.fromfile(source, dtype='<c8', count=6 * FS)
    if iq.shape != (6 * FS,):
        raise ValueError('Short AM IQ prefix')
    sample = np.arange(len(iq))
    base = iq * np.exp(2j * np.pi * 54 * sample / FS)
    carrier = filt(base, 12, 'lowpass')
    modulation = filt(base * np.conj(carrier) / np.maximum(abs(carrier), 1e-30), (70, 5200), 'bandpass')
    quadrature = hilbert(modulation.imag).imag
    sidebands = np.stack((modulation.real - quadrature, modulation.real + quadrature))
    freq, power = welch(sidebands.reshape(2, 6, FS), fs=FS, nperseg=1024, noverlap=512, detrend=False)
    guard = np.median(power[..., (freq >= 3900) & (freq <= 4800)], axis=-1)
    weight = np.clip(guard[1] / np.maximum(guard.sum(axis=0), 1e-30), .1, .9)
    upper = np.interp(sample, (np.arange(6) + .5) * FS, weight)
    combined = filt(upper * sidebands[0] + (1 - upper) * sidebands[1], (100, 3400), 'bandpass')
    selected = slice(round((6 + DELTA) * FS), round((10.5 + DELTA) * FS))
    qc = check_region(sidebands[0, selected], sidebands[1, selected], combined[selected],
                      carrier[selected], base[selected])
    return combined, qc, weight.tolist(), hashlib.sha256(iq.tobytes()).hexdigest()


def run(cache, output):
    if digest(HERE / 'boundary-protocol.md') != REGISTRATION:
        raise ValueError('Sensitivity registration has changed')
    reference, qc, weights, iq_digest = receive_prefix(cache / '6100-12k.cf32')
    frozen = cache / 'extended/frozen/observed.npz'
    audio = cache / 'receiver-waveform/estimated-speech/estimate-001.wav'
    if digest(frozen) != PULSES or digest(audio) != PLAYBACK:
        raise ValueError('Frozen receiver data changed')
    lo, hi = 300, 525
    with np.load(frozen, allow_pickle=False) as z:
        observed, null = timing(z['pulses'][lo:hi], z['modes'][lo:hi], extract(reference), 6, 0, qc['eligible'])
    p = None
    passed = False
    if null is not None:
        p = np.minimum(1., 19 * (1 + np.sum(null >= observed['fixed'], axis=1)) / (1 + COUNT))
        passed = bool(np.all(p <= .025) and observed['fixed'] > observed['wrong_delay_max'])
    rate, data = wavfile.read(audio)
    if rate != 32000:
        raise ValueError('Wrong playback sample rate')
    estoi = waveform_quality(data[lo * 640:hi * 640], reference, lo, 0, -326) if passed else None
    dump(output, dict(registered_sensitivity_sha256=REGISTRATION, scorer_sha256=digest(Path(__file__)),
                      raw_am_sample_extent=[0, 6 * FS], raw_am_prefix_sha256=iq_digest,
                      drm_seconds=[6, 10.5], drm_frames=[lo, hi], known_primary_outcome=True,
                      upper_sideband_weights=weights, rf_quality=qc, pulse_statistics=observed,
                      bonferroni_19_word_and_sign_p=None if p is None else p.tolist(),
                      timing_pass=passed, estoi=estoi, additional_seconds=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.cache, args.output)
