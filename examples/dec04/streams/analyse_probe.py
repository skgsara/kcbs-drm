#!/usr/bin/env python3
"""Analyse the streams probe segment by segment as the recordings complete (development; decides nothing).

    nice -n 19 work/venv311/bin/python examples/dec04/streams/analyse_probe.py PROBE_DIR UNTIL_ISO_UTC

PROBE_DIR is start_probe.sh's folder (iq/, streams/). Polls every 30 s until UNTIL. For each I/Q segment whose
receipt (.wav.json) is complete, and once the streams have had 330 s more to cover a lag of up to +300 s:
- 6140 kHz: scripts/keyed_listen.py, unchanged, to PROBE_DIR/keyed/<name>/. Sample 0 of keyed.wav is the
  start of group first_counter, placed by the counter clock t = T_REF + (first_counter - C_REF) * 1.2 s
  (examples/dec03/capture/amend2/counter_centre.py). No DRM decoded gives a 'no_drm' record.
- 6100 kHz: examples/dec03/capture/am_envelope.py, plus coherent detection on the lines at -55, -88 and 0 Hz
  (am_line.py, +-4 Hz search). Sample 0 is the receipt's first timestamp.
- Each reference is compared with every stream folder by compare_envelopes.py's functions (unchanged):
  19.2 s windows, +-300 s, common-shift mean, time-reversed null.
- PLAN.md's descriptive reading, computed here:
  carrying = peak >= null max + 0.15 and >= 75% of the windows usable at the peak lag have their own best
  lag within +-0.5 s of it; shared stretch = >= 3 consecutive windows whose best lags lie within +-0.5 s of
  the run's first window and whose own best value exceeds the null max; otherwise no match.
One JSON per comparison in PROBE_DIR/cmp/, one line per comparison in PROBE_DIR/cmp/summary.jsonl.
"""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import compare_envelopes as ce  # noqa: E402

PY = str(ROOT / 'work/venv311/bin/python')
C_REF, T_REF, GROUP_S = 44_000_000, 1795934381.232, 1.2
LINES = (-55, -88, 0)
MAX_LAG, WINDOW, SETTLE_S = 300.0, 19.2, 330


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc)


def receipt(path):
    try:
        return json.loads(Path(str(path) + '.json').read_text())
    except (OSError, ValueError):
        return None


def reading(s, null_max):
    per, best = s['per_window_at_peak'], s['per_window_best_lag_s']
    usable = [i for i, v in enumerate(per) if v is not None and best[i] is not None]
    near = [i for i in usable if abs(best[i] - s['lag_s']) <= 0.5]
    frac = len(near) / len(usable) if usable else 0.0
    carrying = null_max is not None and s['peak'] >= null_max + 0.15 and frac >= 0.75
    runs, cur = [], []
    for i, (b, v) in enumerate(zip(best, s['per_window_best_value'])):
        ok = b is not None and v is not None and null_max is not None and v > null_max
        if ok and cur and abs(b - best[cur[0]]) <= 0.5 and i == cur[-1] + 1:
            cur.append(i)
        else:
            if len(cur) >= 3:
                runs.append(cur)
            cur = [i] if ok else []
    if len(cur) >= 3:
        runs.append(cur)
    stretches = [dict(first_window=r[0], windows=len(r), lag_s=float(np.median([best[i] for i in r])))
                 for r in runs]
    verdict = 'carrying' if carrying else ('shared_stretches' if stretches else 'no_match')
    return dict(verdict=verdict, frac_best_near_peak=round(frac, 3), usable_windows=len(usable),
                stretches=stretches)


def load_stream_range(d, t_lo, t_hi):
    """compare_envelopes.load_stream, limited to segments whose program date-time falls in [t_lo, t_hi]."""
    import csv
    rows = [r for r in csv.DictReader(open(d / 'segments.csv'))
            if t_lo <= ce.iso(r['program_date_time']).timestamp() <= t_hi]
    rows.sort(key=lambda r: int(r['seq']))
    if not rows:
        return []
    runs, cur = [], [rows[0]]
    for r in rows[1:]:
        if int(r['seq']) == int(cur[-1]['seq']) + 1:
            cur.append(r)
        else:
            runs.append(cur); cur = [r]
    runs.append(cur)
    out = []
    for run in runs:
        x = ce.decode_ts([d / Path(r['url']).name for r in run])
        out.append(dict(t0=ce.iso(run[0]['program_date_time']), first_seq=int(run[0]['seq']), segments=len(run),
                        seconds=len(x) / ce.RATE, x=x))
    return out


