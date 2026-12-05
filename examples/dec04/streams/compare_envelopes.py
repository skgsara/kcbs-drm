#!/usr/bin/env python3
"""Compare a reference audio (6100 kHz AM, or a decoded DRM render) with recorded HLS radio streams by
log-envelope correlation over a wide lag range (development only; decides nothing).

    nice -n 19 python3 compare_envelopes.py --ref REF.wav --ref-t0 ISO_UTC --stream DIR [--stream DIR ...]
        [--max-lag 300] [--window 19.2] [--out results.json]

- REF.wav: mono or stereo audio at any rate (e.g. am_envelope.py output at 12 kHz). --ref-t0 is the UTC
  time of its sample 0 (for AM, the receipt's first timestamp).
- Each --stream DIR is an hls_record.py folder (segments.csv and .ts segments). The segments are decoded
  with ffmpeg in sequence order. A gap in the sequence numbers splits the stream into runs; each run is
  placed by the EXT-X-PROGRAM-DATE-TIME of its first segment (the server's clock, so the lag found below
  includes the stream's latency and any server clock offset).
- Envelope: score_capture.log_envelope (300-3400 Hz band-pass, 10 ms RMS, log10) at 100 Hz.
- Lag L = stream time minus reference time at a match. For each lag on a 10 ms grid within +-max-lag,
  each reference window of --window seconds gets its normalised correlation with the stream envelope;
  the statistic is the mean over windows (common shift). Chance level: the same windows against the
  time-reversed stream envelope (same length and gaps).
"""
import argparse
import csv
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, resample_poly, sosfiltfilt

sys.dont_write_bytecode = True
RATE = 12000
HOP = RATE // 100


