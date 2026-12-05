#!/usr/bin/env python3
"""M5: content descriptors per 19.2 s window, for the keyed DRM render and for the AM at the same broadcast time.

Windows: every score_capture.select() tile of each keyed render. AM: the same receiver's session grid at the
counter-clock expectation (lag 0: same station time); for session 2 also at lag -260.39 s (the M3 lag), post hoc.
Descriptors, on the registered 10 ms log10-RMS envelope (300-3400 Hz):
  - pause_frac: fraction of frames more than 20 dB (1.0 in log10 amplitude) below the window's 95th percentile;
  - mod_share_2_8: share of the envelope modulation power (log envelope, mean removed, Hann window, |rfft|^2)
    in 2-8 Hz, relative to 0.5-50 Hz;
  - DRM only: the codec-mode classes from select() (speech_types = share of speech-coder mode bytes;
    active_types), keyed_groups and keyed_slots/960 (share of the window's slots with exact or role-1 audio),
    and the share of digital-silence frames (envelope at the log floor, < -5.9).
Class rule, fixed before looking at the numbers: 'speech' if pause_frac >= 0.10 and mod_share_2_8 >= 0.30;
'music' if pause_frac < 0.05 and mod_share_2_8 < 0.30; otherwise 'ambiguous'. DRM codec class: 'speech' if
speech_types >= 0.9, 'non-speech' if speech_types <= 0.3, else 'mixed'.
Agreement: AM class vs DRM envelope class, AM class vs DRM codec class (window by window), and Spearman
correlations of the descriptor series. Also each render's report.json summary (decoded vs concealed slots).
"""
import numpy as np
from scipy.stats import spearmanr

from common import FR, KEYED, WIN, am_files, keyed_env, keyed_info, r4, save, selection, session_grid

F = np.fft.rfftfreq(WIN, 1/FR)
HANN = np.hanning(WIN)
BAND = (F >= 2) & (F <= 8)
TOTAL = (F >= 0.5) & (F < 50)
LAG260 = -26039


def descriptors(e):
    p95 = np.percentile(e, 95)
    pause = float(np.mean(e < p95 - 1.0))
    s = np.abs(np.fft.rfft((e - e.mean())*HANN))**2
    share = float(s[BAND].sum()/s[TOTAL].sum()) if s[TOTAL].sum() > 0 else float('nan')
    return pause, share


def env_class(pause, share):
    if pause >= 0.10 and share >= 0.30:
        return 'speech'
    if pause < 0.05 and share < 0.30:
        return 'music'
    return 'ambiguous'


def codec_class(st):
    return 'speech' if st >= 0.9 else ('non-speech' if st <= 0.3 else 'mixed')


