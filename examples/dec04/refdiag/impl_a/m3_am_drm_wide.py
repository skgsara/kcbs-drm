#!/usr/bin/env python3
"""M3: AM vs DRM over all lags allowed by the session, with chance levels from nulls.

For each keyed render (5) the windows are score_capture.select()'s 19.2 s tiles, in two sets:
  - 'eligible': the passage rule's eligible windows (primary + secondary; the registered secondary set is
    reported separately for the three failed runs);
  - 'keyed12': every tile with at least 12 of 16 groups keyed, whatever the codec modes (adds music-mode tiles).
AM: one receiver's AM envelopes of the session concatenated on a 10 ms station-time grid (common.session_grid;
gaps are masked: a window whose AM segment touches a gap is excluded at that shift).
Statistic: the registered one, generalised: for every shift s (keyed frame i <-> grid frame i + s), the mean over
the usable windows of the normalised envelope correlation; shifts with fewer than half the windows usable are
dropped. Lags are reported relative to the counter-clock expectation s_exp = round((t_first - grid_start)*100),
i.e. lag = D - centre in the registered notation (November 28 and session 1 put the DRM-vs-AM lag near -4.5..-5.3 s).
Targets: the same receiver's AM ('own') and the other receiver's AM ('other'), both of the same session.
Nulls (same windows, every shift of the null target):
  - 'reversed': the own grid time-reversed (same length and gap pattern, mirrored);
  - 'other_day': the same receiver's grid from another session (s2 keyed -> s4 AM, s4 keyed -> s2 AM);
  - 's3': session 3's JL1EDU grid (another session; KCBS carrier absent in most of it).
For each null: the maximum over all its usable shifts, the maximum over the first n usable shifts where n is
the real target's shift count ('matched'), and its 99.9th percentile.
Per window: the best correlation over all own-grid shifts and its lag (time-varying delay check), with the
null per-window best (reversed grid). Blocks of 4 consecutive windows: the block common-shift peak and lag.
"""
import json

import numpy as np
import soundfile as sf

from common import CAP, FAILED, FR, KEYED, WIN, am_files, keyed_env, keyed_info, ncc_all, parabolic, q, r4, save, \
    log_envelope, selection, session_grid, unit

BLOCK = 4
OTHER_DAY = {'s2': 's4', 's4': 's2'}


class Acc:
    """Streaming accumulation of window correlations on a shift axis [s_lo, s_hi]."""
    def __init__(self, s_lo, s_hi, groups):
        self.s_lo, self.s_hi = s_lo, s_hi
        n = s_hi - s_lo + 1
        self.sum = {g: np.zeros(n) for g in groups}
        self.cnt = {g: np.zeros(n, np.int32) for g in groups}

    def add(self, c, p, groups):
        n = self.s_hi - self.s_lo + 1
        s = np.arange(self.s_lo, self.s_hi + 1)
        g = p + s
        ok = (g >= 0) & (g < len(c))
        vals = np.full(n, np.nan)
        vals[ok] = c[g[ok]]
        good = ~np.isnan(vals)
        for grp in groups:
            self.sum[grp][good] += vals[good]
            self.cnt[grp][good] += 1
        return vals

    def stat(self, grp, n_windows):
        cnt = self.cnt[grp]
        out = np.full(len(cnt), np.nan)
        need = max(1, int(np.ceil(0.5*n_windows)))
        ok = cnt >= need
        out[ok] = self.sum[grp][ok]/cnt[ok]
        return out


def top_peaks(stat, shifts, ref, k=5, sep=500):
    st = np.where(np.isnan(stat), -np.inf, stat).copy()
    res = []
    for _ in range(k):
        i = int(np.argmax(st))
        if not np.isfinite(st[i]):
            break
        res.append(dict(value=r4(stat[i]), lag_s=round((shifts[i] - ref)/FR, 2)))
        st[max(0, i - sep):i + sep + 1] = -np.inf
    return res


