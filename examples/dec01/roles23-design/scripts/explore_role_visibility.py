#!/usr/bin/env python3
"""EXPLORATORY (not registered): ROLE-level visibility of the shared mask bits j0..j4 of role 3.

Added after the design review (finding 1, blocker).  The mask byte is shared by all 15 frames of a role, so a
mask bit is invisible to the gate and to spectral continuity only if it is invisible on EVERY TCX20 frame of
the role.  explore_structure.py section E measures single flips per FRAME; this script flips one mask bit on
all of a role's TCX20 frames at once (every other byte true) and records, per role:
  absx_any   |x| (or the decode kind) changes on at least one frame          -> the bit is in V for this role
  gate_any   the strict gate rejects at least one frame that passed with the true bytes
  hdr_any    a parsed header value or mark changes on at least one frame
  inv_all    nothing in the parse changes on any frame (header, marks, AC start/end, nz, x)
plus the role's frame census (LTP-off frames, ctx-HM frames with LTP on, 2-bit overlap frames, transition
frames, mixed roles) and the ALDO vote for j0 b1.  It also tabulates the option-B set-size factors per role.

Population: role-3 roles of the ten spent round-2 sources (r23lib.SPENT) with >= 4 TCX20 frames, all of them
decoding to a spectrum (kind 1) with the true bytes (the reviewer's rv_check2.py population).  One probe
process.  Writes results/exploratory_role_visibility.json.

Usage: PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 explore_role_visibility.py
"""
import time

import numpy as np

import r23lib as L


