"""VERIFIER COPY of scripts/layout_termination.py: independent seed 777, output to verify/. Unchanged otherwise."""
"""TCX20 kill test, steps 1 + 3a + 3b on genuine frames.

    python3 work/a3h/tcx20/scripts/layout_termination.py [--draws 4]

Data (all genuine TCX20 frames, mode byte 0xFC-0xFF):
  syn-dev music + speech encodes (work/phase1/streams/{eval,prior}, stock EVS_cod 13.2 kbps SWB);
  broadcast role-0 frames of the two DEV captures under CRC-supported text-side keys ks[0..10].
Outputs results/layout_termination.json:
  layout       bit positions of every dec_prm field and of the arithmetic-coded block;
  byte_regions for each masked byte j, the share of its 8 bits falling in each bitstream region;
  positive     canonical() pass counts on genuine frames (must be 100 %);
  negative     per-frame canonical() pass rate with random wrong late bytes (A: j6..j10 all random,
               B: one byte j in 4..10 random != truth, others true), by component and HM / no-HM;
  determined   nonzero lines whose magnitude is fixed by the known prefix at levels j = 4..8
               (bytes < j known, masked bytes >= j unknown), exact and MSB-only;
  validation   determined lines vs decodes with random completions of the unknown bytes.
Oracle: none for the counts (they use only the decoder and the KCBS byte layout); the negative
control uses the true frame (true earlier/later bytes) as its base - that is the measurement.
"""
import argparse, sys, time
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1]/"scripts"))
import numpy as np
from common import *  # noqa
VERIFY = _P(__file__).resolve().parent

REGIONS = ['mode', 'hdr', 'lpc', 'gain_nf', 'ltp', 'ctx_hm', 'igf', 'ac_ntup', 'ac_msb', 'signs', 'resq',
           'filler', 'lsb']


def region_map(r):
    """(n, 264) int8 region index per frame bit."""
    n = len(r)
    p = np.arange(264)[None, :]
    m = r['marks'].astype(np.int32)
    reg = np.full((n, 264), -1, np.int8)

    def put(lo, hi, k):
        sel = (p >= np.asarray(lo)[:, None]) & (p < np.asarray(hi)[:, None])
        reg[sel] = k
    put(np.zeros(n, int), m[:, 0], 0)                         # mode byte signalling + TCX flag (decision matrix)
    put(m[:, 0], m[:, 4], 1)                                  # coder type, last_core_bs, overlap
    put(m[:, 4], m[:, 5], 2)                                  # LSF (MSVQ-MA)
    put(m[:, 6], m[:, 8], 3)                                  # gain 7 + noise fill 3
    put(m[:, 8], m[:, 9], 4)                                  # LTP
    put(m[:, 11], m[:, 12], 5)                                # ctx-HM flag + index
    put(m[:, 12], m[:, 14], 6)                                # IGF levels + whitening/flattening
    s = r['ac_start'].astype(np.int32)
    put(s, s + r['ac_ntup_bits'], 7)
    put(s + r['ac_ntup_bits'], r['ac_end'], 8)
    put(r['signs_start'], r['signs_end'], 9)
    lsb_lo = r['lsb_next'].astype(np.int32) + 1
    rq = np.maximum(r['resq_bits'], 0).astype(np.int32)
    put(lsb_lo - rq, lsb_lo, 10)
    put(r['signs_end'], lsb_lo - rq, 11)
    put(lsb_lo, s + r['ac_nbits'], 12)
    return reg


def pct(v, q=(0, 5, 50, 95, 100)):
    v = np.asarray(v)
    return {str(k): float(np.percentile(v, k)) for k in q} if len(v) else {}


