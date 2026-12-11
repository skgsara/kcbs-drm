"""Look for a repeated, shared amplitude pulse in two overlapping RF IQ recordings.

This is an RF power test, not a test of the programme audio envelope. The script reads each
recording from its own skip time in 20 ms blocks. For each block it applies a Hann window and an
FFT and averages the power in two bands of absolute frequency: in-band, 300 to 4100 Hz, and outer,
5000 to 5700 Hz. The levels are in dB. Both level series are cut to their common length.

The common interval is split into early and late halves, and each half is linearly detrended. For
each recording and band, a Welch spectrum of the level series gives up to 8 of the strongest local
peaks between 0.2 and 12 Hz, as (Hz, power over the median power in that range). The in-band
series of the two recordings are cross-correlated at lags up to 2 seconds (100 blocks). So are the
in-band minus outer power ratios. The lag with the largest absolute correlation is reported.

The localized test splits the common in-band series into non-overlapping 40-second windows. In
each window it keeps periodogram peaks between 0.2 and 10 Hz that are at least 10 times a 31-bin
median floor. A peak is shared when the other recording has a peak within one bin (0.025 Hz). A
pulse candidate is a shared peak with a shared peak within one bin in the next window too. An
isolated peak in one window does not count.

Inputs:
first, second: 16-bit stereo IQ WAV files. The rate must be at least 12 kHz and a multiple of
50 Hz, so that each 20 ms block holds whole samples.
--first-skip, --second-skip (required): seconds to skip at the start of each file.
--seconds (default 500): longest interval to read, in seconds. It must be at least 60, and
each file must hold at least 60 seconds after its skip.
All times must be finite and nonnegative.
--out (required): path of the JSON report. The file must not exist yet.

Outputs:
The --out JSON has seconds (the common length), results.early and results.late, localized_inband
and a note. Each half has first_inband, second_inband, first_outer and second_outer peak lists,
inband_correlation and power_ratio_correlation (lag in seconds and correlation).
localized_inband has window_seconds, windows, shared_peaks_hz per window and
adjacent_window_matches (start_seconds and hz of each pulse candidate).
The script prints the pulse candidates, then for each half the first 4 in-band peaks of each
recording and both cross-correlations. A negative or non-finite time ends it with argparse's exit
status 2. A WAV file with the wrong channel count, sample width or rate raises ValueError. So do a
--seconds value below 60 and a file with less than 60 seconds after its skip. A file that is not a
PCM WAV raises wave.Error. A file shorter than 8 bytes, or one whose fmt chunk is cut short,
raises EOFError instead.

Used by:
README.md, section "Render the contributed November recording", points to this script for a
pre-programme RF pulse check. In one June pair on 3205 and 6140 kHz no shared pulse persisted
across adjacent 40-second windows of the common interval. A planted 0.8 Hz modulation passed the
same check.
Tests: scripts/test_capture_layout.py checks localized_pulses.
"""
import argparse
import json
from pathlib import Path
import wave

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import detrend, periodogram, welch

STEP = .02
BANDS = ((300, 4100), (5000, 5700))


