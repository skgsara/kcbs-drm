#!/usr/bin/env python3
"""Implementation B of the reference-check diagnosis, measurements M1-M5 (descriptive; decides nothing).

    nice -n 19 python3 examples/dec04/refdiag/impl_b/features_b.py     # once, caches features
    nice -n 19 python3 examples/dec04/refdiag/impl_b/run_b.py          # writes work/refdiag/b/results_b.json

M0 is m0_regression.py (it runs the registered ref_check.py). See NOTES.md for every definition.
At most two worker processes are used.
"""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common_b as C  # noqa: E402

FEATURES = ('F1', 'F2')
RATE = {'F1': C.R1, 'F2': C.R2}
NWIN = {'F1': int(round(19.2*C.R1)), 'F2': int(round(19.2*C.R2))}
MIN_PRESENT = 12          # groups (of 16) with data for a "good" keyed window
MIN_PRESENT_LOOSE = 4     # groups (of 16) with data for a "loose" keyed window
MIN_JOINT_M2 = 8          # M2: groups (of 16) with data in both receivers' keyed timelines
PROBES = {'k3_cluster_-262_to_-258s': (-262.0, -258.0), 'usual_drm_delay_-7_to_-3s': (-7.0, -3.0)}
MIN_FRAC_VALID = 0.75     # fraction of windows that must be valid at a common lag
GRIDS = [('s1', 'J'), ('s2', 'J'), ('s2', 'E'), ('s3', 'J'), ('s3', 'E'), ('s4', 'J'), ('s4', 'E')]
CURVES = C.OUT/'curves'


def r3(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), 4)


# ------------------------------------------------------------------ keyed segments and windows

def presence_proxy(f1, n):
    """Per 1.2 s group: mean absolute frame-to-frame change of the 10 ms F1 envelope (dB)."""
    g = f1[0, :n*120].reshape(n, 120)
    return np.abs(np.diff(g, axis=1)).mean(axis=1)


def load_segments():
    segs = {}
    calib = []
    for name in C.KEYED:
        info, f1 = C.keyed_feature(name, 'F1')
        _, f2 = C.keyed_feature(name, 'F2')
        n = info['timeline_groups']
        info['proxy'] = presence_proxy(f1, n)
        if 'presence' in info:
            calib.append((info['proxy'], info['presence']))
        segs[name] = dict(info=info, feat={'F1': f1, 'F2': f2})
    # threshold of the proxy that best reproduces native-run presence on the four segments that have it
    allp = np.concatenate([p for p, _ in calib])
    alls = np.concatenate([s for _, s in calib])
    ths = np.arange(0.5, 4.0, 0.05)
    acc = [float(((allp > t) == alls).mean()) for t in ths]
    th = float(ths[int(np.argmax(acc))])
    proxy = dict(threshold_db=round(th, 2), agreement_on_K2_K5=round(max(acc), 4),
                 per_segment_agreement={})
    for name, s in segs.items():
        info = s['info']
        if 'presence' in info:
            proxy['per_segment_agreement'][name] = round(float(((info['proxy'] > th) == info['presence']).mean()), 4)
        else:
            info['presence'] = info['proxy'] > th
            info['presence_source'] = f'audio proxy (mean |diff| of 10 ms envelope > {th:.2f} dB per group)'
    for name, s in segs.items():
        info = s['info']
        sel = {w['start_s']: w for w in info['selection']['windows']} if 'selection' in info else {}
        reg_sec = {a for a, _ in info['ref_check']['secondary']} if 'ref_check' in info else set()
        reg_pri = {a for a, _ in info['ref_check']['primary']} if 'ref_check' in info else set()
        wins = C.keyed_windows(info)
        for w in wins:
            w['present_groups'] = int(info['presence'][w['g0']:w['g0'] + 16].sum())
            w['good'] = w['present_groups'] >= MIN_PRESENT
            if w['start_s'] in sel:
                sw = sel[w['start_s']]
                w.update(keyed_groups=sw['keyed_groups'], keyed_slots=sw['keyed_slots'], received_words=sw['received_words'],
                         speech_types=sw['speech_types'], active_types=sw['active_types'], eligible=sw['eligible'])
                w['codec_label'] = (None if sw['received_words'] < 480 else
                                    'speech' if sw['speech_types'] >= 0.9 else 'music' if sw['speech_types'] <= 0.1 else 'mixed')
            w['registered_role'] = ('primary' if w['start_s'] in reg_pri else 'secondary' if w['start_s'] in reg_sec else None)
        s['windows'] = wins
    return segs, proxy


# ------------------------------------------------------------------ helpers

def curve_summary(curve, lag_s, valid, peak_sep_s=0.5):
    """Peak, its lag and the runner-up beyond peak_sep_s of a common-lag curve."""
    if not valid.any():
        return dict(n_lags=0)
    c = np.where(valid, curve, -np.inf)
    i = int(np.argmax(c))
    far = valid & (np.abs(lag_s - lag_s[i]) > peak_sep_s)
    j = int(np.argmax(np.where(far, curve, -np.inf))) if far.any() else None
    vals = curve[valid]
    return dict(n_lags=int(valid.sum()), peak=r3(curve[i]), peak_lag_s=r3(lag_s[i]),
                runner_up=r3(curve[j]) if j is not None else None, runner_up_lag_s=r3(lag_s[j]) if j is not None else None,
                mean=r3(vals.mean()), sd=r3(vals.std()))


SUB = 500   # null curves are returned as maxima over consecutive sub-blocks of SUB valid lags


def block_maxima(v, k):
    """Null of a max over k lags: maxima over consecutive blocks of about k valid lags (k rounded to a multiple
    of SUB), from the sub-block maxima of a null curve."""
    out = dict(n_valid_lags=v['n_valid_lags'], max_over_all=v['max'], mean=v['mean'], sd=v['sd'])
    sub = np.asarray(v['submax'])
    kb = max(1, int(round(k/SUB)))
    nb = len(sub)//kb
    if k <= 0 or nb == 0:
        out['note'] = 'fewer valid lags than k: max over all valid lags only'
        return out
    m = sub[:nb*kb].reshape(nb, kb).max(axis=1)
    out.update(k=int(kb*SUB), blocks=int(nb), block_max_median=r3(np.median(m)), block_max_max=r3(m.max()))
    return out


