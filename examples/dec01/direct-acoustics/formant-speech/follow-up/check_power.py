"""Independent direct-Fourier and time-domain checks on synthetic, symmetric PCM16."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import local_power

HOP = 160
SIZE = 640
FFT = 1024
PAD = 240
BANDS = ((3, 10), (10, 18), (18, 29), (29, 48), (48, 80), (80, 128))
WINDOW = .5 - .5*np.cos(2*np.pi*np.arange(SIZE)/SIZE)
BINS = np.arange(3, 128)
FOURIER = np.exp(-2j*np.pi*np.outer(BINS, np.arange(SIZE))/FFT)


def transform(samples):
    padded = np.pad(samples.astype(np.float64), PAD)
    frames = np.lib.stride_tricks.sliding_window_view(padded, SIZE)[::HOP]
    return (frames*WINDOW) @ FOURIER.T


def independent(samples, proposed, eligible):
    original = transform(samples)
    adjusted = original.copy()
    max_error = max_gain_error = 0.
    for start in range(0, len(eligible), 16):
        rows = np.arange(start, min(start+16, len(eligible)))[eligible[start:start+16]]
        if not len(rows):
            continue
        local = slice(start, min(start+16, len(eligible)))
        power = np.column_stack([np.sum(abs(original[local, lo-3:hi-3])**2, axis=1) for lo, hi in BANDS])
        gains, _ = local_power.normalized(proposed[local], power, eligible[local])
        for b, (lo, hi) in enumerate(BANDS):
            indices = np.ix_(rows, np.arange(lo-3, hi-3))
            before = original[indices]
            amplitudes = np.exp(proposed[rows, b])
            # Summing over bins and frames counts each interior positive bin
            # and its conjugate. No bins used in this test are DC or Nyquist.
            energy = 2*math.fsum((abs(before)**2).flat)
            tentative = 2*math.fsum((abs(before*amplitudes[:, None])**2).flat)
            expected = amplitudes*math.sqrt(energy/tentative) if energy else np.ones(len(rows))
            max_gain_error = max(max_gain_error, float(np.max(abs(gains[rows-start, b]-expected))))
            adjusted[indices] = before*expected[:, None]
            after = 2*math.fsum((abs(adjusted[indices])**2).flat)
            if energy:
                max_error = max(max_error, abs(after/energy-1.))
    delta = 2/FFT*((adjusted-original) @ FOURIER.conj()).real
    added = np.zeros(len(samples)+2*PAD)
    norm = np.zeros_like(added)
    for j, frame in enumerate(delta):
        s = slice(j*HOP, j*HOP+SIZE)
        added[s] += frame*WINDOW
        norm[s] += WINDOW**2
    d = added[PAD:-PAD]/norm[PAD:-PAD]
    rounded = np.rint(samples+d)
    result = np.clip(rounded, -32767, 32767).astype('<i2')
    return result, np.flatnonzero(abs(rounded)>32767), max_gain_error, max_error


def reanalysis(original, rendered, eligible):
    before, after = transform(original), transform(rendered)
    drifts = []
    for j in range(0, len(eligible), 16):
        rows = np.arange(j, min(j+16, len(eligible)))[eligible[j:j+16]]
        if not len(rows):
            continue
        for lo, hi in BANDS:
            indices = np.ix_(rows, np.arange(lo-3, hi-3))
            drifts.append(10*math.log10(np.sum(abs(after[indices])**2)/np.sum(abs(before[indices])**2)))
    return [min(drifts), max(drifts)]


def check():
    rng = np.random.default_rng(2026120240)
    frames = 276
    t = np.arange(HOP*frames)/32000
    # Both sides of several band boundaries, one out-of-band sinusoid, plus
    # noise and impulses at the two ends, one group cut and the chunk cut.
    base = 9200*np.sin(2*np.pi*281.25*t)+6700*np.cos(2*np.pi*312.5*t+.4)
    base += 4500*np.cos(2*np.pi*1500*t)+3300*np.sin(2*np.pi*4000*t)
    base += rng.normal(0, 850, len(t))
    samples = np.clip(np.rint(base), -32767, 32767).astype('<i2')
    samples[[0,2560,256*HOP,-1]] = [32767, -32767, 32767, -32767]
    eligible = np.zeros(frames, bool)
    eligible[[0,1,14,15,16,17,46,47,48,49,253,254,255,256,257,273,274,275]] = True
    proposal = np.zeros((frames, 6))
    proposal[eligible] = rng.uniform(-.8,.8,(eligible.sum(),6))
    # Check the implementation's bins, independent of Fourier and time-domain tests.
    for b, (lo, hi) in enumerate(BANDS):
        np.testing.assert_array_equal(np.flatnonzero(local_power.MASK[:, b]), np.arange(lo,hi))
    expected, clip, gain_error, energy_error = independent(samples, proposal, eligible)
    actual, actual_clip, reported = local_power.render(samples, proposal, eligible)
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(actual_clip, clip)
    assert gain_error < 2e-13 and max(energy_error, reported) < 2e-13

    silence = np.zeros_like(samples)
    single = np.zeros(frames,bool)
    single[::16] = True
    for pcm, proposed, take in ((samples, np.zeros_like(proposal), eligible),
                                (samples, np.zeros_like(proposal), np.zeros(frames,bool)),
                                (silence, proposal, eligible),
                                (samples, np.broadcast_to(.8,(frames,6))*single[:,None], single)):
        identity, clipping, _ = local_power.render(pcm, proposed, take)
        np.testing.assert_array_equal(identity, pcm)
        assert not len(clipping)
    # Ineligible *frame coefficients* stay at unity. Adjacent PCM may change only
    # within the union of the modified windows. The 5 ms tick starts at j*HOP.
    can_change = np.zeros(len(samples),bool)
    for j in np.flatnonzero(eligible):
        can_change[max(0,j*HOP-PAD):min(len(samples),j*HOP-PAD+SIZE)] = True
    difference = actual.astype('i4')-samples
    assert not np.any(difference[~can_change])
    outside = difference[~np.repeat(eligible,HOP)]
    drift = reanalysis(samples, actual, eligible)
    assert np.any(outside) and max(abs(v) for v in drift) > .1
    return dict(seed=2026120240, signed_sample_range=[-32767,32767], sample_rate_hz=32000,
                transform_samples=FFT, window_samples=SIZE, hop_samples=HOP,
                eligible_centers=int(eligible.sum()), total_centers=frames, samples=len(samples),
                exact_signed_pcm_matches=len(samples), rounded_out_of_range_samples=len(clip),
                max_abs_gain_error=gain_error, max_relative_coefficient_power_error=energy_error,
                renderer_reported_max_relative_coefficient_power_error=reported,
                reanalyzed_eligible_group_band_power_delta_db=drift,
                changed_pcm_outside_eligible_5ms_intervals=int(np.count_nonzero(outside)),
                max_pcm_change_outside_eligible_5ms_intervals=int(np.max(abs(outside))),
                changed_pcm_outside_eligible_20ms_windows=int(np.count_nonzero(difference[~can_change])),
                identity_conditions=["zero proposal", "empty eligibility", "zero signal", "one eligible center per group"],
                signed_pcm_sha256=hashlib.sha256(actual.tobytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        record = check()
    with args.output.open("x") as stream:
        stream.write(json.dumps(record, indent=2, allow_nan=False)+"\n")