def main():
    t0 = time.time()
    res = dict(label='EXPLORATORY: spent syn-dev sources only; role-level visibility census; not a registered '
                     'measurement', inputs={}, roles=[])
    dropped = dict(fewer_than_4_tcx=0, non_spectrum_frame=0)
    with L.TcxProbe() as tp:
        for name in L.SPENT:
            fr, inp = L.load_flat(name)
            res['inputs'].update(inp)
            tcx = L.core_class(fr[:, 0]) == 1
            for g in range(len(fr)//60):
                fs = [f for f in range(60*g + 3, 60*g + 60, 4) if tcx[f]]
                if len(fs) < 4:
                    dropped['fewer_than_4_tcx'] += 1
                    continue
                base_f = fr[fs]
                b = tp.light(base_f, compact=L.NL_FULL)
                if not (b['kind'] == 1).all():
                    dropped['non_spectrum_frame'] += 1
                    continue
                v, m = b['vals'].astype(int), b['marks'].astype(int)
                ok0 = L.canonical(b, base_f)['ok']
                ltp = v[:, L.VI['ltp_on']] != 0
                hm = v[:, L.VI['ctx_hm_flag']] != 0
                ov2 = (m[:, L.MI['after_overlap']] - m[:, L.MI['after_last_core_bs']]) == 2
                trans = v[:, L.VI['last_core_bs']] == 0
                b1 = (base_f[:, 1] >> 6) & 1                       # plaintext frame bit 9 (first overlap bit)
                X = np.repeat(base_f[None], 40, 0)
                for j in range(5):
                    for bt in range(8):
                        X[8*j + bt, :, 1 + 3*j] ^= np.uint8(0x80 >> bt)
                rc = tp.light(X.reshape(-1, 33), compact=L.NL_FULL).reshape(40, len(fs))
                ok = L.canonical(rc, X)['ok']
                absx, gate, hdr, inv = [], [], [], []
                for q in range(40):
                    r_ = rc[q]
                    ch_x = (r_['kind'] != b['kind']) | (np.abs(r_['x']) != np.abs(b['x'])).any(-1)
                    ch_h = (r_['vals'] != b['vals']).any(-1) | (r_['marks'] != b['marks']).any(-1)
                    ch_any = ch_x | ch_h | (r_['x'] != b['x']).any(-1) | (r_['ac_start'] != b['ac_start']) | \
                        (r_['ac_end'] != b['ac_end']) | (r_['nz'] != b['nz'])
                    absx.append(int(ch_x.any()))
                    gate.append(int((ok0 & ~ok[q]).any()))
                    hdr.append(int(ch_h.any()))
                    inv.append(int(not ch_any.any()))
                res['roles'].append(dict(
                    src=name, g=g, n_tcx=len(fs), mixed=int(len(fs) < 15), n_ltp_off=int((~ltp).sum()),
                    n_hm_ltp_on=int((hm & ltp).sum()), n_hm=int(hm.sum()), n_gate=int((~hm).sum()),
                    n_ov2=int(ov2.sum()), n_trans=int(trans.sum()), truth_gate_all=int(ok0.all()),
                    b1_vote=('ok' if (b1 == 0).sum() > (b1 == 1).sum() else
                             'tie' if (b1 == 0).sum() == (b1 == 1).sum() else 'wrong'),
                    absx=absx, gate=gate, hdr=hdr, inv=inv))
            print('%-24s roles so far %4d  %.0fs' % (name, len(res['roles']), time.time() - t0), flush=True)
            res['seconds'] = time.time() - t0
            L.jdump(res, 'exploratory_role_visibility.json')              # incremental, atomic
    R = res['roles']
    n = len(R)
    A = {k: np.array([r[k] for r in R]) for k in ('absx', 'gate', 'hdr', 'inv')}
    by_bit = {}
    for j in range(5):
        for bt in range(8):
            q = 8*j + bt
            by_bit['j%d.b%d' % (j, bt)] = dict(roles_absx_changes=int(A['absx'][:, q].sum()),
                                               roles_gate_rejects=int(A['gate'][:, q].sum()),
                                               roles_header_changes=int(A['hdr'][:, q].sum()),
                                               roles_invisible_all_frames=int(A['inv'][:, q].sum()),
                                               roles_header_only=int(((A['hdr'][:, q] == 1) &
                                                                      (A['absx'][:, q] == 0)).sum()))
    never_vis = [k for k, d in by_bit.items() if d['roles_absx_changes'] == 0 and d['roles_gate_rejects'] == 0]
    vis_per_role = A['absx'].sum(1)
    lo_ltp = np.array([r['n_ltp_off'] > 0 for r in R])
    hm_ltp = np.array([r['n_hm_ltp_on'] > 0 for r in R])
    j2low_vis = A['absx'][:, 16:23].any(1)
    j3_vis = A['absx'][:, 24:32].any(1)
    j4_vis = A['absx'][:, 32:40].any(1)
    b7_vis = A['absx'][:, 23] == 1
    # option-B set size per role (V-prefixes): j0 b0 by rule, b1 by ALDO vote, j2 b7 in {0,1},
    # j2 b0-b6 top-2 lag x top-2 gain = 4 when any of them is role-visible (else 1, handled as I),
    # j3 top-2, j4 top-k4
    ltp_factor = np.where(j2low_vis, 4, 1)
    setsize = {('k4_%d' % k4): dict(zip(*[x.tolist() for x in np.unique(2*ltp_factor*2*k4, return_counts=True)]))
               for k4 in (4, 8, 16)}
    res['summary'] = dict(
        roles=n, dropped=dropped,
        by_bit=by_bit,
        bits_never_visible_in_any_role=never_vis,
        n_bits_never_visible=len(never_vis),
        role_visible_bits_per_role=dict(mean=float(vis_per_role.mean()), min=int(vis_per_role.min()),
                                        max=int(vis_per_role.max())),
        j2_b0_b6_role_visible=int(j2low_vis.sum()), j2_b7_role_visible=int(b7_vis.sum()),
        j3_role_visible=int(j3_vis.sum()), j4_role_visible=int(j4_vis.sum()),
        roles_with_ltp_off_frame=int(lo_ltp.sum()), roles_with_hm_and_ltp_on_frame=int(hm_ltp.sum()),
        roles_with_neither=int((~lo_ltp & ~hm_ltp).sum()),
        j2_low_visible_by_frame_types={
            'ltp_off_frame_present': int((j2low_vis & lo_ltp).sum()),
            'only_hm_ltp_on_frames': int((j2low_vis & ~lo_ltp & hm_ltp).sum()),
            'neither': int((j2low_vis & ~lo_ltp & ~hm_ltp).sum())},
        roles_with_2bit_overlap_frame=int(sum(1 for r in R if r['n_ov2'] > 0)),
        roles_with_transition_frame=int(sum(1 for r in R if r['n_trans'] > 0)),
        mixed_roles=int(sum(1 for r in R if r['mixed'])),
        truth_passes_gate_all_frames=int(sum(r['truth_gate_all'] for r in R)),
        b1_aldo_vote={k: int(sum(1 for r in R if r['b1_vote'] == k)) for k in ('ok', 'tie', 'wrong')},
        option_B_set_size_counts=setsize,
        note='j0.b0 = frame bit 8 (MSB of j0). A bit is role-visible when |x| or the decode kind changes on at '
             'least one of the role\'s TCX20 frames with that shared mask bit flipped and every other byte true.')
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_role_visibility.json')
    print('wrote', p, '%.0fs' % res['seconds'])
    s = res['summary']
    print('roles', n, 'never visible:', never_vis)
    for j in range(5):
        print('j%d absx' % j, [by_bit['j%d.b%d' % (j, bt)]['roles_absx_changes'] for bt in range(8)],
              'gate', [by_bit['j%d.b%d' % (j, bt)]['roles_gate_rejects'] for bt in range(8)])
    print({k: v for k, v in s.items() if k not in ('by_bit',)})


if __name__ == '__main__':
    main()
