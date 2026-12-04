#!/usr/bin/env python3
"""Addendum A to PLAN.md: a lag-cluster reading for sparse DRM renders (descriptive; decides nothing).

Written on 2026-12-04 at about 22:28 UTC, AFTER seeing one result: the JL1EDU DRM segment from 22:01:32,
whose per-window best lags against the KCBS-3 stream fell on +176.73 s in 7 non-consecutive windows. That
segment prompted this addendum, so its result under it is not evidence. Segments compared after this file's
commit are less exposed, but they come from the same session. A confirmatory test still needs a new
recording with a protocol registered first (PLAN.md, "If a stream carries the DRM programme").

Why: a keyed DRM render is silent wherever reception failed. PLAN.md's rules count every window, so silent
windows (best values near 0.09, best lags anywhere) dilute "carrying" and break "shared stretches".

    work/venv311/bin/python drm_lag_cluster.py CMP_JSON KEYED_DIR [--stream kcbs3]

- Informative window: at least 20% of its 960 slots are good frames in KEYED_DIR/keyed.192 (role 0 alone
  gives 25% when a group is fully received). Windows are analyse_probe.py's: 19.2 s from keyed.wav sample 0.
- Cluster: the largest set of informative windows whose best lags (from CMP_JSON, +-300 s search) lie within
  +-0.10 s of one value. Chance per window of landing in a given 0.2 s bin is about 21/60001.
- Null: the same cluster count with best lags taken against the time-reversed stream (recomputed here with
  compare_envelopes.scan on the same windows).
- Reading: "DRM shares the stream's programme at lag L" if the cluster has >= 5 informative windows and
  >= 25% of them, and the reversed null's largest cluster has <= 2. Otherwise "no lag cluster".
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_envelopes as ce  # noqa: E402
import analyse_probe as ap  # noqa: E402

TOL = 0.10


def good_slots(g192):
    raw = np.fromfile(g192, '<u2')
    good, i = [], 0
    while i < len(raw):
        sync, n = raw[i], raw[i + 1]
        good.append(sync == 0x6b21)
        i += 2 + int(n)
    return np.array(good, bool)


def cluster(lags, idx):
    best = (0, None, [])
    for i in idx:
        mem = [j for j in idx if abs(lags[j] - lags[i]) <= TOL]
        if len(mem) > best[0]:
            best = (len(mem), float(np.median([lags[j] for j in mem])), mem)
    return best


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('cmp', type=Path)
    a.add_argument('keyed', type=Path)
    a.add_argument('--stream', default='kcbs3')
    a = a.parse_args()
    res = json.loads(a.cmp.read_text())
    s = res['streams'][a.stream]
    best = s['per_window_best_lag_s']
    good = good_slots(a.keyed / 'keyed.192')
    nwin = len(best)
    frac = [float(good[w * 960:(w + 1) * 960].mean()) if w * 960 < len(good) else 0.0 for w in range(nwin)]
    info = [w for w in range(nwin) if frac[w] >= 0.20 and best[w] is not None]
    n, lag, mem = cluster(best, info)
    # null: best lags against the reversed stream, same windows
    import soundfile as sf
    from scipy.signal import resample_poly
    x, sr = sf.read(res['ref'], always_2d=True)
    x = x.mean(axis=1)
    if sr != ce.RATE:
        x = resample_poly(x, ce.RATE, sr)
    env = ce.log_envelope(x)
    t0 = ce.iso(res['ref_t0'])
    runs = ap.load_stream_range(a.cmp.parents[1] / 'streams' / a.stream, t0.timestamp() - 312,
                                t0.timestamp() + len(env) / 100 + 306)
    grid = ce.stream_grid(runs, t0, 300.0, len(env) / 100)
    lags_n, per_n, _, _ = ce.scan(env, grid[::-1].copy(), 19.2, 300.0)
    best_n = [float(lags_n[int(np.nanargmax(r))]) if np.isfinite(r).any() else None for r in per_n]
    info_n = [w for w in info if w < len(best_n) and best_n[w] is not None]
    n_null, lag_null, _ = cluster(best_n, info_n)
    ok = n >= 5 and n >= 0.25 * len(info) and n_null <= 2
    out = dict(cmp=str(a.cmp), stream=a.stream, windows=nwin, informative=len(info), cluster_windows=n,
               cluster_lag_s=lag, cluster_members=mem, null_cluster_windows=n_null, null_cluster_lag_s=lag_null,
               reading='DRM shares the stream programme' if ok else 'no lag cluster',
               good_fraction_per_window=[round(f, 3) for f in frac])
    print(json.dumps({k: v for k, v in out.items() if k != 'good_fraction_per_window'}))
    return out


if __name__ == '__main__':
    main()
