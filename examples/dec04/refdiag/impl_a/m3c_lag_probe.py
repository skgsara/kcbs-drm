#!/usr/bin/env python3
"""M3 follow-up (post hoc, descriptive): probe specific candidate lags that M3/M4 flagged.

Candidates (lag re the counter-clock expectation, + = AM airs the content after the DRM render):
  - +713.55 s: three s4 JL1EDU tiles (318.0, 337.2, 375.6 s) had their all-session best at exactly this lag (M3);
  - -508.0 s: the s2 Edogawa 222046Z music tile at 817.2 s had its all-session best there (M3);
  - -3671.48 s: the M3 runner-up for s2 Edogawa 222046Z (tiles 183.6 and 241.2 s had their own-grid best there).
For every keyed render of the same session and every tile with at least 4 keyed groups, against the own and the
other receiver's AM grid: the best correlation within lag +- 2 s (401 lags) and its lag, and the null (best within
the same 401 lags of the time-reversed grid). Counts windows above the null's 99th percentile.
"""
import numpy as np

from common import FR, KEYED, WIN, am_files, keyed_env, keyed_info, ncc_all, parabolic, q, r4, save, selection, \
    session_grid, unit

CANDIDATES = [(71355, 's4'), (-50800, 's2'), (-367148, 's2')]
HALF = 200


def main():
    rows = am_files()
    grids = {}
    res = {}
    for lag, session in CANDIDATES:
        for key in [k for k in KEYED if KEYED[k]['session'] == session]:
            info = keyed_info(key)
            sel = selection(key)
            ew = keyed_env(key)
            out = {}
            for tname, rx in (('own', info['rx']), ('other', 'edo' if info['rx'] == 'jl1edu' else 'jl1edu')):
                gk = (session, rx)
                if gk not in grids:
                    grids[gk] = session_grid(rows, *gk)
                g = grids[gk]
                ref = int(round((info['t_first'] - g['t_start'])*FR))
                N = len(g['env'])
                rev_env, rev_valid = g['env'][::-1].copy(), g['valid'][::-1].copy()
                per = []
                for w in sel['windows']:
                    if w['keyed_groups'] < 4:
                        continue
                    p = int(round(w['start_s']*FR))
                    u = unit(ew[p:p + WIN])
                    a, b = p + ref + lag - HALF, p + ref + lag + HALF + WIN
                    if a < 0 or b > N:
                        continue
                    c = ncc_all(u, g['env'][a:b], g['valid'][a:b])
                    if np.all(np.isnan(c)):
                        continue
                    lags = np.arange(lag - HALF, lag + HALF + 1)
                    k = int(np.nanargmax(c))
                    cn = ncc_all(u, rev_env[N - b:N - a], rev_valid[N - b:N - a])
                    per.append(dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'], speech_types=w['speech_types'],
                                    best=r4(c[k]), best_lag_s=round(parabolic(lags, c, k)/FR, 3),
                                    at_lag=r4(c[HALF]), null_best=None if np.all(np.isnan(cn)) else r4(np.nanmax(cn))))
                nb = np.array([d['null_best'] for d in per if d['null_best'] is not None], float)
                best = np.array([d['best'] for d in per], float)
                thr = float(np.percentile(nb, 99)) if len(nb) else None
                out[tname] = dict(n_windows=len(per), per_window_best=q(best), per_window_null_best=q(nb), null_p99=r4(thr),
                                  above_null_p99=[(d['start_s'], d['best'], d['best_lag_s']) for d in per
                                                  if thr is not None and d['best'] > thr],
                                  windows=per)
                print(lag/FR, key, tname, len(per), q(best), q(nb), out[tname]['above_null_p99'], flush=True)
            res[f'{lag/FR:+.2f}s_{key}'] = out
    save('m3c_lag_probe.json', dict(method=__doc__, probes=res))


if __name__ == '__main__':
    main()
