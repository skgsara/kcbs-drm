"""Step 4: L0 oracle per hidden byte.  For each of the 27 hidden mask bytes (role 1 j5..10,
role 2 j0..10, role 3 j0..9), every other byte at the claimed key, all 256 values are decoded
on the role's 9 HQ frames (cycles 6..14; LIGHT + claimed stream context) and ranked by
  prev  (r-1 -> r same cycle; the handoff's statistic)
  next  (r -> r+1 same cycle; role 3: R3[c] -> R0[c+1] and R3[14] -> 43752490 R0[0])
  both  mean of prev and next
  self  same role, cycle c -> c+1 (not used by the handoff)
Rank = 1 + #values with a strictly larger statistic; ties = other values with exactly the same
value (most are values that leave every HQ pulse unchanged).  Ranks are given among all 256 and
among the flag-free values of work/handoff-check/byte_sweep.json (full 60-frame decode).
   python3 work/handoff-check/mdct/step4_l0_oracle.py
"""
import json

import numpy as np
from common import (Setup, ProbePool, PulseProbe, dump_json, role_candidates, decode_role, pair_stat, rank_desc, HC)

HIDDEN = [(1, j) for j in range(5, 11)] + [(2, j) for j in range(11)] + [(3, j) for j in range(10)]


def main():
    sweep = {(d['role'], d['j']): d for d in json.loads((HC/'byte_sweep.json').read_text())}
    rows = []
    with ProbePool(procs=2) as pool, PulseProbe() as pp:
        S = Setup(pp)
        for r, j in HIDDEN:
            idx = S.hq_frames(r)
            vals = np.arange(256, dtype=np.uint8)[:, None]
            cands = role_candidates(S, r, idx, vals, [j])
            P, ok, rec = decode_role(pool, S, idx, cands)
            Pbf = {int(f): P[:, i] for i, f in enumerate(idx)}
            st = {k: pair_stat(S, S.pairs(k, r), Pbf) for k in ('prev', 'next', 'self')}
            st['both'] = (st['prev'] + st['next'])/2
            claimed = int(S.M[r, j])
            same_pulses = np.all(P == P[claimed][None], axis=(1, 2))
            ff = np.zeros(256, bool)
            ff[sweep[(r, j)]['zero_flag_values']] = True
            assert ff[claimed]
            row = dict(role=r, j=j, payload_byte=3*j, claimed='%02x' % claimed,
                       n_same_hq_pulses=int(same_pulses.sum()), n_flag_free=int(ff.sum()),
                       n_pulses_invalid_any_frame=int((~ok).any(1).sum()))
            for k, v in st.items():
                others = np.delete(v, claimed)
                rk, ties = rank_desc(v[claimed], others)
                fo = np.delete(v[ff], np.where(np.where(ff)[0] == claimed)[0])
                rkf, tf = rank_desc(v[claimed], fo)
                best = int(np.argmax(v))
                row[k] = dict(value=round(float(v[claimed]), 5), rank256=rk, ties256=ties, rank_flagfree=rkf, ties_flagfree=tf,
                              best_value='%02x' % best, best=round(float(v[best]), 5),
                              gap_to_next_distinct=round(float(v[claimed] - np.max(v[v < v[claimed]])), 5)
                              if np.any(v < v[claimed]) else None,
                              median=round(float(np.median(v)), 5))
            rows.append(row)
            print('r%d j%-2d %s same=%3d ff=%3d | prev %3d(+%d) ff %3d | next %3d | both %3d | self %3d(+%d) ff %3d'
                  % (r, j, row['claimed'], row['n_same_hq_pulses'], row['n_flag_free'], row['prev']['rank256'],
                     row['prev']['ties256'], row['prev']['rank_flagfree'], row['next']['rank256'], row['both']['rank256'],
                     row['self']['rank256'], row['self']['ties256'], row['self']['rank_flagfree']), flush=True)
    summ = {}
    for k in ('prev', 'next', 'both', 'self'):
        rk = np.array([x[k]['rank256'] for x in rows])
        summ[k] = dict(rank1=int((rk == 1).sum()), rank_le3=int((rk <= 3).sum()), rank_le10=int((rk <= 10).sum()),
                       worst=int(rk.max()), median=float(np.median(rk)),
                       rank1_flagfree=int((np.array([x[k]['rank_flagfree'] for x in rows]) == 1).sum()))
    dump_json('step4.json', dict(rows=rows, summary=summ))
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