# ------------------------------------------------------------------ M1: AM vs AM across receivers

def m1(feature):
    R, N = RATE[feature], NWIN[feature]
    out = []
    for session in ('s2', 's3', 's4'):
        gJ, rowsJ = C.am_grid(session, 'J', feature)
        gE, rowsE = C.am_grid(session, 'E', feature)
        gEr = gE.reversed()
        LE = gE.a.shape[1]
        S = int(15*R)
        for rj in rowsJ:
            for re in rowsE:
                a = max(rj['t0'], re['t0'])
                b = min(rj['t0'] + rj['seconds'], re['t0'] + re['seconds'])
                if b - a < 60:
                    continue
                starts = np.arange(a + 15, b - 15 - 19.2 + 1e-9, 19.2)
                curves, rcurves, best, bestlag, rbest, rngJ, rngE = [], [], [], [], [], [], []
                for t in starts:
                    p = int(round(gJ.pos(t)))
                    w = gJ.a[:, p:p + N]
                    if not gJ.v[p:p + N].all():
                        continue
                    if gE.v[p:p + N].all():
                        # envelope dynamic range (p95 - p10, dB, band-averaged for F2) of both receivers' windows
                        rngJ.append(float(np.mean(np.percentile(w, 95, axis=1) - np.percentile(w, 10, axis=1))))
                        we = gE.a[:, p:p + N]
                        rngE.append(float(np.mean(np.percentile(we, 95, axis=1) - np.percentile(we, 10, axis=1))))
                    lo, hi = p - S, p + N + S
                    c = C.local_ncc(w, gE.a[:, lo:hi], gE.v[lo:hi])
                    pr = LE - p - N
                    cr = C.local_ncc(w, gEr.a[:, pr - S:pr + N + S], gEr.v[pr - S:pr + N + S])
                    curves.append(c)
                    rcurves.append(cr)
                    if np.isfinite(c).any():
                        k = int(np.nanargmax(c))
                        best.append(c[k])
                        bestlag.append((k - S)/R)
                    if np.isfinite(cr).any():
                        rbest.append(np.nanmax(cr))
                if len(curves) < 1:
                    continue
                lag = (np.arange(2*S + 1) - S)/R
                M = np.array(curves)
                Mr = np.array(rcurves)
                cnt = np.isfinite(M).sum(axis=0)
                mean = np.nansum(M, axis=0)/np.maximum(cnt, 1)
                valid = cnt >= np.ceil(MIN_FRAC_VALID*len(curves))
                cs = curve_summary(mean, lag, valid)
                cntr = np.isfinite(Mr).sum(axis=0)
                meanr = np.nansum(Mr, axis=0)/np.maximum(cntr, 1)
                validr = cntr >= np.ceil(MIN_FRAC_VALID*len(curves))
                at_peak = M[:, int(np.argmax(np.where(valid, mean, -np.inf)))]
                bl = np.array(bestlag)

                def blocks_in(row, lo_s, hi_s):
                    bs = [blk for blk in row['blocks'] if blk['first_s'] < hi_s - row['t0'] and
                          blk['first_s'] + blk['seconds'] > lo_s - row['t0']]
                    return (min(x['over_median'] for x in bs) if bs else None, min(x['re_other'] for x in bs) if bs else None)
                cj, ce = blocks_in(rj, a, b), blocks_in(re, a, b)
                out.append(dict(
                    session=session, jl1edu=rj['stamp'], edogawa=re['stamp'], overlap_start_utc=C.iso(a),
                    overlap_s=round(b - a, 1), n_windows=len(curves),
                    common_lag=cs,
                    per_window_best=dict(median=r3(np.median(best)), q25=r3(np.percentile(best, 25)),
                                         q75=r3(np.percentile(best, 75)), min=r3(np.min(best)), max=r3(np.max(best))),
                    per_window_best_lag_s=dict(median=r3(np.median(bl)), q25=r3(np.percentile(bl, 25)),
                                               q75=r3(np.percentile(bl, 75)),
                                               frac_within_0p5s_of_common_peak=r3(np.mean(np.abs(bl - cs['peak_lag_s']) <= 0.5))),
                    per_window_at_common_peak=dict(median=r3(np.nanmedian(at_peak)), min=r3(np.nanmin(at_peak))),
                    envelope_range_p95_p10_db_median=dict(jl1edu=r3(np.median(rngJ)) if rngJ else None,
                                                          edogawa=r3(np.median(rngE)) if rngE else None),
                    null_time_reversed=dict(common_lag_peak=r3(np.max(np.where(validr, meanr, -np.inf))),
                                            per_window_best_median=r3(np.median(rbest)) if rbest else None),
                    carrier=dict(
                        jl1edu=dict(line_hz=rj['kcbs_line_hz'], min_block_over_median_db=rj['kcbs_min_block_over_median_db'],
                                    min_block_re_other_db=rj['kcbs_min_block_re_other_db'],
                                    overlap_blocks_min_over_median_db=cj[0], overlap_blocks_min_re_other_db=cj[1]),
                        edogawa=dict(line_hz=re['kcbs_line_hz'], min_block_over_median_db=re['kcbs_min_block_over_median_db'],
                                     min_block_re_other_db=re['kcbs_min_block_re_other_db'],
                                     overlap_blocks_min_over_median_db=ce[0], overlap_blocks_min_re_other_db=ce[1]))))
    return out


# ------------------------------------------------------------------ M2: keyed vs keyed across receivers

