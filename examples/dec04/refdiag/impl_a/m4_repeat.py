#!/usr/bin/env python3
"""M4: repeat search (hypothesis d). Every 19.2 s tile of every keyed render with at least 8 of 16 groups keyed is
slid across every AM file of sessions 1-4 (both receivers, 56 files, about 15 h of AM) with FFT-based normalised
correlation (the same per-window statistic as score_capture: mean-removed dot product over the norm of the
mean-removed AM segment, on 10 ms log-envelopes). For each window: its top hits (distinct by more than 1 s),
the AM file, the station time of the match and the implied lag = AM station time - DRM station time of the window.
Null: the same windows time-reversed, against the same AM (same number of positions).
Consistency: within one keyed render, windows whose best hits imply the same lag (within 1 s) - a real repeat
would give several such windows; chance gives about one.
"""
import numpy as np

from common import FR, KEYED, WIN, am_env, am_files, keyed_env, keyed_info, q, r4, save, selection, unit, utc

TOP = 3


class AMBank:
    def __init__(self, rows):
        self.rows = rows
        self.items = []
        for r in rows:
            x = am_env(r)
            n = len(x)
            nfft = 1 << int(np.ceil(np.log2(n + WIN)))
            xc = x - x.mean()
            c1 = np.concatenate([[0.0], np.cumsum(xc)])
            c2 = np.concatenate([[0.0], np.cumsum(xc*xc)])
            s1 = c1[WIN:] - c1[:-WIN]
            var = np.maximum((c2[WIN:] - c2[:-WIN]) - s1*s1/WIN, 0.0)
            self.items.append(dict(X=np.fft.rfft(xc, nfft), nfft=nfft, n=n, den=np.sqrt(var) + 1e-12,
                                   const=var < 1e-6*WIN))
        self.total_positions = int(sum(it['n'] - WIN + 1 for it in self.items))

    def scan(self, u):
        """Top hits of unit window u over all files: list of (corr, file index, position)."""
        hits = []
        for fi, it in enumerate(self.items):
            U = np.fft.rfft(u, it['nfft'])
            num = np.fft.irfft(it['X']*np.conj(U), it['nfft'])[:it['n'] - WIN + 1]
            c = num/it['den']
            c[it['const']] = 0.0
            for _ in range(TOP):
                k = int(np.argmax(c))
                hits.append((float(c[k]), fi, k))
                c[max(0, k - FR):k + FR + 1] = -np.inf
        hits.sort(reverse=True)
        out = []
        for h in hits:
            if all(not (h[1] == o[1] and abs(h[2] - o[2]) <= FR) for o in out):
                out.append(h)
            if len(out) == TOP:
                break
        return out


def block_at(row, sec):
    for first, secs, over, reo in row['blocks']:
        if first <= sec < first + secs:
            return over, reo
    return row['blocks'][-1][2], row['blocks'][-1][3]


def clusters(lags, tol=1.0):
    lags = np.sort(np.asarray(lags, float))
    best, at = 0, None
    for i in range(len(lags)):
        k = int(np.searchsorted(lags, lags[i] + 2*tol, side='right') - i)
        if k > best:
            best, at = k, float(np.median(lags[i:i + k]))
    return best, at


def main():
    rows = am_files()
    bank = AMBank(rows)
    res = {}
    all_real, all_null = [], []
    for key in KEYED:
        info = keyed_info(key)
        sel = selection(key)
        ew = keyed_env(key)
        wins = [w for w in sel['windows'] if w['keyed_groups'] >= 8]
        per = []
        for w in wins:
            p = int(round(w['start_s']*FR))
            seg = ew[p:p + WIN]
            t_drm = info['t_first'] + w['start_s']
            real = bank.scan(unit(seg))
            null = bank.scan(unit(seg[::-1]))
            hits = []
            for c, fi, k in real:
                r = rows[fi]
                over, reo = block_at(r, k/FR)
                t_am = r['t0'] + k/FR
                hits.append(dict(corr=r4(c), am_file=r['name'], am_file_s=round(k/FR, 2), am_utc=utc(t_am),
                                 implied_lag_s=round(t_am - t_drm, 2), am_over_median=over, am_re_other=reo))
            nr = rows[null[0][1]]
            per.append(dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'], speech_types=w['speech_types'],
                            drm_utc=utc(t_drm), hits=hits, null_best=r4(null[0][0]),
                            null_best_file=nr['name'], null_best_lag_s=round(nr['t0'] + null[0][2]/FR - t_drm, 2)))
            all_real.append((real[0][0], key, w['start_s'], hits[0]))
            all_null.append(null[0][0])
        best = np.array([d['hits'][0]['corr'] for d in per])
        nb = np.array([d['null_best'] for d in per])
        n_c, at = clusters([d['hits'][0]['implied_lag_s'] for d in per])
        n_cn, at_n = clusters([d['null_best_lag_s'] for d in per])
        res[key] = dict(n_windows=len(per), per_window_best=q(best), per_window_null_best=q(nb),
                        n_best_above_null_max=int(np.sum(best > nb.max())),
                        best_hit_lag_cluster=dict(n_windows=n_c, lag_s=at),
                        null_best_hit_lag_cluster=dict(n_windows=n_cn, lag_s=at_n),
                        windows=per)
        print(key, len(per), q(best), q(nb), int(np.sum(best > nb.max())), n_c, at, n_cn, flush=True)
    nul = np.array(all_null)
    top = sorted(all_real, key=lambda t: -t[0])[:20]
    save('m4.json', dict(method=__doc__, am_files=[r['name'] for r in rows], total_positions_per_window=bank.total_positions,
                         null_per_window_best_all=q(nul, (50, 90, 95, 99, 100)),
                         real_per_window_best_all=q([t[0] for t in all_real], (50, 90, 95, 99, 100)),
                         top20=[dict(keyed=k, start_s=s, **h) for _, k, s, h in top], keyed=res))
    print('null', q(nul, (50, 90, 95, 99, 100)))
    for _, k, s, h in top:
        print(k, s, h)


if __name__ == '__main__':
    main()
