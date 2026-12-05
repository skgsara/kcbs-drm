#!/usr/bin/env python3
"""M3 follow-up (post hoc, descriptive): the lag found by M3 for s2 Edogawa 222046Z (-260.39 s re the counter-clock
expectation, i.e. the AM carries the content about 260 s before the DRM render does). For every keyed render and
every tile with at least 4 keyed groups, against the own and the other receiver's AM grid:
  - the window correlation at the best lag within [-275, -245] s (3001 lags), its sub-frame (parabolic) lag,
    the AM file and file time of the match and that file's carrier block figures there;
  - the correlation at fixed lags -260.39 and -260.04 s;
  - the null: the same window's best within the same 3001 lags of the time-reversed grid.
Also per receiver/session: the AM file boundaries (station time) to check whether lag steps coincide with them.
"""
import numpy as np

from common import FR, KEYED, WIN, am_files, keyed_env, keyed_info, ncc_all, parabolic, q, r4, save, selection, \
    session_grid, unit, utc

LO, HI = -27500, -24500
FIXED = (-26039, -26004)


def main():
    rows = am_files()
    grids = {}
    res = {}
    for key in KEYED:
        info = keyed_info(key)
        sel = selection(key)
        ew = keyed_env(key)
        out = {}
        for tname, rx in (('own', info['rx']), ('other', 'edo' if info['rx'] == 'jl1edu' else 'jl1edu')):
            gk = (info['session'], rx)
            if gk not in grids:
                grids[gk] = session_grid(rows, *gk)
            g = grids[gk]
            ref = int(round((info['t_first'] - g['t_start'])*FR))
            rev_env, rev_valid = g['env'][::-1].copy(), g['valid'][::-1].copy()
            per = []
            for w in sel['windows']:
                if w['keyed_groups'] < 4:
                    continue
                p = int(round(w['start_s']*FR))
                u = unit(ew[p:p + WIN])
                a, b = p + ref + LO, p + ref + HI + WIN
                if a < 0 or b > len(g['env']):
                    continue
                seg, val = g['env'][a:b], g['valid'][a:b]
                c = ncc_all(u, seg, val)
                lags = np.arange(LO, HI + 1)
                if np.all(np.isnan(c)):
                    continue
                k = int(np.nanargmax(c))
                lag_ref = parabolic(lags, c, k)
                gpos = p + ref + lags[k]
                fi = g['file_index'][gpos]
                frow = rows[fi] if fi >= 0 else None
                ra, rb = len(g['env']) - b, len(g['env']) - a
                cn = ncc_all(u, rev_env[ra:rb], rev_valid[ra:rb])
                fixed = {}
                for fl in FIXED:
                    kk = fl - LO
                    fixed[f'{fl/FR:.2f}'] = r4(c[kk]) if 0 <= kk < len(c) else None
                per.append(dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'], speech_types=w['speech_types'],
                                eligible=w['eligible'], best=r4(c[k]), best_lag_s=round(lag_ref/FR, 3),
                                at_fixed=fixed, null_best=r4(np.nanmax(cn)) if not np.all(np.isnan(cn)) else None,
                                drm_utc=utc(info['t_first'] + w['start_s']),
                                am_utc=utc(g['t_start'] + gpos/FR),
                                am_file=None if frow is None else frow['name'],
                                am_file_s=None if frow is None else round(g['t_start'] + gpos/FR - frow['t0'], 2),
                                am_over_median=r4(g['over_median'][gpos]), am_re_other=r4(g['re_other'][gpos])))
            best = np.array([d['best'] for d in per], float)
            nb = np.array([d['null_best'] for d in per if d['null_best'] is not None], float)
            thr = float(np.percentile(nb, 99)) if len(nb) else None
            out[tname] = dict(
                grid_files=g['files'],
                file_starts_utc={rows[i]['name']: utc(rows[i]['t0']) for i in set(g['file_index'][g['file_index'] >= 0])},
                n_windows=len(per), per_window_best=q(best), per_window_null_best=q(nb),
                n_windows_best_above_null_p99=int(np.sum(best > thr)) if thr is not None else None,
                null_p99=r4(thr), windows=per)
            print(key, tname, len(per), q(best), q(nb), out[tname]['n_windows_best_above_null_p99'], flush=True)
        res[key] = out
    save('m3b_lag260.json', dict(method=__doc__, keyed=res))


if __name__ == '__main__':
    main()