def m2(segs, feature):
    R, N = RATE[feature], NWIN[feature]
    S = int(120*R)
    gpr = int(round(1.2*R))
    res = []
    for ka, kb in (('K4_s4_J_102501Z', 'K5_s4_E_102501Z'), ('K1_s2_J_220232Z', 'K2_s2_E_220040Z'),
                   ('K1_s2_J_220232Z', 'K3_s2_E_222046Z')):
        A, B = segs[ka], segs[kb]
        T0, T1 = C.session_span(A['info']['session'])
        g = C.Grid(T0, int((T1 - T0)*R), R, A['feat'][feature].shape[0])
        g.place(B['feat'][feature], B['info']['t0'], kb)
        pa = int(round(g.pos(A['info']['t0'])))
        dgroups = B['info']['first_counter'] - A['info']['first_counter']   # group of A = group of B + dgroups
        curves, curves_m, best, bestlag, bestlag_m, at0, at0m, used = [], [], [], [], [], [], [], []
        for w in A['windows']:
            gb0 = w['g0'] - dgroups
            if gb0 < 0 or gb0 + 16 > B['info']['timeline_groups']:
                continue
            pres_a = A['info']['presence'][w['g0']:w['g0'] + 16]
            pres_b = B['info']['presence'][gb0:gb0 + 16]
            if (pres_a & pres_b).sum() < MIN_JOINT_M2:
                continue
            q = int(round(w['start_s']*R))
            wa = A['feat'][feature][:, q:q + N]
            p = pa + q
            lo, hi = max(p - S, 0), min(p + N + S, g.a.shape[1])
            for store, wm in ((curves, None), (curves_m, np.repeat(pres_a, gpr)[:N])):
                c = C.local_ncc(wa, g.a[:, lo:hi], g.v[lo:hi], wm)
                full = np.full(2*S + 1, np.nan)
                o = lo - (p - S)
                full[o:o + len(c)] = c[:2*S + 1 - o]
                store.append(full)
            full = curves[-1]
            if np.isfinite(full).any():
                k = int(np.nanargmax(full))
                best.append(full[k])
                bestlag.append((k - S)/R)
            fm = curves_m[-1]
            if np.isfinite(fm).any():
                k = int(np.nanargmax(fm))
                bestlag_m.append((k - S)/R)
            seg_b = g.a[:, p:p + N]
            at0.append(C.window_corr(wa, seg_b))
            mask = np.repeat(pres_a & pres_b, gpr)[:N]
            at0m.append(C.window_corr(wa, seg_b, mask))
            used.append((w['start_s'], int(pres_a.sum()), int(pres_b.sum()), int((pres_a & pres_b).sum()), r3(at0[-1]), r3(at0m[-1])))
        if not curves:
            res.append(dict(a=ka, b=kb, n_windows=0))
            continue
        M = np.array(curves)
        lag = (np.arange(2*S + 1) - S)/R
        cnt = np.isfinite(M).sum(axis=0)
        mean = np.nansum(M, axis=0)/np.maximum(cnt, 1)
        valid = cnt >= np.ceil(MIN_FRAC_VALID*len(curves))
        Mm = np.array(curves_m)
        cntm = np.isfinite(Mm).sum(axis=0)
        meanm = np.nansum(Mm, axis=0)/np.maximum(cntm, 1)
        validm = cntm >= np.ceil(MIN_FRAC_VALID*len(curves))
        bl = np.array(bestlag)
        blm = np.array(bestlag_m)
        res.append(dict(
            a=ka, b=kb, expected_lag_s=0.0, overlap_groups=int(min(A['info']['timeline_groups'], dgroups + B['info']['timeline_groups'])
                                                              - max(0, dgroups)),
            n_windows=len(curves), lag_search_s=120,
            windows_start_s_presentA_presentB_joint_at0_at0masked=used,
            common_lag=curve_summary(mean, lag, valid),
            common_lag_a_absent_groups_masked=curve_summary(meanm, lag, validm),
            per_window_best_lag_a_masked_s=dict(median=r3(np.median(blm)) if len(blm) else None,
                                                frac_within_0p05s_of_0=r3(np.mean(np.abs(blm) <= 0.05)) if len(blm) else None),
            per_window_best=dict(median=r3(np.median(best)), min=r3(np.min(best)), max=r3(np.max(best))),
            per_window_best_lag_s=dict(median=r3(np.median(bl)), frac_within_0p05s_of_0=r3(np.mean(np.abs(bl) <= 0.05)),
                                       frac_within_0p5s_of_0=r3(np.mean(np.abs(bl) <= 0.5))),
            per_window_at_lag0=dict(median=r3(np.median(at0)), min=r3(np.min(at0)), max=r3(np.max(at0))),
            per_window_at_lag0_absent_groups_masked=dict(median=r3(np.median(at0m)), min=r3(np.min(at0m)), max=r3(np.max(at0m)))))
    return res


# ------------------------------------------------------------------ M3 / M4: wide-lag job per AM grid

