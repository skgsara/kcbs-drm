"""Test the frozen signed onsets at one fixed broadcast delay across the whole capture."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import sosfiltfilt
import soundfile as sf

from freeze import BANDPASS, HERE, ORIGIN, PROTOCOL, RATE, ROOT, SPAN, digest
sys.path.insert(0, str(HERE.parent / 'extended'))
from check_pcm import waveform_quality
sys.path.insert(0, str(ROOT / 'examples/nov28/four-frequency/member-100239'))
from receive_am import SOURCE_SHA256, demod, quality

AM_SHA = 'c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
WRONG_MS = np.r_[np.arange(-480, -19), np.arange(20, 481)]
DRAWS = 999


def cosines(reference, templates, rows, samples_offset):
    idx = rows[:,None] * 640 + np.arange(SPAN) + samples_offset
    ref = reference[idx]
    mag = np.linalg.norm(ref, axis=1)
    return np.divide(np.sum(ref * templates, axis=1), mag, out=np.zeros_like(mag), where=mag>0)


def permuted_means(event_cosines, mode, sign, window):
    rng = np.random.default_rng([20261202, 1151, window])
    signed = 2 * sign.astype(int) - 1
    unsigned_cosine = event_cosines * signed
    groups = [np.flatnonzero(mode == value) for value in np.unique(mode)]
    draws = np.empty(DRAWS)
    for i in range(DRAWS):
        assigned = signed.copy()
        for g in groups:
            assigned[g] = rng.permutation(signed[g])
        draws[i] = np.mean(assigned * unsigned_cosine)
    return draws


def score(frozen, native, iq, am_path):
    manifest = json.loads((frozen / 'manifest.json').read_bytes())
    path = native / 'estimated-speech/estimate-001.wav'
    if (manifest['protocol_sha256'] != PROTOCOL or digest(HERE / 'protocol.md') != PROTOCOL
            or digest(frozen / 'observed.npz') != manifest['observed_sha256'] or digest(path) != manifest['playback_wav_sha256']
            or digest(iq) != SOURCE_SHA256 or digest(am_path) != AM_SHA):
        raise ValueError('different registration or source waveform')
    wave, rate = sf.read(path, dtype='int16')
    am, am_rate = sf.read(am_path)
    if rate != RATE or am_rate != 12000 or wave.shape != (manifest['complete_slots']*640,):
        raise ValueError('unexpected sample grid')
    rf = demod(np.fromfile(iq, '<c8'))
    # Keeping the entire interpolation and filter continuous avoids interval edge transients.
    grid = np.arange(len(wave)) * (3/8) - 63120 - 326 * 15/16
    reference = sosfiltfilt(BANDPASS, np.interp(grid, np.arange(len(am)), am))
    with np.load(frozen / 'observed.npz', allow_pickle=False) as z:
        rows, modes, signs, templates = (z[k] for k in ('row','mode','sign','templates'))
    windows, nulls = [], []
    for w, start in enumerate(range(6,294,12)):
        stop = start + 12
        selected = (rows >= start * 50) & (rows < stop * 50)
        r, m, s, x = rows[selected], modes[selected], signs[selected], templates[selected]
        counts = np.bincount(s, minlength=2)
        comparable = any(len(np.unique(s[m == k])) == 2 for k in np.unique(m))
        supported = len(r) >= 6 and min(counts) >= 2 and comparable
        rf_windows = [quality(rf, t - 5.26 - 326/12800) for t in (start, start+6)]
        rf_ok = all(check['informative'] for check in rf_windows)
        row = dict(window=w, seconds=[start, stop], events=len(r), sign_counts=counts.tolist(),
                   exact_mode_permutation_supported=bool(comparable), event_eligible=bool(supported),
                   rf_eligible=rf_ok, rf_checks=rf_windows, timing_passed=False)
        windows.append(row)
        if not (rf_ok and supported):
            continue
        event_scores = cosines(reference, x, r, 0)
        ordered = float(event_scores.mean())
        null = permuted_means(event_scores, m, s, w)
        wrong = [cosines(reference, x, r, int(ms)*32).mean() for ms in WRONG_MS]
        row.update(mean_signed_cosine=ordered, local_permutation_mean=float(null.mean()),
                   local_permutation_sd=float(null.std()), wrong_delay_q99=float(np.quantile(wrong,.99)),
                   wrong_delay_max=float(np.max(wrong)),
                   waveform=waveform_quality(wave[start*RATE:stop*RATE], am, ORIGIN+start*50, ORIGIN, -326))
        if null.std() > 0:
            row['z_score'] = float((ordered - null.mean()) / null.std())
            nulls.append((null - null.mean()) / null.std())
    if nulls:
        maxima = np.max(nulls, axis=0)
        for row in windows:
            if 'z_score' in row:
                p = (1 + int(np.sum(maxima >= row['z_score']))) / (DRAWS+1)
                row.update(max_adjusted_p=p, timing_passed=(p <= .05 and row['mean_signed_cosine'] > max(0,row['wrong_delay_q99'])))
    aligned = [r['seconds'] for r in windows if r['timing_passed']]
    def overlap(begin, end):
        return sum(max(0,min(hi,end)-max(lo,begin)) for lo,hi in aligned)
    return dict(protocol_sha256=PROTOCOL, freeze_sha256=digest(frozen / 'manifest.json'), scorer_sha256=digest(Path(__file__)),
                raw_am_sha256=SOURCE_SHA256, am_wav_sha256=AM_SHA, draws=DRAWS, intervals=windows,
                examined_seconds=288, rf_and_event_eligible=sum('waveform' in r for r in windows),
                timing_confirmed_seconds=12*len(aligned), timing_confirmed_intervals=aligned,
                confirmed_seconds_in_previous_57_to_114=overlap(57,114), confirmed_seconds_in_coarse_12_to_51=overlap(12,51))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('freeze', 'receiver', 'am_iq', 'am_wave', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = score(args.freeze, args.receiver, args.am_iq, args.am_wave)
    with args.output.open('x') as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + '\n')
