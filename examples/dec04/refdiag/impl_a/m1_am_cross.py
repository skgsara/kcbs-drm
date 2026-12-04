#!/usr/bin/env python3
"""M1: cross-receiver AM agreement at the same broadcast time (sessions 2, 3, 4).

For every JL1EDU / Edogawa AM file pair that overlaps in station time:
  - windows: 19.2 s (1920-frame) windows of the JL1EDU log-envelope (score_capture.log_envelope), tiled
    every 19.2 s across the overlap, placed so the whole +-15 s lag range lies inside the Edogawa file;
  - expected shift s0 = round((t0_jl - t0_edo)*100) frames (Edogawa index = JL index + s0);
  - for lags L in -1500..1500 frames (+-15 s), window correlation = normalised dot product of the mean-removed
    windows (score_capture.coarse_offset's formula);
  - (i) registered statistic: mean over windows of the correlation at a common lag, maximised over L,
    with the runner-up more than 0.5 s from the peak;
  - (ii) per-window best correlation over the +-15 s lags: median and spread, and its lag;
  - null: the same windows against the time-reversed Edogawa segment (same lags), for the chance level of
    both statistics.
Carrier screen figures: each file's registered minima, and the minima over the 60 s blocks that intersect
the overlap; per window, the block figures of both files at the window centre.
"""
import json

import numpy as np

from common import FR, WIN, am_env, am_files, ncc_all, parabolic, peak_summary, q, r4, save, unit

LAG = 1500


def block_at(row, sec):
    for first, secs, over, reo in row['blocks']:
        if first <= sec < first + secs:
            return over, reo
    b = row['blocks'][-1]
    return b[2], b[3]


def overlap_blocks(row, a, b):
    """Minimum carrier figures over the file's blocks intersecting [a, b) seconds of the file."""
    sel = [(o, r) for first, secs, o, r in row['blocks'] if first < b and first + secs > a]
    return dict(min_over_median_db=min(o for o, _ in sel), min_re_other_db=min(r for _, r in sel),
                median_over_median_db=float(np.median([o for o, _ in sel])),
                median_re_other_db=float(np.median([r for _, r in sel])))


def pair(jl, edo):
    ej, ee = am_env(jl), am_env(edo)
    s0 = int(round((jl['t0'] - edo['t0'])*FR))
    lo = max(0, -s0 + LAG)
    hi = min(len(ej), len(ee) - s0 - LAG) - WIN
    starts = list(range(lo, hi + 1, WIN))
    if not starts:
        return None
    lags = np.arange(-LAG, LAG + 1)
    mat = np.zeros((len(starts), len(lags)))
    nul = np.zeros((len(starts), len(lags)))
    per = []
    for i, p in enumerate(starts):
        w = unit(ej[p:p + WIN])
        seg = ee[p + s0 - LAG:p + s0 + LAG + WIN]
        mat[i] = ncc_all(w, seg)
        nul[i] = ncc_all(w, seg[::-1])
        k = int(np.argmax(mat[i]))
        sec_j = (p + WIN/2)/FR
        sec_e = (p + s0 + WIN/2)/FR
        oj, rj = block_at(jl, sec_j)
        oe, re_ = block_at(edo, sec_e)
        per.append(dict(jl_start_s=round(p/FR, 2), best=r4(mat[i, k]), best_lag_s=round(lags[k]/FR, 2),
                        null_best=r4(nul[i].max()), jl_over_median=oj, jl_re_other=rj, edo_over_median=oe,
                        edo_re_other=re_))
    stat = mat.mean(axis=0)
    pk = peak_summary(lags, stat)
    npk = peak_summary(lags, nul.mean(axis=0))
    kpk = int(np.argmax(stat))
    for i, d in enumerate(per):
        d['at_common_peak'] = r4(mat[i, kpk])
    best = mat.max(axis=1)
    best_lag = lags[mat.argmax(axis=1)]/FR
    ov_a, ov_b = max(jl['t0'], edo['t0']), min(jl['t0'] + jl['seconds'], edo['t0'] + edo['seconds'])
    return dict(
        jl1edu=jl['name'], edo=edo['name'], s0_s=round(s0/FR, 3),
        t0_difference_s=round(jl['t0'] - edo['t0'], 3),
        overlap_utc=[f'{ov_a:.2f}', f'{ov_b:.2f}'], overlap_s=round(ov_b - ov_a, 1), n_windows=len(starts),
        common_shift=dict(peak=r4(pk['peak']), lag_s=pk['lag_s'],
                          lag_refined_s=round(parabolic(lags, stat, kpk)/FR, 4), runner_up=r4(pk['runner_up']),
                          runner_up_lag_s=pk['runner_up_lag_s']),
        common_shift_null_reversed=dict(peak=r4(npk['peak']), lag_s=npk['lag_s']),
        per_window_best=q(best), per_window_best_mean=r4(best.mean()),
        per_window_best_lag_s=q(best_lag),
        frac_windows_best_lag_within_0p5s_of_common_peak=r4(np.mean(np.abs(best_lag - pk['lag_s']) <= 0.5)),
        per_window_null_best=q(nul.max(axis=1)),
        frac_windows_best_above_null_p95=r4(np.mean(best > np.percentile(nul.max(axis=1), 95))),
        carrier=dict(
            jl1edu=dict(kcbs_line_hz=jl['kcbs_line_hz'], min_block_over_median_db=jl['kcbs_min_block_over_median_db'],
                        min_block_re_other_db=jl['kcbs_min_block_re_other_db'],
                        overlap=overlap_blocks(jl, ov_a - jl['t0'], ov_b - jl['t0'])),
            edo=dict(kcbs_line_hz=edo['kcbs_line_hz'], min_block_over_median_db=edo['kcbs_min_block_over_median_db'],
                     min_block_re_other_db=edo['kcbs_min_block_re_other_db'],
                     overlap=overlap_blocks(edo, ov_a - edo['t0'], ov_b - edo['t0']))),
        windows=per)