def grid_job(args):
    session, rx, reverse, feature = args
    t = time.time()
    R, N = RATE[feature], NWIN[feature]
    segs, _ = load_segments()
    g, rows = C.am_grid(session, rx, feature)
    if reverse:
        g = g.reversed()
    prep = C.Prepared(g, N)
    L = prep.L
    out = {}
    for name, s in segs.items():
        info = s['info']
        subsets = {'good': [w['start_s'] for w in s['windows'] if w['good']],
                   'loose': [w['start_s'] for w in s['windows'] if w['present_groups'] >= MIN_PRESENT_LOOSE]}
        if 'ref_check' in info:
            subsets['registered_secondary'] = [a for a, _ in info['ref_check']['secondary']]
        allw = sorted({x for v in subsets.values() for x in v})
        G = int(round(max(allw)*R)) if allw else 0
        acc = {k: np.zeros(L - N + 1 + G) for k in subsets}
        cnt = {k: np.zeros(L - N + 1 + G, np.int32) for k in subsets}
        own = (session == info['session']) and not reverse
        pk0 = g.pos(info['t0']) if own else None
        perwin = []
        for a in allw:
            q = int(round(a*R))
            w = s['feat'][feature][:, q:q + N]
            c = prep.ncc(w)
            ok = np.isfinite(c)
            for k, lst in subsets.items():
                if a in lst:
                    acc[k][G - q:G - q + len(c)] += np.where(ok, c, 0)
                    cnt[k][G - q:G - q + len(c)] += ok
            entry = dict(start_s=a)
            if ok.any():
                top = C.peaks(c, 5, int(5*R))
                entry['top'] = [(p, r3(v)) for p, v in top]
                entry['best'] = top[0][1]
                entry['best_p'] = top[0][0]
                if own:
                    lagp = (np.arange(len(c)) - (pk0 + q))/R
                    near = ok & (np.abs(lagp) <= 30)
                    if near.any():
                        i = int(np.nanargmax(np.where(near, c, -np.inf)))
                        entry['best_within_30s'] = r3(c[i])
                        entry['best_within_30s_lag_s'] = r3(lagp[i])
                    entry['best_lag_s'] = r3(lagp[top[0][0]])
                    entry['top_lag_s'] = [r3(lagp[p]) for p, _ in top]
                    # probe lag ranges: max inside the range, and the fraction of equally wide blocks of
                    # valid lags elsewhere in the session whose max is at least as high (empirical p)
                    vals = c[ok]
                    for pname, (plo, phi) in PROBES.items():
                        m = ok & (lagp >= plo) & (lagp <= phi)
                        if m.any():
                            i = int(np.argmax(np.where(m, c, -np.inf)))
                            width = int(m.sum())
                            nb = len(vals)//width
                            bm = vals[:nb*width].reshape(nb, width).max(axis=1) if nb else np.zeros(0)
                            entry[pname] = dict(value=r3(c[i]), lag_s=r3(lagp[i]),
                                                p_emp=r3((np.sum(bm >= c[i]) + 1)/(len(bm) + 1)), n_blocks=int(nb))
            perwin.append(entry)
        summ = {}
        for kk, lst in [(k, v) for k, v in subsets.items()] + [(k + '_min5', v) for k, v in subsets.items()]:
            k = kk.replace('_min5', '')
            if not lst:
                continue
            need = int(np.ceil(MIN_FRAC_VALID*len(lst))) if kk == k else min(5, len(lst))
            valid = cnt[k] >= need
            mean = acc[k]/np.maximum(cnt[k], 1)
            ell = np.arange(L - N + 1 + G) - G          # grid position of keyed frame 0
            if own:
                lag = (ell - pk0)/R
                cs = curve_summary(mean, lag, valid)
                near = valid & (np.abs(lag) <= 30)
                far = valid & (np.abs(lag) > 30)
                cs['peak_within_30s'] = r3(mean[near].max()) if near.any() else None
                cs['peak_within_30s_lag_s'] = r3(lag[near][np.argmax(mean[near])]) if near.any() else None
                cs['peak_beyond_30s'] = r3(mean[far].max()) if far.any() else None
                cs['peak_beyond_30s_lag_s'] = r3(lag[far][np.argmax(mean[far])]) if far.any() else None
                for lim in (60, 600, 3600):
                    m = valid & (np.abs(lag) <= lim)
                    cs[f'peak_within_{lim}s'] = r3(mean[m].max()) if m.any() else None
                    cs[f'peak_within_{lim}s_lag_s'] = r3(lag[m][np.argmax(mean[m])]) if m.any() else None
                cs['lag_range_s'] = [r3(lag[valid].min()), r3(lag[valid].max())] if valid.any() else None
                i0 = int(np.argmin(np.abs(lag)))
                cs['at_lag0'] = r3(mean[i0]) if valid[i0] else None
                CURVES.mkdir(parents=True, exist_ok=True)
                sl = valid & (np.abs(lag) <= 600)
                # compact copy of the curve: full resolution within +-600 s, and 1 s maxima over the whole range
                sec = np.floor(lag[valid]).astype(np.int64)
                us, first = np.unique(sec, return_index=True)
                mx = np.maximum.reduceat(mean[valid], first) if len(first) else np.zeros(0)
                np.savez_compressed(CURVES/f'{name}__{session}{rx}__{feature}__{kk}.npz',
                                    sec_lag=us.astype(np.int32), sec_max=mx.astype(np.float32),
                                    near_lag=lag[sl].astype(np.float32), near_mean=mean[sl].astype(np.float32),
                                    near_n=cnt[k][sl].astype(np.int16))
                summ[kk] = dict(n_windows=len(lst), min_windows_valid=need, **cs)
            else:
                vals = mean[valid]
                nsub = len(vals)//SUB
                summ[kk] = dict(n_windows=len(lst), min_windows_valid=need, n_valid_lags=int(len(vals)),
                               max=r3(vals.max()) if len(vals) else None, mean=r3(vals.mean()) if len(vals) else None,
                               sd=r3(vals.std()) if len(vals) else None,
                               submax=vals[:nsub*SUB].reshape(nsub, SUB).max(axis=1) if nsub else np.zeros(0))
        out[name] = dict(summary=summ, perwin=perwin, own=own)
    return (session, rx, reverse, feature), out, dict(T0=g.T0, rate=R, L=L, seconds=round(time.time() - t, 1),
                                                      pieces=[(r['stamp'], r['t0'], r['seconds']) for r in rows])


def cluster_summary(pw):
    """Largest set of windows whose best lags agree within +-1 s, and rank correlation of best lag with time."""
    if not pw:
        return dict(n=0)
    bl = np.array([w['best_lag_s'] for w in pw])
    bv = np.array([w['best'] for w in pw])
    counts = [int(np.sum(np.abs(bl - x) <= 1.0)) for x in bl]
    i = int(np.argmax(counts))
    members = [w['start_s'] for w in pw if abs(w['best_lag_s'] - bl[i]) <= 1.0]
    return dict(n=len(pw), best_median=r3(np.median(bv)), best_max=r3(bv.max()),
                largest_best_lag_cluster_1s=counts[i], cluster_lag_s=r3(bl[i]), cluster_window_starts_s=members,
                spearman_best_lag_vs_time=r3(spearmanr([w['start_s'] for w in pw], bl)[0]) if len(pw) > 2 else None)