def neg_control(tp, F, rng, mode, j=None, draws=4):
    """Per-frame canonical pass rate with random wrong late bytes."""
    n = len(F)
    X = np.repeat(F[None], draws, 0).copy()           # (draws, n, 33)
    if mode == 'A':
        for jj in range(6, 11):
            X[..., 1 + 3*jj] = rng.integers(0, 256, X.shape[:2])
    else:
        t = F[:, 1 + 3*j][None].astype(int)
        X[..., 1 + 3*j] = (t + rng.integers(1, 256, X.shape[:2])) % 256   # wrong value, uniform over 255
    rec = tp.light(X.reshape(-1, 33), compact=1)
    c = canonical(rec, X.reshape(-1, 33))
    c2 = canonical(rec, X.reshape(-1, 33), strict=False)
    return ({k: v.reshape(draws, n) for k, v in c.items()}, {k: v.reshape(draws, n) for k, v in c2.items()},
            rec.reshape(draws, n))


def summarise_neg(c, hm_true, src):
    out = {}
    for sname in ['all'] + sorted(set(src)):
        s = np.ones(len(src), bool) if sname == 'all' else (src == sname)
        d = {}
        for part, m in [('all', s), ('hm', s & hm_true), ('no_hm', s & ~hm_true)]:
            if not m.any():
                continue
            ok = c['ok'][:, m]
            d[part] = dict(frames=int(m.sum()), trials=int(ok.size), pass_rate=round(float(ok.mean()), 4),
                           bits_per_frame=round(float(-np.log2(max(ok.mean(), 1e-9))), 3),
                           fail_kind_or_ber=round(float((~c['kind_ok'][:, m]).mean()), 4),
                           fail_term=round(float((c['kind_ok'][:, m] & ~c['term'][:, m]).mean()), 4),
                           fail_lastnz=round(float((c['kind_ok'][:, m] & ~c['lastnz'][:, m]).mean()), 4),
                           fail_noovf=round(float((c['kind_ok'][:, m] & ~c['noovf'][:, m]).mean()), 4),
                           fail_fill=round(float((c['kind_ok'][:, m] & ~c['fill'][:, m]).mean()), 4),
                           pass_term_only=round(float((c['kind_ok'][:, m] & c['term'][:, m]).mean()), 4))
        out[sname] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--draws', type=int, default=4)
    ap.add_argument('--val-frames', type=int, default=3000)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(777)  # verifier: independent seed
    frames, src, inputs = [], [], {}
    for pool, name in sources('all'):
        fr, path = load_source(pool, name)
        m = is_tcx20(fr)
        inputs[str(path.relative_to(ROOT))] = sha256(path)
        frames.append(fr[m]); src += [('music' if (pool, name) in sources('music') else 'speech')]*int(m.sum())
    G, binputs = dev_groups()
    inputs.update(binputs)
    for cap, rows in G.items():
        f, _ = role0_frames(rows)
        m = is_tcx20(f)
        frames.append(f[m]); src += ['broadcast:' + cap]*int(m.sum())
    F = np.concatenate(frames)
    src = np.array(src)
    out = dict(inputs_sha256=inputs, probe_sha256=sha256(OUT/'probe/tcx_probe'),
               frames={s: int((src == s).sum()) for s in sorted(set(src))})
    print(out['frames'], flush=True)

    with TcxPool(2) as tp:
        R = tp.light(F, compact=800)
        # ---------------- positive control ----------------
        c = canonical(R, F)
        hm = c['hm']
        out['positive'] = {s: dict(frames=int((src == s).sum()), ok=int(c['ok'][src == s].sum()),
                                   term=int(c['term'][src == s].sum()), lastnz=int(c['lastnz'][src == s].sum()),
                                   noovf=int(c['noovf'][src == s].sum()), fill=int(c['fill'][src == s].sum()),
                                   hm=int(hm[src == s].sum()), overflow=int(c['ovf'][src == s].sum()),
                                   filler_frames=int((c['filler'][src == s] > 0).sum()))
                           for s in sorted(set(src))}
        c2 = canonical(R, F, strict=False)
        out['positive']['all'] = dict(frames=len(F), ok=int(c['ok'].sum()), ok_near_exact=int(c2['ok'].sum()))
        for s_ in sorted(set(src)):
            out['positive'][s_]['ok_near_exact'] = int(c2['ok'][src == s_].sum())
        # failing broadcast frames by group (wrong text-side keys show up as whole-group failures)
        bad = ~c['ok']
        cnt_all = np.concatenate([role0_frames(rows)[1][is_tcx20(role0_frames(rows)[0])] for rows in G.values()])
        bsel = np.char.startswith(src, 'broadcast')
        cn = np.full(len(F), -1, np.int64); cn[bsel] = cnt_all
        fg = {}
        for g_ in sorted(set(cn[bad & bsel].tolist())):
            m_ = cn == g_
            fg[str(g_)] = dict(tcx20_frames=int(m_.sum()), failing=int((bad & m_).sum()))
        out['positive']['broadcast_failing_groups'] = fg
        out['positive']['broadcast_groups_total'] = int(len(set(cn[bsel].tolist())))
        print('positive', out['positive']['all'], round(time.time() - t0, 1), flush=True)
        # all later statistics use only genuine frames that pass the strict gate: the broadcast
        # failures are whole-group failures from wrong text-side keys (positive.broadcast_failing_groups)
        keep = c['ok']
        out['excluded_from_statistics'] = {s_: int(((src == s_) & ~keep).sum()) for s_ in sorted(set(src))}
        F, R, src = F[keep], R[keep], src[keep]
        c = canonical(R, F)
        hm = c['hm']
        # ---------------- layout ----------------
        lay = {}
        for i, nm in enumerate(MARKS):
            lay['mark_' + nm] = pct(R['marks'][:, i][R['marks'][:, i] >= 0])
        for i, nm in enumerate(VALS):
            v = R['vals'][:, i]
            u, cnt = np.unique(v, return_counts=True)
            lay['val_' + nm] = dict(zip(map(str, u.tolist()), cnt.tolist())) if len(u) <= 12 else pct(v)
        for fld in ['ac_start', 'ac_nbits', 'ac_lastnz', 'ac_end', 'signs_start', 'signs_end', 'n_signs',
                    'lsb_next', 'n_lsbs', 'resq_bits', 'nz']:
            lay[fld] = pct(R[fld])
        lay['ac_block_end'] = pct(R['ac_start'].astype(int) + R['ac_nbits'])
        lay['ctx_hm_frames'] = int((R['ac_hm'] != 0).sum())
        lay['transition_frames_last_core_acelp'] = int((R['vals'][:, 1] == 0).sum())
        out['layout'] = lay
        reg = region_map(R)
        br = {}
        for j in range(11):
            bits = reg[:, 8 + 24*j: 16 + 24*j]
            br['j%d' % j] = dict(frame_bits='%d-%d' % (8 + 24*j, 15 + 24*j),
                                 **{REGIONS[k]: round(float((bits == k).mean()), 4) for k in range(len(REGIONS))
                                    if (bits == k).any()},
                                 unassigned=round(float((bits < 0).mean()), 4))
        bits = reg[:, 256:264]
        br['p31_clear'] = dict(frame_bits='256-263', **{REGIONS[k]: round(float((bits == k).mean()), 4)
                                                        for k in range(len(REGIONS)) if (bits == k).any()})
        out['byte_regions'] = br
        # ---------------- negative controls ----------------
        neg = {}
        cA, cA2, _ = neg_control(tp, F, rng, 'A', draws=a.draws)
        neg['A_random_j6_to_j10'] = dict(strict=summarise_neg(cA, hm, src), near_exact=summarise_neg(cA2, hm, src))
        print('neg A', neg['A_random_j6_to_j10']['strict']['all'], flush=True)
        for j in range(4, 11):
            cB, cB2, _ = neg_control(tp, F, rng, 'B', j=j, draws=max(2, a.draws//2))
            neg['B_single_j%d' % j] = dict(strict=summarise_neg(cB, hm, src), near_exact=summarise_neg(cB2, hm, src))
            print('neg B j%d' % j, neg['B_single_j%d' % j]['strict']['all']['all'], round(time.time() - t0, 1), flush=True)
        out['negative'] = neg
        # ---------------- determined lines (3b) ----------------
        x = np.abs(R['x'].astype(np.int32))
        nzl = x > 0
        det = {}
        for s in ['all', 'music', 'speech', 'broadcast']:
            m = np.ones(len(F), bool) if s == 'all' else np.char.startswith(src, s)
            if not m.any():
                continue
            d = dict(frames=int(m.sum()), nonzero_lines=pct(nzl[m].sum(1)))
            for j in range(4, 10):
                for nm, ap_, r3 in [('exact', False, False), ('msb', True, False), ('exact_role3', False, True)]:
                    k = (determined(R[m], j, role3=r3, approx=ap_) & nzl[m]).sum(1)
                    d['j%d_%s' % (j, nm)] = dict(mean=round(float(k.mean()), 2), **pct(k),
                                                 zero_frames=int((k == 0).sum()))
                if j <= 8:
                    k0 = (determined(R[m], j) & nzl[m]).sum(1)
                    k1 = (determined(R[m], j + 1) & nzl[m]).sum(1)
                    d['new_by_j%d_exact' % j] = dict(mean=round(float((k1 - k0).mean()), 2), **pct(k1 - k0),
                                                     zero_frames=int(((k1 - k0) == 0).sum()))
                    k0 = (determined(R[m], j, approx=True) & nzl[m]).sum(1)
                    k1 = (determined(R[m], j + 1, approx=True) & nzl[m]).sum(1)
                    d['new_by_j%d_msb' % j] = dict(mean=round(float((k1 - k0).mean()), 2), **pct(k1 - k0),
                                                   zero_frames=int(((k1 - k0) == 0).sum()))
            det[s] = d
        out['determined'] = det
        # share of nonzero-line energy (sum |x|^2) that is determined, music
        # ---------------- validation of the dependency masks ----------------
        sel = rng.choice(len(F), size=min(a.val_frames, len(F)), replace=False)
        V = F[sel]
        RV = R[sel]
        val = {}
        for j in range(4, 10):
            X = np.repeat(V[None], 4, 0).copy()
            for jj in range(j, 11):
                X[..., 1 + 3*jj] = rng.integers(0, 256, X.shape[:2])
            RX = tp.light(X.reshape(-1, 33), compact=800).reshape(4, len(V))
            dm = determined(RV, j)
            am = determined(RV, j, approx=True)
            xt = np.abs(RV['x'].astype(np.int32))
            okk = RX['kind'] == 1
            ok2 = RX['kind'] == 2                  # AC exit on BER caused by the random completion
            viol_e = ((np.abs(RX['x'].astype(np.int32)) != xt[None]) & dm[None] & okk[..., None]).any(-1)
            viol_a = ((RX['xa2'] != RV['xa2'][None]) & am[None] & ~dm[None] & okk[..., None]).any(-1)
            viol_b = ((np.abs(RX['x'].astype(np.int32)) != xt[None]) & dm[None] & ok2[..., None]).any(-1)
            val['j%d' % j] = dict(trials=int(okk.size), decodable=int(okk.sum()), ber_exits=int(ok2.sum()),
                                  exact_violations_in_ber_exits=int(viol_b.sum()),
                                  exact_violations=int(viol_e.sum()), msb_violations=int(viol_a.sum()),
                                  det_lines_checked=int((dm[None] & okk[..., None]).sum()))
        out['validation'] = val
        print('validation', val, flush=True)
    out['seconds'] = round(time.time() - t0, 1)
    jdump(out, VERIFY/'rerun_layout_termination.json')
    print('done', out['seconds'])


if __name__ == '__main__':
    main()