def pooled(pairs):
    rows = [w for p in pairs for w in p['windows']]
    out = {}
    re_min = np.array([min(w['jl_re_other'], w['edo_re_other']) for w in rows])
    om_min = np.array([min(w['jl_over_median'], w['edo_over_median']) for w in rows])
    best = np.array([w['best'] for w in rows])
    atp = np.array([w['at_common_peak'] for w in rows])
    nb = np.array([w['null_best'] for w in rows])
    for name, m in [('both_re_other_ge_10dB', re_min >= 10), ('min_re_other_0_to_10dB', (re_min >= 0) & (re_min < 10)),
                    ('min_re_other_-10_to_0dB', (re_min >= -10) & (re_min < 0)), ('min_re_other_lt_-10dB', re_min < -10),
                    ('both_over_median_ge_40dB', om_min >= 40), ('min_over_median_30_to_40dB', (om_min >= 30) & (om_min < 40)),
                    ('min_over_median_lt_30dB', om_min < 30), ('all', np.ones(len(rows), bool))]:
        out[name] = dict(n_windows=int(m.sum()), per_window_best_median=r4(np.median(best[m])) if m.any() else None,
                         at_pair_common_peak_median=r4(np.median(atp[m])) if m.any() else None,
                         null_best_median=r4(np.median(nb[m])) if m.any() else None,
                         null_best_p95=r4(np.percentile(nb[m], 95)) if m.any() else None)
    return out


def main():
    rows = am_files()
    res = {}
    for session in ('s2', 's3', 's4'):
        jls = [r for r in rows if r['session'] == session and r['rx'] == 'jl1edu']
        edos = [r for r in rows if r['session'] == session and r['rx'] == 'edo']
        pairs = []
        for jl in jls:
            for edo in edos:
                a = max(jl['t0'], edo['t0'])
                b = min(jl['t0'] + jl['seconds'], edo['t0'] + edo['seconds'])
                if b - a < 2*LAG/FR + WIN/FR:
                    continue
                p = pair(jl, edo)
                if p:
                    pairs.append(p)
                    print(session, p['jl1edu'], p['edo'], p['n_windows'], p['common_shift'], p['per_window_best']['p50'],
                          p['per_window_null_best']['p50'], p['carrier']['jl1edu']['overlap']['min_re_other_db'],
                          p['carrier']['edo']['overlap']['min_re_other_db'], flush=True)
        res[session] = pairs
    allp = [p for s in res.values() for p in s]
    save('m1.json', dict(method=__doc__, pairs=res, pooled_by_carrier=pooled(allp)))
    print(json.dumps(pooled(allp), indent=1))


if __name__ == '__main__':
    main()
