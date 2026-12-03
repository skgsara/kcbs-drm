#!/usr/bin/env python3
"""eSTOI of 32 kHz listening WAVs against a simultaneous 6100 kHz AM recording, for a new KCBS capture.

    python score_capture.py select KEYED [--json OUT]
    python score_capture.py choose KEYED [KEYED ...]
    python score_capture.py score KEYED AM.wav OUT.json NAME=WAV [NAME=WAV ...] [--rule-v3 ...]

KEYED is a keyed_listen.py output directory (rx/transport, keys.npz, keyed.wav). AM.wav is
am_envelope.py's 12 kHz envelope of the 6100 kHz I/Q recorded at the same receiver. Every WAV must
start at slot 0 of the first counter of KEYED, as keyed_listen.py and the hidden-role listeners write it.

This generalises examples/dec02/keyed-speech/score_am.py, which hard-coded November 28's panels and offset.
Panels, offset and lag are set by these rules, all fixed before scoring:

Passages (transport only, no audio):
  - 16-group windows (19.2 s), tiled from the 26th group of the timeline (relative group 25) in steps of
    16, ending at least 25 groups (30 s) before the timeline's end;
  - a window is eligible when, over its received words, the mode bytes are
      * at least 0.90 speech-coder types: GENERIC 0x50-53/0x98-9b, VOICED 0x58-5b, TRANSITION 0x60-63,
        INACTIVE 0x74-77 (not GSC/AUDIO 0x68-6b, HQ 0xf8-fa, TCX20 0xfc-ff, nor anything else), and
      * at least 0.60 active speech types (the same, without INACTIVE),
    and at least 12 of its 16 groups have an accepted key;
  - primary: the two eligible windows with the most keyed slots (exact role 0 plus role-1 fill),
    ties to the earlier; secondary: every other eligible window. At least two secondary are needed.
Offset (AM seconds = WAV seconds + D):
  - coarse D: the mean Pearson correlation, over the secondary windows, between 10 ms log-RMS
    envelopes (300-3400 Hz) of KEYED/keyed.wav and of the AM, maximised over D on a 10 ms grid within
    --centre +- 30 s, then refined by a parabola through the peak and its two neighbours, rounded to 1 ms;
  - per WAV, a lag in whole 32 kHz samples, -40..40 ms in 1 ms steps, chosen by the maximum mean
    eSTOI over the secondary windows, then applied unchanged to the primary windows (score_am.py's rule);
  - the alignment is void, and nothing is scored, if the coarse peak correlation is below 0.30 or the
    best correlation more than 0.5 s from the peak is above 0.70 times the peak;
  - control: each primary window scored again with the WAV rolled by 5 s.
Capture choice (choose): among KEYED directories given in time order, the one whose passage rule is
valid with the most eligible windows, ties to the earlier.
--centre-from DRM_TIMING AM_TIMING sets the search centre to the difference of the two recordings'
sample-0 station times (record_ubersdr_iq.py --packet-timing files): t0(DRM) - t0(AM).
--primary/--secondary/--offset override the rules; they exist to reproduce score_am.py on November 28.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from pystoi import stoi
from scipy.signal import butter, sosfiltfilt

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from keyed_listen import keyed_timeline, load_transport, words  # noqa: E402

GROUP_S = 1.2
WINDOW_GROUPS = 16
EDGE_GROUPS = 25
MIN_SPEECH = 0.90
MIN_ACTIVE = 0.60
MIN_KEYED = 12
SEARCH_S = 30.0
LAGS = range(-1280, 1281, 32)
SEED = 20261202
MIN_CORRELATION = 0.30
MAX_RUNNER_UP_RATIO = 0.70


def mode_classes(m):
    m = np.asarray(m)
    active = (((m >= 0x50) & (m <= 0x53)) | ((m >= 0x98) & (m <= 0x9b)) | ((m >= 0x58) & (m <= 0x5b))
              | ((m >= 0x60) & (m <= 0x63)))
    inactive = (m >= 0x74) & (m <= 0x77)
    return active, inactive


def select(keyed):
    keyed = Path(keyed)
    counters, du, present = load_transport(keyed/'rx'/'transport')
    with np.load(keyed/'keys.npz') as z:
        if not np.array_equal(z['counters'].astype(np.int64), counters):
            raise SystemExit('keys.npz counters differ from the transport')
        ks, accepted = z['ks'], z['accepted']
    first, _, _, kind = keyed_timeline(counters, du, present, ks, accepted)
    n = int(counters[-1] - first + 1)
    modes = np.full((n, 60), -1, int)
    acc = np.zeros(n, bool)
    for i, c in enumerate(counters):
        m, _ = words(du[i])
        on = np.repeat(present[i], 20)
        modes[c - first][on] = m[on]
        acc[c - first] = accepted[i]
    windows = []
    for g0 in range(EDGE_GROUPS, n - EDGE_GROUPS - WINDOW_GROUPS + 1, WINDOW_GROUPS):
        m = modes[g0:g0 + WINDOW_GROUPS].ravel()
        m = m[m >= 0]
        active, inactive = mode_classes(m)
        received = len(m)
        speech = float((active | inactive).mean()) if received else 0.0
        act = float(active.mean()) if received else 0.0
        keyed_groups = int(acc[g0:g0 + WINDOW_GROUPS].sum())
        coverage = int(np.isin(kind[g0*60:(g0 + WINDOW_GROUPS)*60], (1, 2)).sum())
        windows.append(dict(start_s=round(g0*GROUP_S, 1), end_s=round((g0 + WINDOW_GROUPS)*GROUP_S, 1),
                            first_group=int(first + g0), received_words=received, speech_types=round(speech, 4),
                            active_types=round(act, 4), keyed_groups=keyed_groups, keyed_slots=coverage,
                            eligible=bool(received and speech >= MIN_SPEECH and act >= MIN_ACTIVE
                                          and keyed_groups >= MIN_KEYED)))
    eligible = [w for w in windows if w['eligible']]
    ranked = sorted(eligible, key=lambda w: (-w['keyed_slots'], w['start_s']))
    primary = sorted(ranked[:2], key=lambda w: w['start_s'])
    secondary = [w for w in eligible if w not in primary]
    return dict(keyed=str(keyed), first_counter=int(first), timeline_groups=n, windows=windows,
                primary=[(w['start_s'], w['end_s']) for w in primary],
                secondary=[(w['start_s'], w['end_s']) for w in secondary],
                valid=len(primary) == 2 and len(secondary) >= 2)


def log_envelope(x, rate):
    hop = rate//100
    y = sosfiltfilt(butter(4, (300, 3400), fs=rate, btype='bandpass', output='sos'), x)
    n = len(y)//hop
    return np.log10(np.sqrt(np.mean(y[:n*hop].reshape(n, hop)**2, axis=1)) + 1e-6)


def coarse_offset(base, am, secondary, centre):
    ew, ea = log_envelope(base, 32000), log_envelope(am, 12000)
    shifts = np.arange(int(round((centre - SEARCH_S)*100)), int(round((centre + SEARCH_S)*100)) + 1)
    total = np.zeros(len(shifts))
    for a, b in secondary:
        w = ew[int(round(a*100)):int(round(b*100))]
        w = (w - w.mean())/(np.linalg.norm(w - w.mean()) + 1e-12)
        for k, s in enumerate(shifts):
            lo = int(round(a*100)) + s
            seg = ea[lo:lo + len(w)] if lo >= 0 else np.zeros(0)
            if len(seg) < len(w):
                continue
            seg = seg - seg.mean()
            total[k] += float(w @ seg)/(np.linalg.norm(seg) + 1e-12)
    total /= len(secondary)
    best = int(np.argmax(total))
    far = np.abs(shifts - shifts[best]) > 50
    frac = 0.0
    if 0 < best < len(total) - 1:
        y0, y1, y2 = total[best - 1:best + 2]
        if y0 - 2*y1 + y2 < 0:
            frac = float(np.clip(0.5*(y0 - y2)/(y0 - 2*y1 + y2), -0.5, 0.5))
    return dict(offset_s=round(float((shifts[best] + frac)/100), 3), grid_offset_s=float(shifts[best]/100),
                correlation=float(total[best]),
                runner_up_beyond_0p5s=float(total[far].max()) if far.any() else None,
                runner_up_offset_s=float(shifts[far][np.argmax(total[far])]/100) if far.any() else None)


def estoi(reference, signal):
    np.random.seed(SEED)
    return float(stoi(reference.astype(float), signal.astype(float), 32000, extended=True))


def reference(am, start, end, lag, offset):
    at = (start + offset)*12000 + (np.arange(int(round((end - start)*32000))) - lag)*3/8
    lo, stop = int(np.floor(at[0])), int(np.ceil(at[-1])) + 1
    return np.interp(at, np.arange(lo, stop), am[lo:stop])


def panel(am, wav, a, b, lag, offset):
    return estoi(reference(am, a, b, lag, offset), wav[int(round(a*32000)):int(round(a*32000)) + int(round((b - a)*32000))])


def score_one(job):
    name, path, am, primary, secondary, offset, need = job
    wav, r = sf.read(path)
    assert r == 32000, path
    if wav.ndim > 1:
        wav = wav[:, 0]
    if len(wav) < need:
        wav = np.pad(wav, (0, need - len(wav)))
    key = lambda p: f'{p[0]:g}-{p[1]:g}'
    run = lambda w, panels, lag: {key(p): panel(am, w, p[0], p[1], lag, offset) for p in panels}
    sec = [(float(np.mean(list(run(wav, secondary, lag).values()))), lag) for lag in LAGS]
    best = max(sec)[1]
    return name, dict(wav=str(path), wav_sha256=sha256(Path(path).read_bytes()).hexdigest(),
                      fixed_lag0=dict(primary=run(wav, primary, 0)),
                      lag_samples=best, lag_ms=best/32,
                      secondary=run(wav, secondary, best), primary=run(wav, primary, best),
                      five_second_shift_control=run(np.roll(wav, 5*32000), primary, best))


def station_t0(timing_csv):
    """Station time (s) of sample 0, from the first timestamped packet of a --packet-timing file."""
    for line in Path(timing_csv).read_text().splitlines()[1:]:
        offset, _, ns = line.split(',')
        if ns:
            return int(ns)/1e9 - int(offset)/48000
    raise SystemExit(f'no timestamps in {timing_csv}')


def panels_arg(text):
    return [tuple(float(v) for v in p.split('-')) for p in text.split(',')]


def verdict(result, primary_name, base, shuffled, v1):
    keys = list(result[primary_name]['primary'])
    p = result[primary_name]['primary']
    rows = {k: dict(v3=p[k], base=result[base]['primary'][k], shuffled=result[shuffled]['primary'][k],
                    v1=result[v1]['primary'][k], shift=result[primary_name]['five_second_shift_control'][k])
            for k in keys}
    checks = dict(
        v3_at_least_base_plus_0p05=all(r['v3'] >= r['base'] + 0.05 for r in rows.values()),
        shuffled_at_least_0p05_below_v3=all(r['shuffled'] <= r['v3'] - 0.05 for r in rows.values()),
        shift_control_at_most_0p05=all(r['shift'] <= 0.05 for r in rows.values()),
        v3_at_least_v1=all(r['v3'] >= r['v1'] for r in rows.values()))
    return dict(panels=rows, checks=checks, passes=all(checks.values()),
                speech_milestone_0p60_both_panels=all(r['v3'] >= 0.60 for r in rows.values()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('select')
    s.add_argument('keyed')
    s.add_argument('--json')
    h = sub.add_parser('choose')
    h.add_argument('keyed', nargs='+')
    c = sub.add_parser('score')
    c.add_argument('keyed')
    c.add_argument('am')
    c.add_argument('out')
    c.add_argument('wavs', nargs='+')
    c.add_argument('--primary', type=panels_arg)
    c.add_argument('--secondary', type=panels_arg)
    c.add_argument('--offset', type=float, help='fixed D in seconds instead of the coarse search')
    c.add_argument('--centre', type=float, default=0.0, help='centre of the coarse search, s')
    c.add_argument('--centre-from', nargs=2, metavar=('DRM_TIMING', 'AM_TIMING'))
    c.add_argument('--rule-v3', nargs=4, metavar=('V3', 'BASE', 'SHUFFLED', 'V1'),
                   help='WAV names for the v3 real-broadcast success rule')
    c.add_argument('--workers', type=int, default=6)
    a = ap.parse_args()
    if a.cmd == 'select':
        sel = select(a.keyed)
        text = json.dumps(sel, indent=1)
        if a.json:
            Path(a.json).write_text(text + '\n')
        for w in sel['windows']:
            print(w)
        print('primary', sel['primary'], 'secondary', sel['secondary'], 'valid', sel['valid'])
        return
    if a.cmd == 'choose':
        best = None
        for k in a.keyed:
            sel = select(k)
            n = sum(w['eligible'] for w in sel['windows'])
            print(json.dumps(dict(keyed=k, valid=sel['valid'], eligible=n, primary=sel['primary'],
                                  secondary=sel['secondary'])), flush=True)
            if sel['valid'] and (best is None or n > best[1]):
                best = (k, n)
        print('chosen', best[0] if best else None)
        return
    sel = select(a.keyed)
    if a.centre_from:
        a.centre = round(station_t0(a.centre_from[0]) - station_t0(a.centre_from[1]), 3)
    primary = a.primary or [tuple(p) for p in sel['primary']]
    secondary = a.secondary or [tuple(p) for p in sel['secondary']]
    if len(primary) < 1 or len(secondary) < 2:
        raise SystemExit(f'no evaluation: {len(primary)} primary and {len(secondary)} secondary windows')
    am, rate = sf.read(a.am)
    assert rate == 12000
    if am.ndim > 1:
        am = am[:, 0]
    base, r = sf.read(Path(a.keyed)/'keyed.wav')
    assert r == 32000
    if a.offset is None:
        coarse = coarse_offset(base, am, secondary, a.centre)
        offset = coarse['offset_s']
    else:
        coarse, offset = dict(fixed_offset_s=a.offset), a.offset
    print('offset', json.dumps(coarse), flush=True)
    if a.offset is None:
        runner = coarse['runner_up_beyond_0p5s']
        coarse['valid'] = bool(coarse['correlation'] >= MIN_CORRELATION and
                               (runner is None or runner <= MAX_RUNNER_UP_RATIO*coarse['correlation']))
        if not coarse['valid']:
            Path(a.out).write_text(json.dumps(dict(keyed=a.keyed, am=a.am, search_centre_s=a.centre, selection=sel,
                                                   offset=coarse, void='alignment'), indent=1) + '\n')
            raise SystemExit('alignment void: nothing scored')
    pad = int(45*12000)
    am_padded = np.concatenate([np.zeros(pad), am, np.zeros(pad)])
    offset_padded = offset + pad/12000
    need = int(round(max(b for _, b in primary + secondary)*32000)) + 32000
    jobs = []
    for arg in a.wavs:
        name, path = arg.split('=', 1)
        jobs.append((name, path, am_padded, primary, secondary, offset_padded, need))
    result = {}
    with ProcessPoolExecutor(a.workers) as pool:
        for name, res in pool.map(score_one, jobs):
            result[name] = res
            print(name, 'lag_ms', res['lag_ms'], 'primary', json.dumps(res['primary']),
                  'shift', json.dumps(res['five_second_shift_control']), flush=True)
    out = dict(keyed=a.keyed, am=a.am, search_centre_s=a.centre, am_sha256=sha256(Path(a.am).read_bytes()).hexdigest(),
               selection=sel, primary=primary, secondary=secondary, overridden=dict(
                   primary=a.primary is not None, secondary=a.secondary is not None, offset=a.offset is not None),
               offset=coarse, policies=result)
    if a.rule_v3:
        out['v3_rule'] = verdict(result, *a.rule_v3)
        print('v3 rule', json.dumps(out['v3_rule']), flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1) + '\n')


if __name__ == '__main__':
    main()