def m3_m4(segs, grid_results):
    """Assemble M3 (own-session wide lags and nulls) and M4 (repeat search) from the per-grid jobs."""
    m3, m4 = {}, {}
    for feature in FEATURES:
        R = RATE[feature]
        m3[feature], m4[feature] = {}, {}
        for name, s in segs.items():
            info = s['info']
            sess, rx = info['session'], info['rx']
            wmeta = {w['start_s']: w for w in s['windows']}
            good = {w['start_s'] for w in s['windows'] if w['good']}
            loose = {w['start_s'] for w in s['windows'] if w['present_groups'] >= MIN_PRESENT_LOOSE}
            entry = {}
            for orx in (rx, 'E' if rx == 'J' else 'J'):
                key = (sess, orx, False, feature)
                res, meta = grid_results[key]
                r = res[name]
                label = 'own_receiver_AM' if orx == rx else 'other_receiver_AM'
                e = dict(grid=f'{sess}{orx}', common_lag=r['summary'])
                pw = [w for w in r['perwin'] if w['start_s'] in loose and 'best' in w]
                e['per_window'] = [dict(start_s=w['start_s'], present_groups=wmeta[w['start_s']]['present_groups'],
                                        codec_label=wmeta[w['start_s']].get('codec_label'), best=w['best'],
                                        best_lag_s=w.get('best_lag_s'), best_within_30s=w.get('best_within_30s'),
                                        best_within_30s_lag_s=w.get('best_within_30s_lag_s'),
                                        **{pn: w[pn] for pn in PROBES if pn in w}) for w in pw]
                e['per_window_summary'] = dict(good=cluster_summary([w for w in pw if w['start_s'] in good]),
                                               loose=cluster_summary(pw))
                e['best_within_30s_median_good'] = r3(np.median([w['best_within_30s'] for w in pw
                                                                 if w['start_s'] in good and w.get('best_within_30s') is not None])) \
                    if any(w['start_s'] in good and w.get('best_within_30s') is not None for w in pw) else None
                probes = {}
                for pn in PROBES:
                    xs = [w for w in pw if pn in w]
                    if xs:
                        probes[pn] = dict(n_windows=len(xs), n_p_below_0p01=int(sum(w[pn]['p_emp'] < 0.01 for w in xs)),
                                          n_p_below_0p05=int(sum(w[pn]['p_emp'] < 0.05 for w in xs)),
                                          median_value=r3(np.median([w[pn]['value'] for w in xs])),
                                          windows_p_below_0p01=[w['start_s'] for w in xs if w[pn]['p_emp'] < 0.01])
                e['probe_summary'] = probes
                entry[label] = e
            # nulls: same keyed windows against other sessions' grids and against the time-reversed own-session grids
            nulls = {}
            for key, (res, meta) in grid_results.items():
                if key[3] != feature or (key[0] == sess and not key[2]):
                    continue
                r = res[name]
                lab = f'{key[0]}{key[1]}' + ('_reversed' if key[2] else '')
                nn = {}
                for k, v in r['summary'].items():
                    kk = entry['own_receiver_AM']['common_lag'].get(k, {}).get('n_lags', 0)
                    nn[k] = block_maxima(v, kk)
                bv = [w['best'] for w in r['perwin'] if w['start_s'] in good and 'best' in w]
                bl = [w['best'] for w in r['perwin'] if w['start_s'] in loose and 'best' in w]
                pw_null = dict(per_window_best_good_median=r3(np.median(bv)) if bv else None,
                               per_window_best_good_max=r3(np.max(bv)) if bv else None,
                               per_window_best_loose_median=r3(np.median(bl)) if bl else None,
                               per_window_best_loose_max=r3(np.max(bl)) if bl else None)
                nulls[lab] = dict(common_lag=nn, **pw_null, grid_seconds=round(meta['L']/R))
            entry['nulls'] = nulls
            m3[feature][name] = entry
            # M4: top hits of every loose window across every non-reversed grid; chance = reversed grids
            hits, rev_best = [], []
            for key, (res, meta) in grid_results.items():
                if key[3] != feature:
                    continue
                r = res[name]
                for w in r['perwin']:
                    if w['start_s'] not in loose or 'top' not in w:
                        continue
                    if key[2]:
                        rev_best.append((w['start_s'], w['best'], f'{key[0]}{key[1]}'))
                        continue
                    tw = info['t0'] + w['start_s']
                    for p, v in w['top']:
                        tam = meta['T0'] + p/R
                        hits.append(dict(window_start_s=w['start_s'], corr=v, grid=f'{key[0]}{key[1]}',
                                         am_station_time_utc=C.iso(tam), offset_s=r3(tam - tw),
                                         same_session=key[0] == sess))
            hits.sort(key=lambda h: -h['corr'])
            rb = np.array([x[1] for x in rev_best]) if rev_best else np.array([np.nan])
            perw = []
            for a in sorted(loose):
                hw = [h for h in hits if h['window_start_s'] == a]
                rw = [x[1] for x in rev_best if x[0] == a]
                if hw:
                    perw.append(dict(start_s=a, present_groups=wmeta[a]['present_groups'], best_hit=hw[0],
                                     best_reversed=r3(max(rw)) if rw else None))

            def clusters_of(hs):
                cl = []
                for h in hs:
                    grp = [x for x in hs if x['grid'] == h['grid'] and abs(x['offset_s'] - h['offset_s']) <= 1.0]
                    cl.append((len({x['window_start_s'] for x in grp}), h['grid'], h['offset_s'],
                               r3(np.mean([x['corr'] for x in grp]))))
                cl = sorted(set(cl), key=lambda c: (-c[0], -c[3]))
                uniq = []
                for c in cl:
                    if all(not (c[1] == u[1] and abs(c[2] - u[2]) <= 1.0) for u in uniq):
                        uniq.append(c)
                return [dict(n_windows=c[0], grid=c[1], offset_s=c[2], mean_corr=c[3]) for c in uniq[:6]]
            # null for the cluster count: the same top-5 hits per window against the reversed grids
            rev_hits = []
            for key, (res, meta) in grid_results.items():
                if key[3] != feature or not key[2]:
                    continue
                for w in res[name]['perwin']:
                    if w['start_s'] in loose and 'top' in w:
                        for p, v in w['top']:
                            rev_hits.append(dict(window_start_s=w['start_s'], corr=v, grid=f'{key[0]}{key[1]}r',
                                                 offset_s=r3(p/R - w['start_s'])))
            m4[feature][name] = dict(
                n_windows=len(loose), n_good=len(good), top10_hits=hits[:10],
                chance_reversed=dict(per_window_best_over_all_reversed_grids_max=r3(np.nanmax(rb)),
                                     per_window_best_median=r3(np.nanmedian(rb)), p95=r3(np.nanpercentile(rb, 95))),
                windows_whose_best_hit_exceeds_max_reversed=int(sum(p['best_hit']['corr'] > np.nanmax(rb) for p in perw)),
                largest_multi_window_clusters=clusters_of(hits),
                largest_multi_window_clusters_reversed_null=clusters_of(rev_hits)[:3],
                per_window=perw)
    return m3, m4


