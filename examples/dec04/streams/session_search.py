#!/usr/bin/env python3
"""Whole-session search (PLAN.md, "if nothing is found, a whole-session search"; development, decides nothing).

    nice -n 19 work/venv311/bin/python session_search.py PROBE_DIR RECEIVER {drm|am-env|am-line-55|...}
        TARGET [--max-lag 9000] [--out OUT.json]

- The reference is every segment of one receiver and one kind, placed on one 100 Hz grid by its own t0:
  drm = PROBE_DIR/keyed/<RECEIVER>-6140-*/keyed.wav at the counter clock (analyse_probe.py's rule);
  am-env / am-line<o> = PROBE_DIR/amwav/<RECEIVER>-6100-*(-line<o>).wav at the receipt's first timestamp.
- TARGET is a stream name under PROBE_DIR/streams/ (placed by program date-time, as compare_envelopes.py),
  or "am-env@RECEIVER" / "am-line<o>@RECEIVER" to compare with a 6100 kHz AM grid (DRM against AM).
- Envelope and window: compare_envelopes.log_envelope; 19.2 s windows inside each reference segment.
- For each window: the normalised correlation at every lag within +-max-lag (lag = target time minus
  reference time), its best lag and value. Accumulated: the common-shift mean at each lag over the windows
  usable there (reported where at least half the windows are usable), and the same against the
  time-reversed target as the chance level. A target window whose envelope is flat (digital silence, as where
  a DRM render's reception failed) is unusable at that lag.
- Reading, as PLAN.md: carrying = peak >= null max + 0.15 and >= 75% of the windows usable at the peak lag
  have their best lag within +-0.5 s of it; shared stretches = >= 3 consecutive windows (within one
  segment) whose best lags lie within +-0.5 s of the run's first and whose best value exceeds the null max.
  Also reported: the most common best lags (0.5 s bins).
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve, resample_poly

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_envelopes as ce  # noqa: E402
import analyse_probe as ap  # noqa: E402

WN = 1920  # 19.2 s at 100 Hz
FLAT = 1e-6  # a target window whose log-envelope variance is at most this is flat (digital silence)


def env_of(wav):
    x, sr = sf.read(wav, always_2d=True)
    x = x.mean(axis=1)
    if sr != ce.RATE:
        x = resample_poly(x, ce.RATE, sr)
    return ce.log_envelope(x)


def pieces(probe, receiver, kind):
    out = []
    if kind == 'drm':
        for kd in sorted((probe / 'keyed').glob(f'{receiver}-6140-*')):
            rep, wav = kd / 'report.json', kd / 'keyed.wav'
            if kd.is_dir() and rep.exists() and wav.exists():
                fc = json.loads(rep.read_text())['first_counter']
                out.append((kd.name, ap.T_REF + (fc - ap.C_REF) * ap.GROUP_S, env_of(wav)))
    else:
        suffix = '' if kind == 'am-env' else '-' + kind[3:]
        for wav in sorted((probe / 'iq').glob(f'{receiver}-6100-*.wav')):
            aw = probe / 'amwav' / f'{wav.stem}{suffix}.wav'
            rec = ap.receipt(wav)
            if aw.exists() and rec and rec.get('first_timestamp_sample_and_unix_ns'):
                f = rec['first_timestamp_sample_and_unix_ns']
                out.append((aw.stem, f[1] / 1e9 - f[0] / rec['sample_rate_hz'], env_of(aw)))
    return out


def place(grid, a0, t, e):
    k0 = int(round((t - a0) * 100))
    a, b = max(k0, 0), min(k0 + len(e), len(grid))
    if b > a:
        grid[a:b] = e[a - k0:b - k0]


def target_grid(probe, target, a0, n):
    g = np.full(n, np.nan)
    if '@' in target:
        kind, rx = target.split('@')
        for _, t, e in pieces(probe, rx, kind):
            place(g, a0, t, e)
    else:
        for r in ce.load_stream(probe / 'streams' / target):
            place(g, a0, r['t0'].timestamp(), ce.log_envelope(r['x']))
    return g


def scan(ref, tgt, M):
    """ref: list of (name, t_start_index_in_tgt_minus_M, env). Returns per-window best lags/values and
    the accumulated sum/count per lag."""
    bad = np.isnan(tgt)
    g0 = np.where(bad, 0.0, tgt)
    c1 = np.concatenate([[0.0], np.cumsum(g0)])
    c2 = np.concatenate([[0.0], np.cumsum(g0 ** 2)])
    cb = np.concatenate([[0], np.cumsum(bad)])
    L = 2 * M + 1
    tot, cnt = np.zeros(L), np.zeros(L, np.int64)
    wins = []
    for name, k0, e in ref:
        for s in range(0, len(e) - WN + 1, WN):
            w = e[s:s + WN] - e[s:s + WN].mean()
            nw = np.linalg.norm(w)
            if not np.isfinite(nw) or nw == 0:
                continue
            w /= nw
            a = k0 + s  # target index of lag -M for this window
            lo, hi = max(a, 0), min(a + L + WN - 1, len(tgt))
            r = np.full(L, np.nan)
            if hi - lo >= WN:
                seg = g0[lo:hi]
                dot = fftconvolve(seg, w[::-1], mode='valid')
                m = len(dot)
                s1 = c1[lo + WN:lo + WN + m] - c1[lo:lo + m]
                s2 = c2[lo + WN:lo + WN + m] - c2[lo:lo + m]
                nb = cb[lo + WN:lo + WN + m] - cb[lo:lo + m]
                var = s2 - s1 ** 2 / WN
                rr = dot / (np.sqrt(np.maximum(var, 0.0)) + 1e-12)
                rr[(nb > 0) | (var <= FLAT * WN)] = np.nan  # flat target (e.g. a silent DRM render): unusable
                r[lo - a:lo - a + m] = rr
            ok = np.isfinite(r)
            tot[ok] += r[ok]
            cnt[ok] += 1
            if ok.any():
                j = int(np.nanargmax(r))
                wins.append(dict(piece=name, start_s=s / 100, best_lag_s=round((j - M) / 100, 2),
                                 best_value=round(float(r[j]), 3), _a=a, _w=w))
            else:
                wins.append(dict(piece=name, start_s=s / 100, best_lag_s=None, best_value=None, _a=a, _w=w))
    return wins, tot, cnt


def value_at(w, tgt, i):
    """The window's normalised correlation at lag index i (direct formula)."""
    k = w['_a'] + i
    if k < 0 or k + WN > len(tgt):
        return np.nan
    v = tgt[k:k + WN]
    if np.isnan(v).any():
        return np.nan
    v = v - v.mean()
    nv = np.linalg.norm(v)
    if nv ** 2 <= FLAT * WN:
        return np.nan
    return float(w['_w'] @ v / nv)