def summarise(stat, shifts, ref, registered_centre_range=True):
    ok = ~np.isnan(stat)
    i = int(np.nanargmax(stat))
    far = ok & (np.abs(shifts - shifts[i]) > 50)
    j = int(np.nanargmax(np.where(far, stat, -np.inf)))
    out = dict(peak=r4(stat[i]), lag_s=round((shifts[i] - ref)/FR, 2),
               lag_refined_s=round((parabolic(shifts, stat, i) - ref)/FR, 3),
               runner_up_beyond_0p5s=r4(stat[j]), runner_up_lag_s=round((shifts[j] - ref)/FR, 2),
               n_shifts=int(ok.sum()), lag_range_s=[round((shifts[ok][0] - ref)/FR, 2), round((shifts[ok][-1] - ref)/FR, 2)],
               p99_9=r4(np.percentile(stat[ok], 99.9)), std=r4(np.std(stat[ok])), top5=top_peaks(stat, shifts, ref))
    if registered_centre_range:
        m = ok & (np.abs(shifts - ref) <= 3000)
        if m.any():
            k = int(np.nanargmax(np.where(m, stat, -np.inf)))
            out['within_pm30s'] = dict(peak=r4(stat[k]), lag_s=round((shifts[k] - ref)/FR, 2), n_shifts=int(m.sum()))
        m = ok & (np.abs(shifts - ref + 500) <= 300)
        if m.any():
            k = int(np.nanargmax(np.where(m, stat, -np.inf)))
            out['near_nov28_lag_-8_to_-2s'] = dict(peak=r4(stat[k]), lag_s=round((shifts[k] - ref)/FR, 2))
    return out


def null_summary(stat, n_real):
    ok = np.where(~np.isnan(stat))[0]
    if not len(ok):
        return None
    first = stat[ok[:n_real]]
    return dict(max_all=r4(np.nanmax(stat)), n_shifts=int(len(ok)), max_matched=r4(first.max()),
                n_matched=int(len(first)), p99_9=r4(np.percentile(stat[ok], 99.9)), std=r4(np.std(stat[ok])))


def cluster_count(lags, span=2.0):
    """Largest number of windows whose best lags fall within one `span`-second interval."""
    lags = np.sort(np.asarray(lags))
    best = 0
    for i in range(len(lags)):
        best = max(best, int(np.searchsorted(lags, lags[i] + span, side='right') - i))
    return best