def agreement(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    both = [(x, y) for x, y in pairs if x != 'ambiguous' and y not in ('ambiguous', 'mixed')]
    norm = {'non-speech': 'music'}
    agree = sum(norm.get(y, y) == x for x, y in both)
    return dict(n_windows=len(pairs), n_both_decided=len(both), n_agree=int(agree),
                frac_agree=r4(agree/len(both)) if both else None)


def main():
    rows = am_files()
    grids = {}
    res = {}
    for key in KEYED:
        info = keyed_info(key)
        sel = selection(key)
        ew = keyed_env(key)
        gk = (info['session'], info['rx'])
        if gk not in grids:
            grids[gk] = session_grid(rows, *gk)
        g = grids[gk]
        ref = int(round((info['t_first'] - g['t_start'])*FR))
        lags = {'lag0': 0}
        if info['session'] == 's2':
            lags['lag-260.39'] = LAG260
        per = []
        for w in sel['windows']:
            p = int(round(w['start_s']*FR))
            e = ew[p:p + WIN]
            dp, ds = descriptors(e)
            d = dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'], keyed_slot_frac=r4(w['keyed_slots']/960),
                     speech_types=w['speech_types'], active_types=w['active_types'],
                     drm_silent_frac=r4(np.mean(e < -5.9)), drm_pause_frac=r4(dp), drm_mod_share_2_8=r4(ds),
                     drm_env_class=env_class(dp, ds), drm_codec_class=codec_class(w['speech_types']))
            for name, L in lags.items():
                a = p + ref + L
                if a >= 0 and a + WIN <= len(g['env']) and g['valid'][a:a + WIN].all():
                    ap, as_ = descriptors(g['env'][a:a + WIN])
                    d[f'am_{name}'] = dict(pause_frac=r4(ap), mod_share_2_8=r4(as_), env_class=env_class(ap, as_),
                                           over_median=r4(g['over_median'][a + WIN//2]),
                                           re_other=r4(g['re_other'][a + WIN//2]))
                else:
                    d[f'am_{name}'] = None
            per.append(d)
        summary = {}
        for name in lags:
            ok = [d for d in per if d[f'am_{name}'] is not None]
            okk = [d for d in ok if d['keyed_groups'] >= 8]
            am_c = [d[f'am_{name}']['env_class'] for d in ok]
            s = dict(
                n_windows=len(ok),
                am_vs_drm_env=agreement(am_c, [d['drm_env_class'] for d in ok]),
                am_vs_drm_codec=agreement(am_c, [d['drm_codec_class'] for d in ok]),
                am_vs_drm_codec_keyed8=agreement([d[f'am_{name}']['env_class'] for d in okk],
                                                 [d['drm_codec_class'] for d in okk]),
                am_class_counts={c: am_c.count(c) for c in ('speech', 'music', 'ambiguous')})
            for desc in ('pause_frac', 'mod_share_2_8'):
                a = [d[f'am_{name}'][desc] for d in okk]
                b = [d[f'drm_{desc}'] for d in okk]
                if len(a) >= 5:
                    rho, pv = spearmanr(a, b)
                    s[f'spearman_{desc}_keyed8'] = dict(rho=r4(rho), p=r4(pv), n=len(a))
            if len(okk) >= 5:
                rho, pv = spearmanr([d[f'am_{name}']['pause_frac'] for d in okk], [d['speech_types'] for d in okk])
                s['spearman_am_pause_vs_drm_speech_types_keyed8'] = dict(rho=r4(rho), p=r4(pv), n=len(okk))
            summary[name] = s
        rep = info['report']
        ts = rep['timeline_slots']
        sl = rep['slots']
        keyed_slots = sl['exact_role0_words'] + sl['role1_partial_fill_words']
        report = dict(timeline_seconds=rep['timeline_seconds'], timeline_slots=ts,
                      exact_role0_frac=r4(sl['exact_role0_words']/ts), role1_fill_frac=r4(sl['role1_partial_fill_words']/ts),
                      keyed_frac=r4(keyed_slots/ts), erased_frac=r4(rep['erased_slots']/ts),
                      keyed_plus_erased_equals_timeline=bool(keyed_slots + rep['erased_slots'] == ts),
                      groups_with_data=rep['groups_with_data'], complete_groups=rep['complete_groups'],
                      accepted_key_groups=rep['keys']['accepted'],
                      received_unkeyed_or_hidden_role_words=sl['received_unkeyed_or_hidden_role_words'],
                      drm_silent_frame_frac_whole=r4(np.mean(ew < -5.9)))
        drm_cls = [d['drm_codec_class'] for d in per]
        res[key] = dict(report_summary=report, summary=summary,
                        drm_codec_class_counts={c: drm_cls.count(c) for c in ('speech', 'mixed', 'non-speech')},
                        drm_env_class_counts={c: [d['drm_env_class'] for d in per].count(c)
                                              for c in ('speech', 'music', 'ambiguous')},
                        windows=per)
        print(key, report, summary, flush=True)
    save('m5.json', dict(method=__doc__, keyed=res))


if __name__ == '__main__':
    main()