# ------------------------------------------------------------------ registered-window check with own features

def registered_check(segs):
    out = {}
    for name, s in segs.items():
        info = s['info']
        if 'ref_check' not in info:
            continue
        rc = info['ref_check']
        out[name] = dict(registered=dict(peak=r3(rc['coarse']['correlation']), D_s=rc['coarse']['grid_offset_s'],
                                         lag_s=r3(rc['coarse']['grid_offset_s'] - info['centre']),
                                         runner_up=r3(rc['coarse']['runner_up_beyond_0p5s'])))
        for feature in FEATURES:
            R, N = RATE[feature], NWIN[feature]
            g, _ = C.am_grid(info['session'], info['rx'], feature)
            pk0 = g.pos(info['t0'])
            S = int(30*R)
            gpr = int(round(1.2*R))
            for masked in (False, True):
                curves = []
                for a, _ in rc['secondary']:
                    q = int(round(a*R))
                    w = s['feat'][feature][:, q:q + N]
                    p = int(round(pk0)) + q
                    wm = np.repeat(info['presence'][int(round(a/1.2)):int(round(a/1.2)) + 16], gpr)[:N] if masked else None
                    curves.append(C.local_ncc(w, g.a[:, p - S:p + N + S], g.v[p - S:p + N + S], wm))
                M = np.array(curves)
                lag = (np.arange(2*S + 1) - S + int(round(pk0)) - pk0)/R
                mean = np.nanmean(M, axis=0)
                cs = curve_summary(mean, lag, np.isfinite(M).all(axis=0))
                cs['D_s'] = r3(cs['peak_lag_s'] + info['centre'])
                i = int(np.argmin(np.abs(lag - (rc['coarse']['grid_offset_s'] - info['centre']))))
                cs['at_registered_lag'] = r3(mean[i])
                m = (lag >= -7) & (lag <= -3)
                cs['max_in_lag_-7_to_-3s'] = r3(mean[m].max())
                out[name][feature + ('_absent_groups_masked' if masked else '')] = cs
    return out


# ------------------------------------------------------------------ M5: content descriptors

def descriptors(env):
    env = np.asarray(env, float)
    p95 = np.percentile(env, 95)
    pause = float(np.mean(env < p95 - 20))
    x = (env - env.mean())*np.hanning(len(env))
    P = np.abs(np.fft.rfft(x))**2
    f = np.fft.rfftfreq(len(env), 1/C.R1)
    tot = P[(f >= 0.5) & (f <= 20)].sum()
    share = float(P[(f >= 2) & (f <= 8)].sum()/tot) if tot > 1e-9 else None
    return dict(pause_frac=round(pause, 4), mod_2_8hz_share=round(share, 4) if share is not None else None,
                range_p95_p10_db=round(float(p95 - np.percentile(env, 10)), 2))


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    if len(pos) == 0 or len(neg) == 0:
        return None
    gt = (pos[:, None] > neg[None, :]).sum() + 0.5*(pos[:, None] == neg[None, :]).sum()
    return r3(gt/(len(pos)*len(neg)))


