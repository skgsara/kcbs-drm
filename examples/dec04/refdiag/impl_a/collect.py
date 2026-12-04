#!/usr/bin/env python3
"""Collect M0-M5 (work/refdiag/a/m*.json) into examples/dec04/refdiag/impl_a/results_a.json: a 'summary' block
with the key numbers (plus a few derived ones computed here, documented in NOTES.md) and 'details' holding every
measurement JSON in full."""
import json
from pathlib import Path

import numpy as np

from common import CAP, OUT, r4

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((OUT/name).read_text())


def m2_summary(m2):
    out = []
    for p in m2['pairs']:
        row = dict(ref=p['ref'], other=p['other'], s0_s=p['s0_s'], overlap_groups=p['overlap_groups'])
        for s in ('eligible', 'keyed8'):
            d = p.get(s)
            if not d or not d.get('n_windows'):
                continue
            both = [w['at_expected'] for w in d['windows'] if (w['other_keyed_groups_in_tile'] or 0) >= 11
                    and w['ref_keyed_groups'] >= 11]
            weak = [w['at_expected'] for w in d['windows'] if (w['other_keyed_groups_in_tile'] or 0) <= 3]
            row[s] = dict(n_windows=d['n_windows'], common_shift=d['common_shift'], null_reversed=d['null_reversed'],
                          per_window_at_expected=d['per_window_at_expected'],
                          frac_windows_best_lag_within_0p5s=d['frac_windows_best_lag_within_0p5s'],
                          at_expected_median_both_receivers_ge11_keyed_groups=r4(np.median(both)) if both else None,
                          n_both_ge11=len(both),
                          at_expected_median_other_le3_keyed_groups=r4(np.median(weak)) if weak else None,
                          n_other_le3=len(weak))
        out.append(row)
    return out


def m3_summary(m3):
    out = {}
    for key, v in m3['keyed'].items():
        row = dict(n_windows=v['n_windows'], targets={}, nulls={})
        for t, T in v['targets'].items():
            row['targets'][t] = {s: {k: x[k] for k in ('peak', 'lag_s', 'lag_refined_s', 'runner_up_beyond_0p5s',
                                                      'runner_up_lag_s', 'n_shifts', 'lag_range_s', 'p99_9', 'std')
                                     } | {'within_pm30s': x.get('within_pm30s'),
                                          'near_nov28_lag_-8_to_-2s': x.get('near_nov28_lag_-8_to_-2s')}
                                 for s, x in T['sets'].items()}
            row['targets'][t]['per_window_best'] = T['per_window_best']
            if t == 'own':
                row['targets'][t]['per_window_best_lag_cluster_2s'] = T['per_window_best_lag_cluster_2s']
                row['targets'][t]['adjacent_pairs_best_lag_within_1s'] = T['adjacent_pairs_best_lag_within_1s']
            row['targets'][t]['blocks_of_4'] = T['blocks_of_4']
        for n, N in v['nulls'].items():
            row['nulls'][n] = dict(sets=N['sets'], per_window_best=N['per_window_best'],
                                   per_window_best_lag_cluster_2s=N['per_window_best_lag_cluster_2s'])
        if 'registered_reproduction' in v:
            row['registered_reproduction'] = v['registered_reproduction']
        out[key] = row
    return out


def lag260_summary(m3b, m3):
    """s2 Edogawa 222046Z: matched windows, lag segments, and the registered windows evaluated at the M3 lag."""
    out = {}
    for key, v in m3b['keyed'].items():
        out[key] = {t: dict(n_windows=T['n_windows'], per_window_best=T['per_window_best'],
                            per_window_null_best=T['per_window_null_best'], null_p99=T['null_p99'],
                            n_windows_best_above_null_p99=T['n_windows_best_above_null_p99'],
                            windows_above_null_p99=[(w['start_s'], w['drm_utc'], w['best'], w['best_lag_s'], w['am_file'])
                                                    for w in T['windows'] if T['null_p99'] and w['best'] > T['null_p99']])
                    for t, T in v.items()}
    # registered windows of s2 Edogawa 222046Z at the lag found by M3, with and without the 0.34 s step
    reg = json.loads((CAP/'eval-s2-edo'/'ref_check.json').read_text())
    for t in ('own', 'other'):
        W = {w['start_s']: w for w in m3b['keyed']['s2_edo_222046Z'][t]['windows']}
        res = {}
        for name, wins in (('secondary', reg['secondary']), ('primary', reg['primary'])):
            fixed, step = [], []
            for a, _ in wins:
                w = W.get(a)
                if w is None or w['at_fixed']['-260.39'] is None:
                    continue
                fixed.append(w['at_fixed']['-260.39'])
                step.append(w['at_fixed']['-260.39'] if a < 450 else w['at_fixed']['-260.04'])
            res[name] = {'n_windows_usable': len(fixed), 'n_windows': len(wins),
                         'per_window_at_-260.39': fixed, 'mean_at_-260.39': r4(np.mean(fixed)) if fixed else None,
                         'per_window_with_step': step, 'mean_with_step': r4(np.mean(step)) if step else None}
        out.setdefault('registered_windows_s2_edo_222046Z', {})[t] = res
    w = m3b['keyed']['s2_edo_222046Z']['own']['windows']
    seg1 = [x for x in w if x['start_s'] < 450 and x['best'] > 0.3 and abs(x['best_lag_s'] + 260.39) < 0.05]
    seg2 = [x for x in w if x['start_s'] >= 450 and x['best'] > 0.3 and abs(x['best_lag_s'] + 260.045) < 0.05]
    out['lag_segments_s2_edo_222046Z_own'] = dict(
        segment1=dict(lag_s_median=r4(np.median([x['best_lag_s'] for x in seg1])),
                      drm_utc=[seg1[0]['drm_utc'], seg1[-1]['drm_utc']], n_windows=len(seg1)),
        segment2=dict(lag_s_median=r4(np.median([x['best_lag_s'] for x in seg2])),
                      drm_utc=[seg2[0]['drm_utc'], seg2[-1]['drm_utc']], n_windows=len(seg2)),
        last_matching_window_drm_utc=seg2[-1]['drm_utc'],
        rule='windows with best correlation > 0.3 within [-275, -245] s whose refined best lag is within 0.05 s of '
             '-260.39 (start < 450 s) or -260.045 (start >= 450 s)')
    return out