def main():
    ap_ = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap_.add_argument('probe', type=Path)
    ap_.add_argument('receiver')
    ap_.add_argument('kind')
    ap_.add_argument('target')
    ap_.add_argument('--max-lag', type=float, default=9000.0)
    ap_.add_argument('--out', type=Path)
    a = ap_.parse_args()
    M = int(a.max_lag * 100)
    ref = pieces(a.probe, a.receiver, a.kind)
    if not ref:
        sys.exit('no reference pieces')
    t_lo = min(t for _, t, _ in ref)
    t_hi = max(t + len(e) / 100 for _, t, e in ref)
    a0 = t_lo - a.max_lag
    n = int(round((t_hi - t_lo + 2 * a.max_lag) * 100)) + 1
    tgt = target_grid(a.probe, a.target, a0, n)
    refk = [(name, int(round((t - a0) * 100)) - M, e) for name, t, e in ref]
    wins, tot, cnt = scan(refk, tgt, M)
    _, totn, cntn = scan(refk, tgt[::-1].copy(), M)
    nw = len(wins)
    lags = (np.arange(2 * M + 1) - M) / 100
    need = max(1, int(np.ceil(0.5 * nw)))
    mean = np.where(cnt >= need, tot / np.maximum(cnt, 1), np.nan)
    meann = np.where(cntn >= need, totn / np.maximum(cntn, 1), np.nan)
    res = dict(receiver=a.receiver, kind=a.kind, target=a.target, max_lag_s=a.max_lag, windows=nw,
               pieces=[dict(name=nm, t0=ap.utc(t).isoformat(), seconds=len(e) / 100) for nm, t, e in ref],
               min_usable_windows=need)
    if not np.isfinite(mean).any():
        res['error'] = 'no lag with half the windows usable'
    else:
        j = int(np.nanargmax(mean))
        null_max = float(np.nanmax(meann)) if np.isfinite(meann).any() else None
        at = [value_at(w, tgt, j) for w in wins]
        usable = [i for i, v in enumerate(at) if np.isfinite(v) and wins[i]['best_lag_s'] is not None]
        near = [i for i in usable if abs(wins[i]['best_lag_s'] - lags[j]) <= 0.5]
        frac = len(near) / len(usable) if usable else 0.0
        carrying = null_max is not None and mean[j] >= null_max + 0.15 and frac >= 0.75
        runs, cur = [], []
        for i, w in enumerate(wins):
            ok = w['best_lag_s'] is not None and null_max is not None and w['best_value'] > null_max
            if ok and cur and wins[cur[-1]]['piece'] == w['piece'] and i == cur[-1] + 1 \
                    and abs(w['best_lag_s'] - wins[cur[0]]['best_lag_s']) <= 0.5:
                cur.append(i)
            else:
                if len(cur) >= 3:
                    runs.append(cur)
                cur = [i] if ok else []
        if len(cur) >= 3:
            runs.append(cur)
        stretches = []
        for r in runs:
            w0 = wins[r[0]]
            t0 = [t for nm, t, _ in ref if nm == w0['piece']][0] + w0['start_s']
            stretches.append(dict(start_utc=ap.utc(t0).isoformat(), windows=len(r),
                                  lag_s=float(np.median([wins[i]['best_lag_s'] for i in r])),
                                  mean_best_value=round(float(np.mean([wins[i]['best_value'] for i in r])), 3)))
        bl = np.array([w['best_lag_s'] for w in wins if w['best_lag_s'] is not None])
        bins = np.round(bl * 2) / 2
        u, c = np.unique(bins, return_counts=True)
        top = sorted(zip(c.tolist(), u.tolist()), reverse=True)[:8]
        res.update(peak=float(mean[j]), lag_s=float(lags[j]), usable_at_peak=int(cnt[j]),
                   null_reversed_max=null_max, frac_best_near_peak=round(frac, 3),
                   verdict='carrying' if carrying else ('shared_stretches' if stretches else 'no_match'),
                   stretches=stretches, top_best_lag_bins=[dict(windows=k, lag_s=v) for k, v in top])
    res['per_window'] = [{k: v for k, v in w.items() if not k.startswith('_')} for w in wins]
    print(json.dumps({k: v for k, v in res.items() if k not in ('per_window', 'pieces')}))
    if a.out:
        a.out.write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