def m5(segs):
    N = NWIN['F1']
    grids = {}
    for sess in ('s2', 's4'):
        for rx in 'JE':
            grids[(sess, rx)] = C.am_grid(sess, rx, 'F1')[0]
    rows = {}
    for name, s in segs.items():
        info = s['info']
        f = s['feat']['F1'][0]
        g_own = grids[(info['session'], info['rx'])]
        g_oth = grids[(info['session'], 'E' if info['rx'] == 'J' else 'J')]
        lst = []
        for w in s['windows']:
            q = int(round(w['start_s']*C.R1))
            d = dict(start_s=w['start_s'], good=w['good'], present_groups=w['present_groups'],
                     codec_label=w.get('codec_label'), speech_types=w.get('speech_types'), keyed=descriptors(f[q:q + N]))
            for lab, g in (('am_own', g_own), ('am_other', g_oth)):
                p = int(round(g.pos(info['t0']))) + q
                if p >= 0 and g.v[p:p + N].all() and p + N <= g.a.shape[1]:
                    d[lab] = descriptors(g.a[0, p:p + N])
            lst.append(d)
        rows[name] = lst
    # calibration of a one-threshold speech/music rule on keyed audio with the encoder's codec label
    cal = {}
    for desc in ('mod_2_8hz_share', 'pause_frac'):
        sp = [d['keyed'][desc] for v in rows.values() for d in v if d['good'] and d['codec_label'] == 'speech'
              and d['keyed'][desc] is not None]
        mu = [d['keyed'][desc] for v in rows.values() for d in v if d['good'] and d['codec_label'] == 'music'
              and d['keyed'][desc] is not None]
        cal[desc] = dict(n_speech=len(sp), n_music=len(mu), keyed_median_speech=r3(np.median(sp)), keyed_median_music=r3(np.median(mu)),
                         threshold=r3((np.median(sp) + np.median(mu))/2), keyed_auc_speech_vs_music=auc(sp, mu))
    T = cal['mod_2_8hz_share']['threshold']
    cls = lambda d: '?' if d['mod_2_8hz_share'] is None else ('S' if d['mod_2_8hz_share'] > T else 'M')
    out = dict(rule=f'speech-like iff mod_2_8hz_share > {T} (midpoint of keyed speech-coded / music-coded medians)',
               calibration_on_keyed_K3_K5=cal, segments={})
    for name, lst in rows.items():
        s = segs[name]
        rep = s['info']['report']
        slots = rep['slots']
        tl = rep['timeline_slots']
        summary = dict(
            timeline_groups=s['info']['timeline_groups'], groups_with_data=rep['groups_with_data'],
            complete_groups=rep['complete_groups'], accepted_key_groups=rep['keys']['accepted'],
            frac_groups_with_data=r3(rep['groups_with_data']/s['info']['timeline_groups']),
            frac_slots_exact_role0=r3(slots['exact_role0_words']/tl), frac_slots_role1_fill=r3(slots['role1_partial_fill_words']/tl),
            frac_slots_received_hidden_or_unkeyed=r3(slots['received_unkeyed_or_hidden_role_words']/tl),
            frac_slots_erased_concealed=r3(rep['erased_slots']/tl),
            frac_received_slots_with_audio=r3((slots['exact_role0_words'] + slots['role1_partial_fill_words']) /
                                              max(1, slots['exact_role0_words'] + slots['role1_partial_fill_words'] +
                                                  slots['received_unkeyed_or_hidden_role_words'])),
            presence_source=s['info']['presence_source'],
            n_windows=len(lst), n_good_windows=sum(d['good'] for d in lst))
        g = [d for d in lst if d['good'] and 'am_own' in d and d['keyed']['mod_2_8hz_share'] is not None
             and d['am_own']['mod_2_8hz_share'] is not None]
        both = {}
        for desc in ('mod_2_8hz_share', 'pause_frac', 'range_p95_p10_db'):
            if len(g) > 3:
                both[desc] = dict(spearman_keyed_vs_am_own=r3(spearmanr([d['keyed'][desc] for d in g], [d['am_own'][desc] for d in g])[0]),
                                  keyed_median=r3(np.median([d['keyed'][desc] for d in g])),
                                  am_own_median=r3(np.median([d['am_own'][desc] for d in g])))
        lab = [d for d in g if d['codec_label'] in ('speech', 'music')]
        codec = {}
        if lab:
            for desc in ('mod_2_8hz_share', 'pause_frac'):
                codec[desc] = dict(
                    keyed_auc=auc([d['keyed'][desc] for d in lab if d['codec_label'] == 'speech'],
                                  [d['keyed'][desc] for d in lab if d['codec_label'] == 'music']),
                    am_own_auc=auc([d['am_own'][desc] for d in lab if d['codec_label'] == 'speech'],
                                   [d['am_own'][desc] for d in lab if d['codec_label'] == 'music']),
                    am_other_auc=auc([d['am_other'][desc] for d in lab if d['codec_label'] == 'speech' and 'am_other' in d],
                                     [d['am_other'][desc] for d in lab if d['codec_label'] == 'music' and 'am_other' in d]))
            codec['n_speech_coded'] = sum(d['codec_label'] == 'speech' for d in lab)
            codec['n_music_coded'] = sum(d['codec_label'] == 'music' for d in lab)
            codec['agree_codec_vs_am_own_class'] = r3(np.mean([(d['codec_label'] == 'speech') == (cls(d['am_own']) == 'S') for d in lab]))
            codec['agree_codec_vs_keyed_class'] = r3(np.mean([(d['codec_label'] == 'speech') == (cls(d['keyed']) == 'S') for d in lab]))
        seq = dict(
            codec=''.join({'speech': 'S', 'music': 'M', 'mixed': 'x', None: '.'}[d.get('codec_label')] for d in lst)
            if any(d.get('codec_label') for d in lst) else None,
            keyed_class=''.join(cls(d['keyed']) if d['good'] else '.' for d in lst),
            am_own_class=''.join(cls(d['am_own']) if 'am_own' in d else '-' for d in lst),
            am_other_class=''.join(cls(d['am_other']) if 'am_other' in d else '-' for d in lst))
        agree = r3(np.mean([cls(d['keyed']) == cls(d['am_own']) for d in g])) if g else None
        out['segments'][name] = dict(keyed_report=summary, descriptor_comparison=both, codec_label_tests=codec,
                                     class_sequences=seq, good_windows_class_agreement_keyed_vs_am_own=agree,
                                     windows=lst)
    return out


# ------------------------------------------------------------------ supplementary: does the 6100 kHz AM repeat itself?

def am_self_repeat():
    """Windows of the session-2 AM covering the stretch that matched K3 at lag -260 s (AM station time
    22:16:50-22:26:30 UTC), slid over the whole session-2 AM of the same and of the other receiver (lags within
    +-30 s of zero excluded for the same receiver): per-window best lag and the largest +-1 s cluster."""
    out = {}
    t_lo = C.stamp_time('20261203T221650Z')
    t_hi = C.stamp_time('20261203T222630Z')
    for feature in FEATURES:
        R, N = RATE[feature], NWIN[feature]
        out[feature] = {}
        for src in 'EJ':
            gs, _ = C.am_grid('s2', src, feature)
            for dst in 'EJ':
                gd, _ = C.am_grid('s2', dst, feature)
                prep = C.Prepared(gd, N)
                pw = []
                for t in np.arange(t_lo, t_hi - 19.2, 19.2):
                    p = int(round(gs.pos(t)))
                    if not gs.v[p:p + N].all():
                        continue
                    c = prep.ncc(gs.a[:, p:p + N])
                    lagp = (np.arange(len(c)) - p)/R
                    if src == dst:
                        c[np.abs(lagp) <= 30] = np.nan
                    if not np.isfinite(c).any():
                        continue
                    top = C.peaks(c, 3, int(5*R))
                    pw.append(dict(start_utc=C.iso(t), best=r3(top[0][1]), best_lag_s=r3(lagp[top[0][0]]),
                                   top_lag_s=[r3(lagp[q]) for q, _ in top], top=[r3(v) for _, v in top]))
                bl = np.array([w['best_lag_s'] for w in pw])
                counts = [int(np.sum(np.abs(bl - x) <= 1.0)) for x in bl]
                i = int(np.argmax(counts)) if counts else 0
                near = [w for w in pw if any(abs(l + 3411.1) <= 2 for l in w['top_lag_s'])]
                out[feature][f'{src}->{dst}'] = dict(
                    n_windows=len(pw), largest_cluster=counts[i] if counts else 0, cluster_lag_s=r3(bl[i]) if counts else None,
                    n_windows_with_a_top3_hit_at_lag_minus3411_pm2s=len(near), per_window=pw)
    return out


