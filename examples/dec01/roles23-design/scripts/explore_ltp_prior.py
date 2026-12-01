#!/usr/bin/env python3
"""EXPLORATORY (not registered): can header-level continuity pin the 'header-only' bits of role-3 j2?

On a TCX20 frame with the usual 1-bit overlap code, j2 = frame bits 56..63 holds the low 5 bits of the 9-bit
TCX-LTP lag index (b0..b4), the 2-bit LTP gain index (b5..b6) and the ctx-HM flag (b7), when LTP is on (the LTP
flag at bit 51 is in a clear byte).  With ctx-HM off these lag/gain bits do not change the integer spectrum
(see exploratory_structure.json, E), so the gate and spectral continuity cannot see them.  Here they are
scored from headers alone, for every role-3 instance of the ten spent sources:
  lag  (32 hypotheses for the shared 5-bit mask): sum over cycles c = 0..13 with LTP on in the role-3 frame and
       in the following role-0 frame of min(|lag3 - lag0|, 32) in index units (no fitted parameters)
  gain (4 hypotheses for the shared 2-bit mask): sum of |gain3 - gain0| over the same cycles
Frames whose overlap code is not 1 bit (0.3%) or that are transition frames are left out (the receiver knows
neither for sure; under the pinned j0 bits it does).  Reported: rank of the true mask (ties count against it).

Usage: PYTHONDONTWRITEBYTECODE=1 python3 explore_ltp_prior.py
"""
import time

import numpy as np

import r23lib as L


def rank_true(score, t):
    return int((score < score[t]).sum() + (score == score[t]).sum())


def main():
    t0 = time.time()
    res = dict(label='EXPLORATORY: spent syn-dev sources only; header-level LTP continuity for role-3 j2; '
                     'not a registered measurement', inputs={}, roles=[])
    with L.TcxProbe() as tp:
        for name in L.SPENT:
            fr, inp = L.load_flat(name)
            res['inputs'].update(inp)
            tcx = L.core_class(fr[:, 0]) == 1
            idx = np.where(tcx)[0]
            R = tp.light(fr[idx], compact=1)
            n = len(fr)
            ok = np.zeros(n, bool)
            lag = np.full(n, -1)
            gain = np.full(n, -1)
            ltpon = np.zeros(n, bool)
            v, m = R['vals'], R['marks']
            good = (R['kind'] == 1) & (v[:, L.VI['last_core_bs']] == 1) & \
                   (m[:, L.MI['after_overlap']] - m[:, L.MI['after_last_core_bs']] == 1) & \
                   (m[:, L.MI['after_nf']] == 51)
            ok[idx] = good
            ltpon[idx] = v[:, L.VI['ltp_on']] != 0
            lag[idx] = v[:, L.VI['ltp_lag_idx']]
            gain[idx] = v[:, L.VI['ltp_gain_idx']]
            for g in range(n//60):
                cyc = [c for c in range(14) if ok[60*g + 4*c + 3] and ltpon[60*g + 4*c + 3] and
                       ok[60*g + 4*c + 4] and ltpon[60*g + 4*c + 4]]
                if len(cyc) < 2:
                    continue
                f3 = np.array([60*g + 4*c + 3 for c in cyc])
                f0 = f3 + 1
                lo5 = lag[f3] & 31
                hi = lag[f3] - lo5
                # mask hypothesis h on the 5 low bits: candidate plaintext lo5 ^ h ^ t, truth t = 0 (relative)
                s_lag = np.array([np.minimum(np.abs((hi + (lo5 ^ h)) - lag[f0]), 32).sum() for h in range(32)])
                s_gain = np.array([np.abs((gain[f3] ^ h) - gain[f0]).sum() for h in range(4)])
                res['roles'].append(dict(src=name, g=g, n_cyc=len(cyc), lag_rank=rank_true(s_lag, 0),
                                         gain_rank=rank_true(s_gain, 0)))
    r = res['roles']
    lr = np.array([x['lag_rank'] for x in r])
    gr = np.array([x['gain_rank'] for x in r])
    nc = np.array([x['n_cyc'] for x in r])
    res['summary'] = dict(roles=len(r), lag_top1=float((lr == 1).mean()), lag_top2=float((lr <= 2).mean()),
                          gain_top1=float((gr == 1).mean()), gain_top2=float((gr <= 2).mean()),
                          both_top1=float(((lr == 1) & (gr == 1)).mean()),
                          # added after the design review: the joint the option-B set needs (lag top-2 x gain top-2)
                          both_top2=float(((lr <= 2) & (gr <= 2)).mean()),
                          lag_top2_gain_top1=float(((lr <= 2) & (gr == 1)).mean()),
                          lag_top1_gain_top2=float(((lr == 1) & (gr <= 2)).mean()),
                          by_cycles={'2-4': dict(n=int(((nc >= 2) & (nc <= 4)).sum()),
                                                 lag_top1=float((lr[(nc >= 2) & (nc <= 4)] == 1).mean()) if ((nc >= 2) & (nc <= 4)).any() else None,
                                                 gain_top1=float((gr[(nc >= 2) & (nc <= 4)] == 1).mean()) if ((nc >= 2) & (nc <= 4)).any() else None),
                                     '5-9': dict(n=int(((nc >= 5) & (nc <= 9)).sum()),
                                                 lag_top1=float((lr[(nc >= 5) & (nc <= 9)] == 1).mean()) if ((nc >= 5) & (nc <= 9)).any() else None,
                                                 gain_top1=float((gr[(nc >= 5) & (nc <= 9)] == 1).mean()) if ((nc >= 5) & (nc <= 9)).any() else None),
                                     '10-14': dict(n=int((nc >= 10).sum()),
                                                   lag_top1=float((lr[nc >= 10] == 1).mean()) if (nc >= 10).any() else None,
                                                   gain_top1=float((gr[nc >= 10] == 1).mean()) if (nc >= 10).any() else None)})
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_ltp_prior.json')
    print('wrote', p, '%.0fs' % res['seconds'])
    print(res['summary'])


if __name__ == '__main__':
    main()