def log_envelope(x, rate=RATE):  # score_capture.log_envelope, unchanged
    hop = rate // 100
    y = sosfiltfilt(butter(4, (300, 3400), fs=rate, btype='bandpass', output='sos'), x)
    n = len(y) // hop
    return np.log10(np.sqrt(np.mean(y[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-6)


def iso(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')).astimezone(dt.timezone.utc)


def decode_ts(paths):
    """Decode a list of .ts segments (in order) to mono float at RATE with one ffmpeg call."""
    lst = '|'.join(str(p) for p in paths)
    cmd = ['ffmpeg', '-v', 'error', '-i', f'concat:{lst}', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype='<f4').astype(np.float64)


def load_stream(d):
    d = Path(d)
    rows = sorted(csv.DictReader(open(d / 'segments.csv')), key=lambda r: int(r['seq']))
    runs, cur = [], [rows[0]]
    for r in rows[1:]:
        if int(r['seq']) == int(cur[-1]['seq']) + 1:
            cur.append(r)
        else:
            runs.append(cur); cur = [r]
    runs.append(cur)
    out = []
    for run in runs:
        x = decode_ts([d / Path(r['url']).name for r in run])
        nominal = sum(float(r['extinf_s']) for r in run)
        out.append(dict(t0=iso(run[0]['program_date_time']), first_seq=int(run[0]['seq']), segments=len(run),
                        seconds=len(x) / RATE, nominal_s=nominal, x=x))
    return out


def stream_grid(runs, t_ref0, max_lag, ref_len_s):
    """Envelope of the stream on a 100 Hz grid starting at t_ref0 - max_lag; NaN where there is no audio."""
    n = int(round((ref_len_s + 2 * max_lag) * 100)) + 1
    g = np.full(n, np.nan)
    for r in runs:
        e = log_envelope(r['x'])
        k0 = int(round(((r['t0'] - t_ref0).total_seconds() + max_lag) * 100))
        a, b = max(k0, 0), min(k0 + len(e), n)
        if b > a:
            g[a:b] = e[a - k0:b - k0]
    return g


def scan(ref_env, grid, window, max_lag):
    """Per-window normalised correlation at every lag, by FFT (same values as the direct formula:
    w is zero-mean and unit-norm, so w.(v - mean v) = w.v)."""
    wn = int(round(window * 100))
    M = int(max_lag * 100)
    starts = list(range(0, len(ref_env) - wn + 1, wn))
    lags = np.arange(-M, M + 1)
    per = np.full((len(starts), len(lags)), np.nan)
    bad = np.isnan(grid)
    g0 = np.where(bad, 0.0, grid)
    for i, s in enumerate(starts):
        w = ref_env[s:s + wn] - ref_env[s:s + wn].mean()
        w /= np.linalg.norm(w) + 1e-12
        seg, sb = g0[s:s + wn + 2 * M], bad[s:s + wn + 2 * M]
        if len(seg) < wn:
            continue
        dot = fftconvolve(seg, w[::-1], mode='valid')
        c1 = np.concatenate([[0.0], np.cumsum(seg)])
        c2 = np.concatenate([[0.0], np.cumsum(seg ** 2)])
        cb = np.concatenate([[0], np.cumsum(sb)])
        n = len(dot)
        s1 = c1[wn:wn + n] - c1[:n]
        s2 = c2[wn:wn + n] - c2[:n]
        nb = cb[wn:wn + n] - cb[:n]
        var = np.maximum(s2 - s1 ** 2 / wn, 0.0)
        r = dot / (np.sqrt(var) + 1e-12)
        r[(nb > 0) | (var <= 1e-6 * wn)] = np.nan  # flat target window (digital silence): unusable
        per[i, :n] = r
    usable = np.sum(~np.isnan(per), axis=0)
    mean = np.where(usable >= 0.75 * len(starts), np.nanmean(np.where(np.isnan(per), np.nan, per), axis=0), np.nan)
    return lags / 100.0, per, mean, starts


def summarise(lags, per, mean):
    j = int(np.nanargmax(mean))
    far = np.abs(lags - lags[j]) > 2.0
    best_per = [float(lags[int(np.nanargmax(r))]) if np.isfinite(r).any() else None for r in per]
    return dict(peak=float(mean[j]), lag_s=float(lags[j]), runner_up=float(np.nanmax(np.where(far, mean, np.nan))),
                per_window_at_peak=[None if np.isnan(v) else round(float(v), 3) for v in per[:, j]],
                per_window_best_lag_s=best_per, windows=int(per.shape[0]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ref', required=True, type=Path)
    ap.add_argument('--ref-t0', required=True)
    ap.add_argument('--stream', action='append', required=True)
    ap.add_argument('--max-lag', type=float, default=300.0)
    ap.add_argument('--window', type=float, default=19.2)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    x, sr = sf.read(a.ref, always_2d=True)
    x = x.mean(axis=1)
    if sr != RATE:
        x = resample_poly(x, RATE, sr)
    ref_env = log_envelope(x)
    t0 = iso(a.ref_t0)
    res = dict(ref=str(a.ref), ref_t0=t0.isoformat(), ref_seconds=len(x) / RATE, max_lag_s=a.max_lag,
               window_s=a.window, streams={})
    for d in a.stream:
        runs = load_stream(d)
        grid = stream_grid(runs, t0, a.max_lag, len(ref_env) / 100)
        lags, per, mean, _ = scan(ref_env, grid, a.window, a.max_lag)
        rev = grid[::-1].copy()
        _, per_n, mean_n, _ = scan(ref_env, rev, a.window, a.max_lag)
        s = summarise(lags, per, mean)
        s['null_reversed_max'] = float(np.nanmax(mean_n)) if np.isfinite(mean_n).any() else None
        s['runs'] = [dict(t0=r['t0'].isoformat(), first_seq=r['first_seq'], segments=r['segments'],
                          seconds=round(r['seconds'], 3), nominal_s=round(r['nominal_s'], 3)) for r in runs]
        res['streams'][Path(d).name] = s
        print(Path(d).name, json.dumps({k: s[k] for k in ('peak', 'lag_s', 'runner_up', 'null_reversed_max', 'windows')}))
    if a.out:
        a.out.write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