def derived_k3(results, segs):
    """Numbers derived from M3's per-window probe values for the lag range -262..-258 s (own-receiver AM):
    the windows with empirical p < 0.01, their lags (before / after keyed 450 s), and the mean of the per-window
    maxima over the registered secondary windows (each window at its own best lag in the range)."""
    out = {}
    pn = 'k3_cluster_-262_to_-258s'
    for feature in FEATURES:
        out[feature] = {}
        for name, s in segs.items():
            pw = [w for w in results['M3'][feature][name]['own_receiver_AM']['per_window'] if pn in w]
            sig = [w for w in pw if w[pn]['p_emp'] < 0.01]
            e = dict(n_windows=len(pw), n_p_below_0p01=len(sig),
                     sig_window_starts_s=[w['start_s'] for w in sig],
                     sig_lag_median_before_450s=r3(np.median([w[pn]['lag_s'] for w in sig if w['start_s'] < 450])) if any(w['start_s'] < 450 for w in sig) else None,
                     sig_lag_median_from_450s=r3(np.median([w[pn]['lag_s'] for w in sig if w['start_s'] >= 450])) if any(w['start_s'] >= 450 for w in sig) else None,
                     sig_value_median=r3(np.median([w[pn]['value'] for w in sig])) if sig else None)
            if 'ref_check' in s['info']:
                reg = {a for a, _ in s['info']['ref_check']['secondary']}
                vals = [w[pn]['value'] for w in pw if w['start_s'] in reg]
                e['registered_secondary_mean_of_per_window_max_in_range'] = r3(np.mean(vals)) if vals else None
                e['registered_secondary_n_with_value'] = len(vals)
            out[feature][name] = e
    return out


# ------------------------------------------------------------------ main

def main():
    t0 = time.time()
    segs, proxy = load_segments()
    results = dict(
        description='Implementation B, reference-check diagnosis (descriptive, development data). See NOTES.md.',
        conventions=dict(lag='AM station time minus keyed (or JL1EDU) station time at the match, seconds; '
                             '0 = wall-clock/counter-clock expectation; registered D = centre + lag',
                         features=dict(F1='FIR 300-3400 Hz, 10 ms RMS, dB (100 Hz)',
                                       F2='4-band (300-800-1500-2500-3400 Hz) 100 ms Hann STFT at 50 ms hop, dB (20 Hz)'),
                         window='19.2 s (16 DRM groups); keyed windows tiled from group 25 in steps of 16',
                         good_window=f'>= {MIN_PRESENT} of 16 groups with data',
                         min_frac_windows_valid_at_a_lag=MIN_FRAC_VALID),
        presence_proxy=proxy,
        keyed_segments={n: dict(dir=s['info']['dir'], first_counter=s['info']['first_counter'],
                                t0_utc=C.iso(s['info']['t0']), timeline_s=s['info']['timeline_seconds'],
                                n_windows=len(s['windows']), n_good=sum(w['good'] for w in s['windows']),
                                centre_s=s['info'].get('centre'),
                                windows=[{k: v for k, v in w.items()} for w in s['windows']])
                        for n, s in segs.items()})
    print('segments loaded', round(time.time() - t0, 1), flush=True)
    results['registered_window_check'] = registered_check(segs)
    print('registered check', json.dumps({k: {f: v[f]['peak'] for f in v if f != 'registered'} for k, v in results['registered_window_check'].items()}), flush=True)
    results['M1'] = {f: m1(f) for f in FEATURES}
    print('M1 done', round(time.time() - t0, 1), flush=True)
    results['M2'] = {f: m2(segs, f) for f in FEATURES}
    print('M2 done', round(time.time() - t0, 1), flush=True)
    jobs = [(sess, rx, rev, f) for f in FEATURES for (sess, rx) in GRIDS for rev in (False, True)]
    grid_results = {}
    with ProcessPoolExecutor(2) as pool:
        for key, res, meta in pool.map(grid_job, jobs):
            grid_results[key] = (res, meta)
            print('grid', key, meta['seconds'], 's', flush=True)
    results['grid_meta'] = {f'{k[0]}{k[1]}{"_rev" if k[2] else ""}_{k[3]}': dict(T0_utc=C.iso(m['T0']), frames=m['L'],
                                                                               files=[(p[0], C.iso(p[1]), p[2]) for p in m['pieces']])
                            for k, (_, m) in grid_results.items() if not k[2]}
    results['M3'], results['M4'] = m3_m4(segs, grid_results)
    results['derived_k3_shared_stretch'] = derived_k3(results, segs)
    print('M3/M4 done', round(time.time() - t0, 1), flush=True)
    results['supp_am_self_repeat'] = am_self_repeat()
    print('AM self-repeat done', round(time.time() - t0, 1), flush=True)
    results['M5'] = m5(segs)
    print('M5 done', round(time.time() - t0, 1), flush=True)
    results['runtime_s'] = round(time.time() - t0, 1)
    text = json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    (C.OUT/'results_b.json').write_text(text + '\n')
    (Path(__file__).resolve().parent/'results_b.json').write_text(text + '\n')
    print('written', round(time.time() - t0, 1))


if __name__ == '__main__':
    main()