def band_power(path, start, seconds):
    rows = []
    with wave.open(str(path), 'rb') as wav:
        rate = wav.getframerate()
        if wav.getnchannels() != 2 or wav.getsampwidth() != 2:
            raise ValueError(f'{path.name}: expected 16-bit IQ stereo')
        block = int(rate*STEP)
        if rate < 12000 or rate % 50:
            raise ValueError(f'{path.name}: expected at least 12 kHz with whole 20 ms sample blocks')
        start_sample = round(start*rate)
        available = min(round(seconds/STEP), (wav.getnframes()-start_sample)//block)
        if available < 60/STEP:
            raise ValueError(f'{path.name}: need at least 60 seconds within the recording')
        wav.setpos(start_sample)
        freq = abs(np.fft.fftfreq(block, 1/rate))
        masks = [(freq >= lo) & (freq < hi) for lo, hi in BANDS]
        window = np.hanning(block)
        while available:
            count = min(available, 5000)
            iq = np.frombuffer(wav.readframes(count*block), dtype='<i2').reshape(count, block, 2)
            spectrum = np.fft.fft((iq[:, :, 0] + 1j*iq[:, :, 1])*window, axis=1)
            power = np.abs(spectrum)**2
            rows.append(np.stack([power[:, mask].mean(axis=1) for mask in masks], axis=1))
            available -= count
    return 10*np.log10(np.maximum(np.concatenate(rows), 1))


def peaks(level):
    f, p = welch(level, fs=1/STEP, nperseg=5000, detrend='linear')
    indexes = np.flatnonzero((f >= .20) & (f <= 12) &
                             (p > np.roll(p, 1)) & (p > np.roll(p, -1)))
    floor = np.median(p[(f >= .20) & (f <= 12)])
    return [(round(float(f[i]), 3), round(float(p[i]/floor), 2))
            for i in sorted(indexes, key=lambda i: -p[i])[:8]]


def compare(x, y):
    def at_shift(lag):
        xc, yc = (x[:-lag],y[lag:]) if lag > 0 else ((x[-lag:],y[:lag]) if lag < 0 else (x,y))
        return float(np.corrcoef(xc,yc)[0,1])
    lag = max(range(-100, 101), key=lambda n: abs(at_shift(n)))
    return dict(seconds=round(lag*STEP, 2), correlation=round(at_shift(lag), 4))


def localized_pulses(x, y, seconds=40):
    """Require a common excess in two adjacent windows, not an isolated peak."""
    width = round(seconds/STEP)

    def bins(signal):
        freq, power = periodogram(signal, fs=1/STEP, window='hann', detrend='linear')
        floor = np.maximum(median_filter(power, size=31), 1e-20)
        relative = power/floor
        return np.flatnonzero((freq >= .2) & (freq <= 10) & (relative >= 10)
                              & (relative > np.roll(relative, 1))
                              & (relative > np.roll(relative, -1)))

    hits = []
    n = min(len(x), len(y))
    for start in range(0, n-width+1, width):
        first = bins(x[start:start+width])
        second = bins(y[start:start+width])
        hits.append([int(idx) for idx in first if np.any(np.abs(second-idx) <= 1)])
    hz = 1/(width*STEP)
    persistent = [dict(start_seconds=round(i*width*STEP, 2), hz=round(bin_id*hz, 3))
                  for i, (left, right) in enumerate(zip(hits,hits[1:]))
                  for bin_id in left if any(abs(bin_id-next_id) <= 1 for next_id in right)]
    return dict(window_seconds=seconds, windows=len(hits),
                shared_peaks_hz=[[round(idx*hz,3) for idx in row] for row in hits],
                adjacent_window_matches=persistent)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('first', type=Path)
    ap.add_argument('second', type=Path)
    ap.add_argument('--first-skip', type=float, required=True)
    ap.add_argument('--second-skip', type=float, required=True)
    ap.add_argument('--seconds', type=float, default=500)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    if not all(np.isfinite(x) and x >= 0 for x in (a.first_skip, a.second_skip, a.seconds)):
        ap.error('times must be finite and nonnegative')
    x = band_power(a.first, a.first_skip, a.seconds)
    y = band_power(a.second, a.second_skip, a.seconds)
    n = min(len(x),len(y))
    report = dict(seconds=round(n*STEP, 2), results={},
                  localized_inband=localized_pulses(x[:n,0], y[:n,0]),
                  note='RF power test, not the programme audio envelope.')
    for lab, s in [('early',slice(0,n//2)), ('late',slice(n//2,n))]:
        xs, ys = detrend(x[s],axis=0), detrend(y[s],axis=0)
        report['results'][lab] = dict(first_inband=peaks(xs[:,0]), second_inband=peaks(ys[:,0]),
                                      first_outer=peaks(xs[:,1]),second_outer=peaks(ys[:,1]),
                                      inband_correlation=compare(xs[:,0],ys[:,0]),
                                      power_ratio_correlation=compare(xs[:,0]-xs[:,1],ys[:,0]-ys[:,1]))
    with a.out.open('x', encoding='utf-8') as f:
        json.dump(report,f,indent=2)
    print('Shared pulse candidates in adjacent windows:', report['localized_inband']['adjacent_window_matches'])
    for label,row in report['results'].items():
        print(label, 'in-band peaks (Hz, power/floor):',row['first_inband'][:4],row['second_inband'][:4],
              'cross-correlation:',row['inband_correlation'], row['power_ratio_correlation'])


if __name__ == '__main__':
    main()
