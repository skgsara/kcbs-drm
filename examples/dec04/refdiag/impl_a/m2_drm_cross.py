#!/usr/bin/env python3
"""M2: cross-receiver DRM agreement (keyed render vs keyed render), the positive control for the method.

Pairs: s4 JL1EDU 102501Z vs s4 Edogawa 102501Z; s2 JL1EDU 220232Z vs s2 Edogawa 220040Z and 222046Z.
Both renders start at a group boundary, so the expected shift is exact in counter terms:
s0 = (first_counter_ref - first_counter_other)*120 frames (other index = ref index + s0).
Windows: 19.2 s windows of the reference (JL1EDU) render from score_capture.select()'s tiling, in two sets:
  - 'eligible': the passage rule's eligible windows (primary + secondary);
  - 'keyed8': windows with at least 8 of 16 groups keyed (any codec mode).
Statistic: the registered one (mean over windows of the normalised envelope correlation at a common shift),
over shifts s0 +- 12000 frames (+-120 s); windows whose segment falls outside the other render at a shift
are excluded at that shift (at least half the windows are required). Per window: correlation at s0, best
over +-120 s and its lag. Null: the same windows against the time-reversed other render.
"""
import json

import numpy as np

from common import FR, WIN, keyed_env, keyed_info, ncc_all, parabolic, peak_summary, q, r4, save, selection, unit, \
    common_shift_stat

LAG = 12000
PAIRS = [('s4_jl1edu_102501Z', 's4_edo_102501Z'), ('s2_jl1edu_220232Z', 's2_edo_220040Z'),
         ('s2_jl1edu_220232Z', 's2_edo_222046Z')]


def window_sets(sel):
    sets = {'eligible': [w for w in sel['windows'] if w['eligible']],
            'keyed8': [w for w in sel['windows'] if w['keyed_groups'] >= 8]}
    return sets


def other_window(sel_o, first_group):
    """The other render's tiled window covering the same counters (if its tiling starts at that group)."""
    for w in sel_o['windows']:
        if w['first_group'] <= first_group < w['first_group'] + 16:
            return w
    return None


def run(ref, oth):
    ir, io = keyed_info(ref), keyed_info(oth)
    er, eo = keyed_env(ref), keyed_env(oth)
    sr, so = selection(ref), selection(oth)
    s0 = (ir['first_counter'] - io['first_counter'])*120
    out = dict(ref=ref, other=oth, s0_frames=s0, s0_s=s0/FR,
               overlap_groups=int(min(ir['first_counter'] + sr['timeline_groups'], io['first_counter'] + so['timeline_groups'])
                                  - max(ir['first_counter'], io['first_counter'])))
    for name, ws in window_sets(sr).items():
        starts = [int(round(w['start_s']*FR)) for w in ws]
        # keep windows whose expected position lies inside the other render
        keep = [i for i, p in enumerate(starts) if 0 <= p + s0 and p + s0 + WIN <= len(eo)]
        ws = [ws[i] for i in keep]
        starts = [starts[i] for i in keep]
        if len(starts) < 1:
            out[name] = dict(n_windows=0)
            continue
        shifts, mean, cnt, mat = common_shift_stat(er, starts, eo, np.ones(len(eo), bool), s0 - LAG, s0 + LAG)
        pk = peak_summary(shifts, mean, ref_shift=s0)
        i = int(np.nanargmax(mean))
        _, nmean, _, nmat = common_shift_stat(er, starts, eo[::-1].copy(), np.ones(len(eo), bool), s0 - LAG, s0 + LAG)
        npk = peak_summary(shifts, nmean, ref_shift=s0)
        k0 = int(np.where(shifts == s0)[0][0])
        per = []
        for j, (w, p) in enumerate(zip(ws, starts)):
            row = mat[j]
            b = int(np.nanargmax(row))
            wo = other_window(so, w['first_group'])
            per.append(dict(start_s=w['start_s'], first_group=w['first_group'], ref_keyed_groups=w['keyed_groups'],
                            ref_speech_types=w['speech_types'],
                            other_keyed_groups_in_tile=None if wo is None else wo['keyed_groups'],
                            at_expected=r4(row[k0]), best=r4(row[b]), best_lag_s=round((shifts[b] - s0)/FR, 2),
                            null_best=r4(np.nanmax(nmat[j]))))
        at0 = np.array([d['at_expected'] for d in per], float)
        best = np.array([d['best'] for d in per], float)
        out[name] = dict(
            n_windows=len(starts), common_shift=dict(
                peak=r4(pk['peak']), lag_s=pk['lag_s'], lag_refined_s=round((parabolic(shifts, mean, i) - s0)/FR, 3),
                runner_up=r4(pk['runner_up']), runner_up_lag_s=pk['runner_up_lag_s'], n_shifts=pk['n_shifts'],
                at_expected=r4(mean[k0])),
            null_reversed=dict(peak=r4(npk['peak']), lag_s=npk['lag_s']),
            per_window_at_expected=q(at0), per_window_best=q(best),
            frac_windows_best_lag_within_0p5s=r4(np.mean(np.abs([d['best_lag_s'] for d in per]) <= 0.5)),
            per_window_null_best=q([d['null_best'] for d in per]),
            windows=per)
        print(ref, oth, name, out[name]['n_windows'], out[name]['common_shift'], out[name]['null_reversed'],
              out[name]['per_window_at_expected'], flush=True)
    return out


def main():
    res = [run(a, b) for a, b in PAIRS]
    save('m2.json', dict(method=__doc__, pairs=res))


if __name__ == '__main__':
    main()