def m4_summary(m4):
    return dict(total_positions_per_window=m4['total_positions_per_window'],
                null_per_window_best_all=m4['null_per_window_best_all'],
                real_per_window_best_all=m4['real_per_window_best_all'],
                keyed={k: {x: v[x] for x in ('n_windows', 'per_window_best', 'per_window_null_best', 'n_best_above_null_max',
                                             'best_hit_lag_cluster', 'null_best_hit_lag_cluster')}
                       for k, v in m4['keyed'].items()},
                top20=m4['top20'])


def m5_summary(m5):
    out = {}
    for k, v in m5['keyed'].items():
        W = v['windows']
        am = [w['am_lag0'] for w in W if w['am_lag0']]
        out[k] = dict(report_summary=v['report_summary'], drm_codec_class_counts=v['drm_codec_class_counts'],
                      drm_env_class_counts=v['drm_env_class_counts'], agreement=v['summary'],
                      am_lag0_pause_frac_median=r4(np.median([a['pause_frac'] for a in am])),
                      am_lag0_mod_share_median=r4(np.median([a['mod_share_2_8'] for a in am])),
                      drm_keyed8_pause_frac_median=r4(np.median([w['drm_pause_frac'] for w in W if w['keyed_groups'] >= 8])),
                      drm_keyed8_mod_share_median=r4(np.median([w['drm_mod_share_2_8'] for w in W if w['keyed_groups'] >= 8])))
    return out


def main():
    m = {n: load(f'{n}.json') for n in ('m0', 'm1', 'm2', 'm3', 'm3b_lag260', 'm3c_lag_probe', 'm4', 'm5')}
    m1 = m['m1']
    summary = dict(
        M0=dict(all_reproduced=m['m0']['all_reproduced'],
                runs={k: dict(peak=r4(v['rerun']['correlation']), runner_up=r4(v['rerun']['runner_up_beyond_0p5s']),
                              offset_s=v['rerun']['offset_s'], runner_up_offset_s=v['rerun']['runner_up_offset_s'],
                              primary=v['rerun_primary'], max_abs_difference=v['max_abs_difference'])
                      for k, v in m['m0']['runs'].items()}),
        M1=dict(pairs=[dict(session=s, jl1edu=p['jl1edu'], edo=p['edo'], overlap_s=p['overlap_s'], n_windows=p['n_windows'],
                            common_shift=p['common_shift'], common_shift_null_reversed=p['common_shift_null_reversed'],
                            per_window_best=p['per_window_best'], per_window_null_best=p['per_window_null_best'],
                            frac_windows_best_lag_within_0p5s_of_common_peak=p['frac_windows_best_lag_within_0p5s_of_common_peak'],
                            carrier=p['carrier'])
                       for s, ps in m1['pairs'].items() for p in ps],
                pooled_by_carrier=m1['pooled_by_carrier']),
        M2=m2_summary(m['m2']),
        M3=m3_summary(m['m3']),
        M3_followup_lag_minus260=lag260_summary(m['m3b_lag260'], m['m3']),
        M3_followup_probes={k: {t: {x: T[x] for x in ('n_windows', 'per_window_best', 'per_window_null_best', 'null_p99',
                                                    'above_null_p99')} for t, T in v.items()}
                            for k, v in m['m3c_lag_probe']['probes'].items()},
        M4=m4_summary(m['m4']),
        M5=m5_summary(m['m5']),
    )
    out = dict(description='Reference-check diagnosis, implementation A. Descriptive development analysis of sessions '
                           '2-4 (session 1 AM in M4 only); decides nothing. See NOTES.md for every number\'s method.',
               outputs_dir=str(OUT.relative_to(OUT.parents[2])), summary=summary, details=m)
    (HERE/'results_a.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(summary['M3_followup_lag_minus260']['registered_windows_s2_edo_222046Z'], indent=1))
    print(json.dumps(summary['M3_followup_lag_minus260']['lag_segments_s2_edo_222046Z_own'], indent=1))
    print(json.dumps(summary['M2'], indent=1)[:3000])


if __name__ == '__main__':
    main()
