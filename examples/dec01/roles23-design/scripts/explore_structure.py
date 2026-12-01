#!/usr/bin/env python3
"""EXPLORATORY (not registered): TCX20 structure facts the roles 2-3 front end depends on.

Reads only the ten spent round-2 syn-dev sources (r23lib.SPENT), plaintext frames, with one TCX20 probe
process.  Writes results/exploratory_structure.json.  Checks:

  A. last_core_bs (frame bit 8, the MSB of j0; hidden in roles 2-3) against the core of the previous frame,
     which a receiver reads from that frame's clear mode byte.
  B. Where each dec_prm field falls (masked byte j0..j4 or a clear byte), per TCX20 frame, from probe marks.
  C. Value distributions (prior entropy) of the header fields carried by j0..j2.
  D. Role eligibility census (truth-labelled): n_tcx, n_gate (TCX20 frames without ctx-HM), scored cycles
     against each candidate reference, same-role pairs; role 3 against the FOLLOWING role 0.
  E. Bit visibility: flip each bit of j0..j4 (one at a time, rest true) on a sample of role-3 TCX20 frames
     and record whether the integer spectrum x, the parsed header values, the ctx-HM flag or the strict
     exact gate change.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 explore_structure.py [--per-source-flip 60]
"""
import argparse
import time

import numpy as np

import r23lib as L


def entropy(counts):
    p = np.asarray(list(counts.values()), float)
    p = p[p > 0]/p.sum()
    return float(-(p*np.log2(p)).sum())


def field_bits(m, v, kind_spec):
    """Per-frame bit intervals [a, b) of the header fields, from probe marks (m) and vals (v)."""
    F = {}
    F['last_core_bs'] = (m[:, L.MI['after_coder_type']], m[:, L.MI['after_last_core_bs']])
    F['overlap'] = (m[:, L.MI['after_last_core_bs']], m[:, L.MI['after_overlap']])
    F['lsf'] = (m[:, L.MI['before_lpc']], m[:, L.MI['after_lpc']])
    F['gain'] = (m[:, L.MI['before_gain']], m[:, L.MI['after_gain']])
    F['nf'] = (m[:, L.MI['after_gain']], m[:, L.MI['after_nf']])
    a = m[:, L.MI['after_nf']]
    ltp_on = v[:, L.VI['ltp_on']] != 0
    F['ltp_flag'] = (a, a + 1)
    F['ltp_lag'] = (np.where(ltp_on, a + 1, a + 1), np.where(ltp_on, a + 10, a + 1))
    F['ltp_gain'] = (np.where(ltp_on, a + 10, a + 1), np.where(ltp_on, a + 12, a + 1))
    b = m[:, L.MI['before_ctx_hm']]
    c = m[:, L.MI['after_ctx_hm']]
    hm_read = c > b
    F['ctx_hm_flag'] = (b, np.where(hm_read, b + 1, b))
    F['ctx_hm_idx'] = (np.where(hm_read, b + 1, b), np.where(hm_read, c, b))
    F['igf'] = (c, m[:, L.MI['after_igf_data']])
    s = m[:, L.MI['ac_start']]
    F['tuple_count'] = (s, s + 9)
    F['ac_first_bytes'] = (s + 9, np.full(len(s), 112))      # AC bits up to the end of j4
    return F