def compare(ref_wav, t0, streams, out_json, meta):
    x, sr = sf.read(ref_wav, always_2d=True)
    x = x.mean(axis=1)
    if sr != ce.RATE:
        x = resample_poly(x, ce.RATE, sr)
    env = ce.log_envelope(x)
    res = dict(meta, ref=str(ref_wav), ref_t0=t0.isoformat(), ref_seconds=len(x) / ce.RATE,
               max_lag_s=MAX_LAG, window_s=WINDOW, streams={})
    for d in streams:
        runs = load_stream_range(d, t0.timestamp() - MAX_LAG - 12, t0.timestamp() + len(env) / 100 + MAX_LAG + 6)
        if not runs:
            res['streams'][d.name] = dict(error='no stream segments in range')
            continue
        grid = ce.stream_grid(runs, t0, MAX_LAG, len(env) / 100)
        lags, per, mean, _ = ce.scan(env, grid, WINDOW, MAX_LAG)
        if not np.isfinite(mean).any():
            res['streams'][d.name] = dict(error='no lag with 75% usable windows')
            continue
        _, _, mean_n, _ = ce.scan(env, grid[::-1].copy(), WINDOW, MAX_LAG)
        s = ce.summarise(lags, per, mean)
        s['per_window_best_value'] = [round(float(np.nanmax(r)), 3) if np.isfinite(r).any() else None for r in per]
        s['null_reversed_max'] = float(np.nanmax(mean_n)) if np.isfinite(mean_n).any() else None
        s['reading'] = reading(s, s['null_reversed_max'])
        s['runs'] = [dict(t0=r['t0'].isoformat(), first_seq=r['first_seq'], segments=r['segments'],
                          seconds=round(r['seconds'], 3)) for r in runs]
        res['streams'][d.name] = s
    out_json.write_text(json.dumps(res, indent=1))
    return res


def log_summary(probe, res):
    with open(probe / 'cmp' / 'summary.jsonl', 'a') as f:
        for name, s in res['streams'].items():
            row = dict(ref=res['label'], kind=res['kind'], ref_t0=res['ref_t0'],
                       ref_seconds=round(res['ref_seconds'], 1), stream=name)
            row.update({k: s.get(k) for k in ('peak', 'lag_s', 'runner_up', 'null_reversed_max', 'error')})
            if 'reading' in s:
                row.update(s['reading'])
            f.write(json.dumps(row) + '\n')
            print(json.dumps(row), flush=True)


def run(cmd, logf):
    with open(logf, 'w') as f:
        return subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode


def do_6140(probe, wav, streams):
    name = wav.stem
    kd = probe / 'keyed' / name
    if not (kd / 'report.json').exists():
        kd.parent.mkdir(parents=True, exist_ok=True)
        run([PY, 'scripts/keyed_listen.py', str(wav), str(kd)], probe / 'keyed' / f'{name}.log')
    if not (kd / 'report.json').exists() or not (kd / 'keyed.wav').exists():
        res = dict(label=name, kind='drm', ref_t0=None, ref_seconds=0.0, streams={'-': dict(error='no_drm')})
        log_summary(probe, res)
        return
    rep = json.loads((kd / 'report.json').read_text())
    t0 = utc(T_REF + (rep['first_counter'] - C_REF) * GROUP_S)
    res = compare(kd / 'keyed.wav', t0, streams, probe / 'cmp' / f'drm-{name}.json',
                  dict(label=name, kind='drm', first_counter=rep['first_counter']))
    log_summary(probe, res)


def do_6100(probe, wav, rec, streams):
    name = wav.stem
    first = rec['first_timestamp_sample_and_unix_ns']
    t0 = utc(first[1] / 1e9 - first[0] / rec['sample_rate_hz'])
    aw = probe / 'amwav'
    aw.mkdir(exist_ok=True)
    refs = [('env', aw / f'{name}.wav', ['examples/dec03/capture/am_envelope.py', str(wav), str(aw / f'{name}.wav')])]
    refs += [(f'line{o}', aw / f'{name}-line{o}.wav',
              ['examples/dec04/streams/am_line.py', str(wav), str(o), str(aw / f'{name}-line{o}.wav')]) for o in LINES]
    for det, out, cmd in refs:
        if not out.exists():
            rc = run([PY] + cmd, aw / f'{out.stem}.json')
            if rc or not out.exists():
                log_summary(probe, dict(label=f'{name}:{det}', kind='am', ref_t0=t0.isoformat(), ref_seconds=0.0,
                                        streams={'-': dict(error=f'detector exit {rc}')}))
                continue
        res = compare(out, t0, streams, probe / 'cmp' / f'am-{name}-{det}.json',
                      dict(label=f'{name}:{det}', kind='am', detector=det))
        log_summary(probe, res)


def main():
    probe, until = Path(sys.argv[1]), ce.iso(sys.argv[2]).timestamp()
    (probe / 'cmp').mkdir(parents=True, exist_ok=True)
    done_f = probe / 'cmp' / 'done.txt'
    done = set(done_f.read_text().split()) if done_f.exists() else set()
    while time.time() < until:
        streams = sorted(p for p in (probe / 'streams').glob('*') if (p / 'segments.csv').exists())
        for wav in sorted((probe / 'iq').glob('*.wav')):
            if wav.name in done:
                continue
            rec = receipt(wav)
            if not rec or 'first_timestamp_sample_and_unix_ns' not in rec or not rec.get('first_timestamp_sample_and_unix_ns'):
                continue
            last = rec.get('last_timestamp_sample_and_unix_ns') or rec['first_timestamp_sample_and_unix_ns']
            if time.time() < last[1] / 1e9 + SETTLE_S:
                continue
            try:
                if '-6140-' in wav.name:
                    do_6140(probe, wav, streams)
                elif '-6100-' in wav.name:
                    do_6100(probe, wav, rec, streams)
            except Exception as e:  # record and go on; one bad segment must not stop the probe
                log_summary(probe, dict(label=wav.stem, kind='error', ref_t0=None, ref_seconds=0.0,
                                        streams={'-': dict(error=repr(e))}))
            done.add(wav.name)
            done_f.write_text('\n'.join(sorted(done)) + '\n')
        time.sleep(30)


if __name__ == '__main__':
    main()