def run_target(ew, wins, sets, grid, t_first, label):
    """Correlate every window with one grid; returns per-set stats and per-window bests."""
    starts = [int(round(w['start_s']*FR)) for w in wins]
    n = len(grid['env'])
    s_lo, s_hi = -max(starts), n - WIN - min(starts)
    shifts = np.arange(s_lo, s_hi + 1)
    ref = int(round((t_first - grid['t_start'])*FR))
    groups = list(sets) + [f'block{b}' for b in range((len(wins) + BLOCK - 1)//BLOCK)]
    acc = Acc(s_lo, s_hi, groups)
    per = []
    for idx, (w, p) in enumerate(zip(wins, starts)):
        c = ncc_all(unit(ew[p:p + WIN]), grid['env'], grid['valid'])
        member = [s for s, ids in sets.items() if idx in ids] + [f'block{idx//BLOCK}']
        vals = acc.add(c, p, member)
        b = int(np.nanargmax(vals))
        near = np.abs(shifts - ref) <= 3000
        bn = int(np.nanargmax(np.where(near, vals, -np.inf))) if np.any(near & ~np.isnan(vals)) else None
        at_exp = vals[ref - s_lo] if 0 <= ref - s_lo < len(vals) else np.nan
        per.append(dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'], speech_types=w['speech_types'],
                        best=r4(vals[b]), best_lag_s=round((shifts[b] - ref)/FR, 2),
                        best_within_pm30s=None if bn is None else r4(vals[bn]),
                        best_within_pm30s_lag_s=None if bn is None else round((shifts[bn] - ref)/FR, 2),
                        at_expectation=r4(at_exp)))
    stats = {s: acc.stat(s, len(ids)) for s, ids in sets.items()}
    blocks = []
    for b in range((len(wins) + BLOCK - 1)//BLOCK):
        nb = len(wins[b*BLOCK:(b + 1)*BLOCK])
        st = acc.stat(f'block{b}', nb)
        if np.all(np.isnan(st)):
            continue
        i = int(np.nanargmax(st))
        blocks.append(dict(first_window_s=wins[b*BLOCK]['start_s'], n_windows=nb, peak=r4(st[i]),
                           lag_s=round((shifts[i] - ref)/FR, 2)))
    return shifts, ref, stats, per, blocks


def registered_check(key, d):
    """The registered statistic recomputed with this implementation's machinery on am.wav (not the grid),
    registered secondary windows and centre +- 30 s: must equal the registered coarse peak."""
    ew = keyed_env(key)
    reg = json.loads((CAP/d/'ref_check.json').read_text())
    am, rate = sf.read(str(CAP/d/'am.wav'))
    ea = log_envelope(am, rate)
    centre = reg['centre_s']
    shifts = np.arange(int(round((centre - 30)*100)), int(round((centre + 30)*100)) + 1)
    total = np.zeros(len(shifts))
    for a, b in reg['secondary']:
        p = int(round(a*100))
        c = ncc_all(unit(ew[p:int(round(b*100))]), ea)
        g = p + shifts
        ok = (g >= 0) & (g < len(c))
        v = np.zeros(len(shifts))
        v[ok] = c[g[ok]]
        total += v
    total /= len(reg['secondary'])
    i = int(np.argmax(total))
    return dict(peak=r4(total[i]), grid_offset_s=float(shifts[i]/100),
                registered_peak=r4(reg['coarse']['correlation']), registered_grid_offset_s=reg['coarse']['grid_offset_s'],
                abs_difference=float(abs(total[i] - reg['coarse']['correlation'])))


def main():
    rows = am_files()
    grids = {}

    def grid(session, rx):
        if (session, rx) not in grids:
            grids[(session, rx)] = session_grid(rows, session, rx)
        return grids[(session, rx)]

    res = {}
    for key in KEYED:
        info = keyed_info(key)
        sel = selection(key)
        ew = keyed_env(key)
        wins = [w for w in sel['windows'] if w['keyed_groups'] >= 12]
        sets = {'keyed12': set(range(len(wins))), 'eligible': {i for i, w in enumerate(wins) if w['eligible']}}
        if key in FAILED:
            reg = json.loads((info['path'].parent/'ref_check.json').read_text())
            secs = {tuple(x) for x in reg['secondary']}
            sets['registered_secondary'] = {i for i, w in enumerate(wins) if (w['start_s'], w['end_s']) in secs}
        sets = {k: v for k, v in sets.items() if v}
        session, rx = info['session'], info['rx']
        other_rx = 'edo' if rx == 'jl1edu' else 'jl1edu'
        out = dict(t_first_utc=info['t_first'], first_counter=info['first_counter'],
                   n_windows={k: len(v) for k, v in sets.items()}, targets={}, nulls={})
        n_real = {}
        for tname, g in [('own', grid(session, rx)), ('other', grid(session, other_rx))]:
            shifts, ref, stats, per, blocks = run_target(ew, wins, sets, g, info['t_first'], tname)
            t = dict(grid_files=g['files'], expectation_shift_frames=ref, sets={})
            for sname, st in stats.items():
                t['sets'][sname] = summarise(st, shifts, ref)
                n_real.setdefault(sname, t['sets'][sname]['n_shifts'])
            if tname == 'own':
                lags = [d['best_lag_s'] for d in per]
                t['per_window'] = per
                t['per_window_best'] = q([d['best'] for d in per])
                t['per_window_best_lag_cluster_2s'] = cluster_count(lags)
                adj = [abs(per[i]['best_lag_s'] - per[i + 1]['best_lag_s']) <= 1.0 for i in range(len(per) - 1)
                       if abs(per[i + 1]['start_s'] - per[i]['start_s'] - 19.2) < 0.01]
                t['adjacent_pairs_best_lag_within_1s'] = [int(sum(adj)), len(adj)]
                t['blocks_of_4'] = blocks
            else:
                t['per_window_best'] = q([d['best'] for d in per])
                t['blocks_of_4'] = blocks
            out['targets'][tname] = t
            print(key, tname, {s: (v['peak'], v['lag_s'], v['runner_up_beyond_0p5s'], v['n_shifts'],
                                   v.get('within_pm30s', {}).get('peak')) for s, v in t['sets'].items()}, flush=True)
        g = grid(session, rx)
        rev = dict(t_start=g['t_start'], env=g['env'][::-1].copy(), valid=g['valid'][::-1].copy(), files=g['files'])
        nulls = [('reversed', rev), ('other_day', grid(OTHER_DAY[session], rx)), ('s3', grid('s3', 'jl1edu'))]
        for nname, ng in nulls:
            shifts, ref, stats, per, _ = run_target(ew, wins, sets, ng, info['t_first'], nname)
            out['nulls'][nname] = dict(grid_files=ng['files'] if nname != 'reversed' else 'own grid reversed',
                                       sets={s: null_summary(st, n_real[s]) for s, st in stats.items()},
                                       per_window_best=q([d['best'] for d in per]),
                                       per_window_best_lag_cluster_2s=cluster_count([d['best_lag_s'] for d in per]))
            print(key, 'null', nname, {s: v for s, v in out['nulls'][nname]['sets'].items()}, flush=True)
        if key in FAILED:
            out['registered_reproduction'] = registered_check(key, FAILED[key])
            print(key, 'registered', out['registered_reproduction'], flush=True)
        res[key] = out
    save('m3.json', dict(method=__doc__, keyed=res))


if __name__ == '__main__':
    main()