def masked_share(a, b):
    """For each frame, bits of [a, b) (cut at bit 112, the end of j4) in each masked byte j0..j4 and in
    clear bytes."""
    a = np.asarray(a, np.int64)
    b = np.minimum(np.asarray(b, np.int64), 112)
    out = np.zeros((len(a), 6), np.int64)
    tot = np.maximum(b - a, 0)
    for j in range(5):
        lo, hi = 8 + 24*j, 16 + 24*j
        out[:, j] = np.maximum(np.minimum(b, hi) - np.maximum(a, lo), 0)
    out[:, 5] = tot - out[:, :5].sum(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-source-flip', type=int, default=60, help='role-3 TCX20 frames per source for E')
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(20261201)
    res = dict(label='EXPLORATORY: spent syn-dev sources only; not a registered measurement',
               inputs={}, A={}, B={}, C={}, D={}, E={})
    cnt = dict(A=dict(n=0, mismatch=0, by_prev={}), C={})
    Bacc, Dacc = {}, {r: [] for r in (1, 2, 3)}
    flips = []
    with L.TcxProbe() as tp:
        for name in L.SPENT:
            fr, inp = L.load_flat(name)
            res['inputs'].update(inp)
            core = L.core_class(fr[:, 0])
            tcx = core == 1
            idx = np.where(tcx)[0]
            R = tp.light(fr[idx], compact=1)
            spec = R['kind'] == 1
            m, v = R['marks'].astype(int), R['vals'].astype(int)
            # ---- A: last_core_bs vs previous frame core
            ok_prev = idx >= 1
            b8 = (fr[idx, 1] >> 7) & 1
            cnt['A']['vals_vs_bit8_disagree'] = cnt['A'].get('vals_vs_bit8_disagree', 0) + \
                int((b8[spec] != v[spec, L.VI['last_core_bs']]).sum())
            prev = core[np.maximum(idx - 1, 0)]
            pred = (prev != 0).astype(int)
            sel = ok_prev
            cnt['A']['n'] += int(sel.sum())
            cnt['A']['mismatch'] += int((b8[sel] != pred[sel]).sum())
            for pc in (0, 1, 3):
                s2 = sel & (prev == pc)
                d = cnt['A']['by_prev'].setdefault(str(pc), dict(n=0, bit8_1=0))
                d['n'] += int(s2.sum())
                d['bit8_1'] += int(b8[s2].sum())
            # ---- B: field positions (spectrum frames only)
            F = field_bits(m[spec], v[spec], spec)
            for f, (fa, fb) in F.items():
                ms = masked_share(fa, fb)
                acc = Bacc.setdefault(f, [])
                acc.append(ms)
            # ---- C: header value distributions (spectrum, non-transition frames)
            nt = spec & (v[:, L.VI['last_core_bs']] == 1)
            sn_pos = m[:, L.MI['before_lpc']]
            sn = L.bit_at(fr[idx], sn_pos)
            for key, arr in (('overlap_mode', v[nt, L.VI['overlap_mode']]), ('lsf_safety_net_bit', sn[nt]),
                             ('ltp_on', v[nt, L.VI['ltp_on']]), ('ltp_gain_idx', v[nt & (v[:, L.VI['ltp_on']] != 0),
                                                                                    L.VI['ltp_gain_idx']]),
                             ('ctx_hm_flag', v[nt, L.VI['ctx_hm_flag']]),
                             ('transition_frame', 1 - v[spec, L.VI['last_core_bs']])):
                d = cnt['C'].setdefault(key, {})
                for u, c in zip(*np.unique(arr, return_counts=True)):
                    d[str(int(u))] = d.get(str(int(u)), 0) + int(c)
            # ---- D: role census (per group)
            hdr = {}
            for k, i in enumerate(idx):
                hdr[int(i)] = (int(R['kind'][k]), int(v[k, L.VI['last_core_bs']]), int(v[k, L.VI['ctx_hm_flag']]))
            nG = len(fr)//60

            def nt_ok(f):          # non-transition TCX20 spectrum frame
                h = hdr.get(f)
                return h is not None and h[0] == 1 and h[1] == 1

            for g in range(nG):
                for r in (1, 2, 3):
                    fs = [60*g + 4*c + r for c in range(15)]
                    t = [f for f in fs if tcx[f]]
                    n_gate = sum(1 for f in t if hdr[f][0] == 1 and hdr[f][2] == 0)
                    n_self = sum(1 for c in range(14) if nt_ok(fs[c]) and nt_ok(fs[c + 1]))
                    refs = {}
                    if r == 1:
                        refs['r0_same_cycle'] = sum(1 for c in range(15) if nt_ok(fs[c]) and nt_ok(fs[c] - 1))
                    if r == 2:
                        refs['r1_prev_frame'] = sum(1 for c in range(15) if nt_ok(fs[c]) and nt_ok(fs[c] - 1))
                        refs['r3_next_frame'] = sum(1 for c in range(15) if nt_ok(fs[c]) and nt_ok(fs[c] + 1))
                        refs['r0_same_cycle'] = sum(1 for c in range(15) if nt_ok(fs[c]) and nt_ok(fs[c] - 2))
                    if r == 3:
                        refs['r0_next_c0_13'] = sum(1 for c in range(14) if nt_ok(fs[c]) and nt_ok(fs[c] + 1))
                        refs['r0_next_c14'] = int(g + 1 < nG and nt_ok(fs[14]) and nt_ok(fs[14] + 1))
                        refs['r0_same_cycle'] = sum(1 for c in range(15) if nt_ok(fs[c]) and nt_ok(fs[c] - 3))
                        refs['r2_prev_frame'] = sum(1 for c in range(15) if nt_ok(fs[c]) and nt_ok(fs[c] - 1))
                    n_trans = sum(1 for f in t if hdr[f][1] == 0)
                    Dacc[r].append(dict(src=name, g=g, n_tcx=len(t), n_gate=n_gate, n_self=n_self,
                                        n_trans=n_trans, **refs))
            # ---- E: bit visibility on a sample of role-3 TCX20 spectrum frames
            r3 = [k for k, i in enumerate(idx) if i % 4 == 3 and R['kind'][k] == 1]
            if r3:
                pick = rng.choice(r3, size=min(a.per_source_flip, len(r3)), replace=False)
                base_f = fr[idx[pick]]
                base = tp.light(base_f, compact=L.NL_FULL)
                gate0 = L.canonical(base, base_f)['ok']
                X = np.repeat(base_f[:, None], 40, 1)
                for j in range(5):
                    for bt in range(8):
                        X[:, 8*j + bt, 1 + 3*j] ^= np.uint8(0x80 >> bt)
                rc = tp.light(X.reshape(-1, 33), compact=L.NL_FULL).reshape(len(pick), 40)
                gate = L.canonical(rc, X)['ok']
                for n in range(len(pick)):
                    b0 = base[n]
                    for q in range(40):
                        r_ = rc[n, q]
                        x_same = bool(r_['kind'] == b0['kind'] and (r_['x'] == b0['x']).all())
                        vals_same = bool((r_['vals'] == b0['vals']).all() and (r_['marks'] == b0['marks']).all())
                        rec_same = x_same and vals_same and bool(r_['ac_start'] == b0['ac_start']) and \
                            bool(r_['ac_end'] == b0['ac_end']) and bool(r_['nz'] == b0['nz'])
                        flips.append((q // 8, q % 8, x_same, vals_same, rec_same,
                                      bool(r_['vals'][L.VI['ctx_hm_flag']] != b0['vals'][L.VI['ctx_hm_flag']]),
                                      bool(gate0[n]), bool(gate[n, q]), int(b0['vals'][L.VI['ctx_hm_flag']])))
            print('%-24s %6d TCX20 frames  %.0fs' % (name, len(idx), time.time() - t0), flush=True)
    # ---- summaries
    res['A'] = dict(cnt['A'], rule='bit8 == 0 iff previous frame is ACELP-family (clear mode byte)',
                    mismatch_rate=cnt['A']['mismatch']/max(cnt['A']['n'], 1))
    for f, accs in Bacc.items():
        M = np.concatenate(accs)
        res['B'][f] = dict(frames=len(M), mean_bits=dict(zip(['j0', 'j1', 'j2', 'j3', 'j4', 'clear'],
                                                               np.round(M.mean(0), 3).tolist())),
                           share_frames_any_masked=float((M[:, :5].sum(1) > 0).mean()),
                           share_frames_fully_clear=float(((M[:, :5].sum(1) == 0) & (M[:, 5] > 0)).mean()))
    res['C'] = {k: dict(counts=d, entropy_bits=entropy(d)) for k, d in cnt['C'].items()}
    for r, rows in Dacc.items():
        n = len(rows)
        nt = np.array([x['n_tcx'] for x in rows])
        ng = np.array([x['n_gate'] for x in rows])
        ns = np.array([x['n_self'] for x in rows])
        out = dict(roles=n, with_tcx=int((nt > 0).sum()), base_n_tcx4=int((nt >= 4).sum()),
                   n_gate_bins={'0-3': int((ng < 4).sum()), '4-7': int(((ng >= 4) & (ng <= 7)).sum()),
                                '8-10': int(((ng >= 8) & (ng <= 10)).sum()),
                                '11-13': int(((ng >= 11) & (ng <= 13)).sum()), '14-15': int((ng >= 14).sum())},
                   roles_with_transition_tcx=int(sum(1 for x in rows if x['n_trans'] > 0)))
        for key in [k for k in rows[0] if k.startswith('r')]:
            sc = np.array([x[key] for x in rows])
            out['eligible_ngate4_sc2_self1__' + key] = int(((ng >= 4) & (sc >= 2) & (ns >= 1)).sum())
            out['mean_scored_cycles_when_ngate4__' + key] = float(sc[ng >= 4].mean()) if (ng >= 4).any() else None
        if r == 3:
            sc = np.array([x['r0_next_c0_13'] + x['r0_next_c14'] for x in rows])
            out['eligible_ngate4_sc2_self1__r0_next_incl_c14'] = int(((ng >= 4) & (sc >= 2) & (ns >= 1)).sum())
        out['by_source_eligible_primary'] = {}
        prim = {1: 'r0_same_cycle', 2: 'r1_prev_frame', 3: 'r0_next_c0_13'}[r]
        for s in L.SPENT:
            rr = [x for x in rows if x['src'] == s]
            out['by_source_eligible_primary'][s] = [sum(1 for x in rr if x['n_gate'] >= 4 and x[prim] >= 2 and
                                                        x['n_self'] >= 1), len(rr)]
        res['D']['role%d' % r] = out
    tab = {}
    for j in range(5):
        for bt in range(8):
            rows = [f for f in flips if f[0] == j and f[1] == bt]
            n = len(rows)
            tab['j%d.b%d' % (j, bt)] = dict(
                n=n, x_changes=sum(1 for f in rows if not f[2])/n,
                header_only=sum(1 for f in rows if f[2] and not f[3])/n,
                invisible=sum(1 for f in rows if f[4])/n,
                ctx_hm_flag_changes=sum(1 for f in rows if f[5])/n,
                gate_rejects_flip=sum(1 for f in rows if f[6] and not f[7])/max(sum(1 for f in rows if f[6]), 1))
    per_j = {}
    for j in range(5):
        rows = [f for f in flips if f[0] == j]
        nfr = len(rows)//8
        per_j['j%d' % j] = dict(mean_x_visible_bits_per_frame=8*sum(1 for f in rows if not f[2])/len(rows),
                                mean_invisible_bits_per_frame=8*sum(1 for f in rows if f[4])/len(rows),
                                mean_header_only_bits_per_frame=8*sum(1 for f in rows if f[2] and not f[3])/len(rows),
                                frames=nfr)
    res['E'] = dict(frames=len(flips)//40, by_bit=tab, by_byte=per_j,
                    note='single-bit flips with every other bit true; bit b0 is the MSB of the byte '
                         '(j0.b0 = frame bit 8 = last_core_bs)')
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_structure.json')
    print('wrote', p, '%.0fs' % res['seconds'])


if __name__ == '__main__':
    main()
