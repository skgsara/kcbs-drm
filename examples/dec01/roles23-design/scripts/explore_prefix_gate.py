#!/usr/bin/env python3
"""EXPLORATORY (not registered): does the role-1 machinery (beam over j5..j7, exhaustive (j8, j9) under the
strict exact gate, classes scored by cross-role X and same-role S) reject WRONG j0..j4 prefixes for role 3?

A handful of role-3 cases from the ten spent round-2 sources.  Each case draws a random true mask m0..m9 for
role 3 (j10 is clear on air) and builds the ciphertext.  Prefix hypotheses for j0..j4 (mask values):
  T      true m0..m4
  Tinv   true role-visible bits, wrong role-invisible bits: j0 bits 2..7 and all of j1 randomised (14 bits).
         Decoded only, to check that the integer spectrum and gate outcome are identical to T on every frame
  W4a/b  j4 replaced by a random wrong value
  W3     j3 replaced by a random wrong value
  W2     j2 bit 7 flipped (the ctx-HM flag position on LTP-on frames)
  W0     j0 bit 1 flipped (the first overlap-code bit)
  WL     j2 bit 4 flipped: adjacent TCX-LTP lag index on LTP-on frames         } added after the design review:
  WG     j2 bit 6 flipped: the other LTP gain index on the same side of the     } near-equivalent wrong V, which
         ctx-HM threshold 0.46 (gain = (idx+1)*0.15625; {0,1} below, {2,3} above)  can be spectrum-identical
For each hypothesis (except Tinv): width-5 det beam over j5 -> j7 against the FOLLOWING role 0 (c = 0..13),
then all 65,536 (j8, j9) through the strict gate on every role-3 TCX20 frame (frames without ctx-HM under that
hypothesis first), then evidence classes (identical |x| on all lines of the used frames, plus the
determined-line pattern), X against the following role 0 and S over same-role pairs.

Selection (design.md section 6.3, as revised after the design review):
  - classes of ALL hypotheses are merged on the class key (identical |x|*D and D), so spectrum-identical V
    collapse into one merged class;
  - select by the largest X over merged classes; accept iff same-role S agrees (v2);
  - commit rule: a j0..j4 bit is committed only if every member of the selected merged class(es) has the same
    value AND the bit is role-visible under the selected hypothesis (flipping it on all of the role's TCX20
    frames changes |x| or the decode kind on at least one frame); a j5..j8 byte is committed when every member
    agrees on it; j9 bits when every member agrees and no other gate-surviving class shares the selected j5..j8
    (v2's uncontested rule).  Everything else is flagged unresolved;
  - outcome: wrong if any committed bit differs from the truth; exact if not wrong and every role-visible
    j0..j4 bit and j5..j8 are committed; partial otherwise; abstain if not accepted; empty if there is no class.
  Controls on the same stored pools: P = truth prefix (hypothesis T) removed; N = the merged class holding the
  true j0..j9 removed.  In P and N an outcome is a wrong commit iff a committed bit differs from the truth.
  Round-2 note (docstring only; the code and its committed result are unchanged): design.md now specifies, for
  a registration, (a) the truth class found on the role-visible V bits plus j5..j9, not on all ten bytes as
  select() does here (that works here only because hypothesis T carries the true I), and (b) ANY accept in N
  counted as a wrong commit.  On the four cases of results/exploratory_prefix_gate.json both rules give the same
  outcomes: N never accepted, and among the pooled hypotheses only T and a spectrum-identical WG (no survivor)
  carry the true visible V.
The pre-review pooled selection (per-hypothesis classes, no V commit rule) is kept as 'pooled' for comparison.
Also: random-suffix gate pass rates per hypothesis (2,000 draws), i.e. how often a prefix survives the gate
jointly with WRONG later bytes.  det_score treats role 3's j10 as known (review nit; r23lib.det_score).

Usage: PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 explore_prefix_gate.py [--cases 4] [--max-seconds 540]
(--max-seconds is checked before every hypothesis, so one run stays under about 10 minutes.)
"""
import argparse
import time
import zlib

import numpy as np

import r23lib as L

K = 5


class Role3:
    def __init__(self, tp, grp, tcx, ntok_r0, seed):
        self.tp = tp
        self.rng = np.random.default_rng(seed)
        self.m = self.rng.integers(0, 256, 10).astype(np.uint8)           # true mask j0..j9 (j10 clear)
        r3 = grp[3::4]
        self.plain = r3.copy()
        cf = r3.copy()
        for j in range(10):
            cf[:, 1 + 3*j] ^= self.m[j]
        self.cf = cf
        self.tcx = np.array([tcx[4*c + 3] for c in range(15)])
        self.grp = grp
        self.ntok_r0 = ntok_r0                                           # role-0 frames fully known

    def frames(self, cyc, pre, suf=None):
        """cyc: cycles; pre: 5 mask values j0..j4; suf: dict j -> mask value for j >= 5 (others stay 0)."""
        f = self.cf[cyc].copy()
        for j, v in enumerate(pre):
            f[:, 1 + 3*j] ^= np.uint8(v)
        for j, v in (suf or {}).items():
            f[:, 1 + 3*j] ^= np.uint8(v)
        return f

    def setup(self, pre):
        """Hypothesis-dependent structure: non-transition flags, ctx-HM flags, scored cycles, gate order."""
        tc = np.where(self.tcx)[0]
        h = self.tp.light(self.frames(tc, pre), compact=1)
        lcb = h['vals'][:, L.VI['last_core_bs']]
        hm = h['vals'][:, L.VI['ctx_hm_flag']] != 0
        nt = np.zeros(15, bool)
        nt[tc] = lcb == 1
        sc = np.array([c for c in range(14) if nt[c] and self.ntok_r0[c + 1]], int)
        selfp = np.array([c for c in range(14) if nt[c] and nt[c + 1]], int)
        used = sorted(set(sc.tolist()) | set(selfp.tolist()) | set((selfp + 1).tolist()))
        pos = {c: i for i, c in enumerate(used)}
        ref = self.tp.light(self.grp[4*(sc + 1)], compact=L.NC)
        return dict(sc=sc, selfp=selfp, used=np.array(used, int), sc_idx=np.array([pos[c] for c in sc], int),
                    pairs=[(pos[c], pos[c + 1]) for c in selfp], gate=tc[np.argsort(hm, kind='stable')],
                    n_gate=int((~hm).sum()), n_hm=int(hm.sum()), ref=np.abs(ref['x'].astype(np.float64)))

    def beam(self, pre, st):
        beams = [()]
        for j in (5, 6, 7):
            cand = []
            for p in beams:
                base = self.frames(st['sc'], pre, {5 + i: v for i, v in enumerate(p)})
                X = np.repeat(base[None], 256, 0)
                X[:, :, 1 + 3*j] ^= np.arange(256, dtype=np.uint8)[:, None]
                rc = self.tp.light(X.reshape(-1, 33), compact=L.NC).reshape(256, len(base))
                s = L.det_score(rc, st['ref'], j, role3=True)
                for v in np.argsort(-s, kind='stable')[:K]:
                    cand.append((float(s[v]), p + (int(v),)))
            cand.sort(key=lambda t: -t[0])
            beams = [p for _, p in cand[:K]]
        return beams

    def enumerate(self, pre, prefix, st):
        alive = np.arange(65536)
        curve = []
        base = self.frames(st['gate'], pre, {5 + i: v for i, v in enumerate(prefix)})
        for k in range(len(base)):
            fr = np.broadcast_to(base[k], (len(alive), 33)).copy()
            fr[:, 1 + 24] ^= (alive >> 8).astype(np.uint8)
            fr[:, 1 + 27] ^= (alive & 255).astype(np.uint8)
            rec = self.tp.light(fr, compact=1)
            alive = alive[L.canonical(rec, fr)['ok']]
            curve.append(int(len(alive)))
            if not len(alive):
                break
        return alive, curve

    def classes(self, pre, cands, st, label, truth_suffix):
        if not len(cands):
            return []
        n, U = len(cands), len(st['used'])
        X = np.repeat(self.frames(st['used'], pre)[None], n, 0)
        for i, j in enumerate(range(5, 10)):
            X[:, :, 1 + 3*j] ^= cands[:, i, None].astype(np.uint8)
        rc = self.tp.light(X.reshape(-1, 33), compact=L.NC).reshape(n, U)
        xa = np.abs(rc['x'].astype(np.float64))
        D = L.determined(rc, 10, role3=True)
        Xs = L.cosine(L.smooth3((xa*D)[:, st['sc_idx']]), L.smooth3(st['ref'][None]*D[:, st['sc_idx']])).mean(1)
        if st['pairs']:
            Ss = np.mean([L.cosine(L.smooth3(xa[:, i]*(D[:, i] & D[:, i2])), L.smooth3(xa[:, i2]*(D[:, i] & D[:, i2])))
                          for i, i2 in st['pairs']], 0)
        else:
            Ss = np.full(n, np.nan)
        keys = {}
        q = (xa*D).astype(np.int16)
        for i in range(n):
            keys.setdefault(q[i].tobytes() + np.packbits(D[i]).tobytes(), []).append(i)
        out = []
        for key, idx in keys.items():
            mem = cands[idx]
            out.append(dict(hyp=label, X=float(Xs[idx[0]]), S=float(Ss[idx[0]]), n=len(idx),
                            has_truth=bool(truth_suffix is not None and
                                           any(tuple(int(u) for u in r) == truth_suffix for r in mem)),
                            v58=sorted(set(tuple(int(u) for u in r[:4]) for r in mem))[:4],
                            key=key, members=np.concatenate([np.tile(np.array(pre, int), (len(idx), 1)),
                                                             mem.astype(int)], 1)))
        return out

    def role_visible(self, full):
        """Role-level visibility of the 40 bits of j0..j4 under a full hypothesis (10 mask values): flip each
        bit on all of the role's TCX20 frames; visible iff |x| or the decode kind changes on >= 1 frame.
        Receiver-computable: it uses only the hypothesis and the ciphertext."""
        tc = np.where(self.tcx)[0]
        base = self.frames(tc, [int(v) for v in full[:5]], {j: int(full[j]) for j in range(5, 10)})
        b = self.tp.light(base, compact=L.NL_FULL)
        X = np.repeat(base[None], 40, 0)
        for j in range(5):
            for bt in range(8):
                X[8*j + bt, :, 1 + 3*j] ^= np.uint8(0x80 >> bt)
        rc = self.tp.light(X.reshape(-1, 33), compact=L.NL_FULL).reshape(40, len(tc))
        return ((rc['kind'] != b['kind'][None]) | (np.abs(rc['x']) != np.abs(b['x'])[None]).any(-1)).any(1)

    def random_suffix_pass(self, pre, st, n=2000):
        V = self.rng.integers(0, 256, (n, 5)).astype(np.uint8)
        g = st['gate']
        X = np.repeat(self.frames(g, pre)[None], n, 0)
        for i, j in enumerate(range(5, 10)):
            X[:, :, 1 + 3*j] ^= V[:, i, None]
        rec = self.tp.light(X.reshape(-1, 33), compact=1).reshape(n, len(g))
        ok = L.canonical(rec, X.reshape(-1, 33).reshape(n, len(g), 33))['ok']
        hm = np.zeros(len(g), bool)
        hm[st['n_gate']:] = True
        return dict(per_frame_nohm=float(ok[:, ~hm].mean()) if (~hm).any() else None,
                    per_frame_hm=float(ok[:, hm].mean()) if hm.any() else None,
                    joint_all_frames=float(ok.all(1).mean()),
                    joint_first4_nohm=float(ok[:, :4].all(1).mean()) if st['n_gate'] >= 4 else None)


def select(case, pooled, truth, drop_hyps=(), drop_truth_class=False):
    """Merged-class selection and commit rule (see the module docstring).  truth: 10 true mask values."""
    merged = {}
    for c in pooled:
        if c['hyp'] in drop_hyps:
            continue
        d = merged.setdefault(c['key'], dict(X=c['X'], S=c['S'], members=[], hyps=set()))
        d['members'].append(c['members'])
        d['hyps'].add(c['hyp'])
    M = []
    for d in merged.values():
        d['members'] = np.concatenate(d['members'])
        d['has_truth'] = bool((d['members'] == truth[None]).all(1).any())
        if not (drop_truth_class and d['has_truth']):
            M.append(d)
    if not M:
        return dict(outcome='empty', n_merged=0)
    Xp = np.array([d['X'] for d in M])
    Sp = np.array([d['S'] for d in M])
    top = int(np.argmax(Xp))
    T_ = np.abs(Xp - Xp[top]) <= 1e-12
    agree = bool((~T_).sum() == 0 or np.nanmax(Sp[T_]) > np.nanmax(Sp[~T_]))
    sel_i = [int(i) for i in np.where(T_)[0]]
    sel = [M[i] for i in sel_i]
    out = dict(n_merged=len(M), n_selected=len(sel), selected_hyps=sorted(set().union(*[d['hyps'] for d in sel])),
               selected_has_truth=any(d['has_truth'] for d in sel), agree=agree, X_sel=float(Xp[top]),
               merged_classes_spanning_hyps=int(sum(1 for d in M if len(d['hyps']) > 1)))
    if not agree:
        out['outcome'] = 'abstain'
        return out
    mem = np.concatenate([d['members'] for d in sel]).astype(np.uint8)
    bits = np.unpackbits(mem, axis=1)                                 # (n, 80): j0..j9, MSB first
    tb = np.unpackbits(np.asarray(truth, np.uint8))
    same = (bits == bits[:1]).all(0)
    vis = case.role_visible(mem[0].astype(int))
    com = np.zeros(80, bool)
    com[:40] = same[:40] & vis
    for j in range(5, 9):
        if same[8*j:8*j + 8].all():
            com[8*j:8*j + 8] = True
    sel58 = set(map(tuple, mem[:, 5:9].tolist()))
    contested = any(tuple(r) in sel58 for i, d in enumerate(M) if i not in sel_i
                    for r in d['members'][:, 5:9].tolist())
    if not contested:
        com[72:80] = same[72:80]
    wrong_bits = int((com & (bits[0] != tb)).sum())
    full = bool(com[:40][vis].all() and com[40:72].all())
    out.update(committed_v_bits=int(com[:40].sum()), role_visible_v_bits=int(vis.sum()),
               unresolved_v_bits=int((~com[:40]).sum()), committed_j58_bytes=int(com[40:72].sum()//8),
               committed_j9_bits=int(com[72:].sum()), j9_contested=bool(contested), wrong_committed_bits=wrong_bits,
               outcome='wrong' if wrong_bits else ('exact' if full else 'partial'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', type=int, default=4)
    ap.add_argument('--max-seconds', type=float, default=540)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(7)
    res = dict(label='EXPLORATORY: spent syn-dev sources only; a handful of role-3 cases; not a registered '
                     'measurement', inputs={}, cases=[])
    with L.TcxProbe() as tp:
        # eligible role-3 cases (truth-labelled): n_gate in 4..10, >= 5 scored cycles vs the next role 0
        pool = []
        loaded = {}
        for name in ['nov27-programme', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin',
                     'wangjaesan-02-seashore', 'wjs-07-wellside']:
            fr, inp = L.load_flat(name)
            res['inputs'].update(inp)
            tcx = L.core_class(fr[:, 0]) == 1
            idx = np.where(tcx)[0]
            R = tp.light(fr[idx], compact=1)
            kind = np.zeros(len(fr), int)
            lcb = np.zeros(len(fr), int)
            hm = np.zeros(len(fr), int)
            kind[idx], lcb[idx], hm[idx] = R['kind'], R['vals'][:, L.VI['last_core_bs']], R['vals'][:, L.VI['ctx_hm_flag']]
            ntok = tcx & (kind == 1) & (lcb == 1)
            loaded[name] = (fr, tcx, ntok)
            for g in range(len(fr)//60):
                f3 = [60*g + 4*c + 3 for c in range(15)]
                ng = sum(1 for f in f3 if tcx[f] and kind[f] == 1 and hm[f] == 0)
                sc = sum(1 for c in range(14) if ntok[f3[c]] and ntok[f3[c] + 1])
                if 4 <= ng <= 10 and sc >= 5:
                    pool.append((name, g, ng))
        res['eligible_pool_size'] = len(pool)
        res['case_selection'] = 'one case per source, fixed seed 7, from role-3 roles with 4 <= n_gate <= 10 and ' \
                                '>= 5 scored cycles against the following role 0 (truth-labelled)'
        # one case per source, fixed seed
        picked, seen = [], set()
        for i in rng.permutation(len(pool)):
            if pool[i][0] not in seen:
                picked.append(pool[i])
                seen.add(pool[i][0])
            if len(picked) >= a.cases:
                break
        for ci, (name, g, ng) in enumerate(picked):
            if time.time() - t0 > a.max_seconds:
                res['stopped_early'] = 'time budget reached before case %d' % ci
                break
            fr, tcx, ntok = loaded[name]
            grp = fr[60*g:60*g + 60]
            ntok_r0 = np.array([ntok[60*g + 4*c] for c in range(15)])
            case = Role3(tp, grp, tcx[60*g:60*g + 60], ntok_r0, zlib.crc32(('%s/%d/r3' % (name, g)).encode()))
            m = case.m
            hyps = {'T': [int(v) for v in m[:5]]}
            wrong = lambda v: int((int(v) + 1 + case.rng.integers(255)) % 256)       # noqa: E731
            hyps['W4a'] = hyps['T'][:4] + [wrong(m[4])]
            hyps['W4b'] = hyps['T'][:4] + [wrong(m[4])]
            hyps['W3'] = hyps['T'][:3] + [wrong(m[3])] + hyps['T'][4:]
            hyps['W2'] = hyps['T'][:2] + [int(m[2]) ^ 0x01] + hyps['T'][3:]          # bit 7 = LSB of the byte
            hyps['W0'] = [int(m[0]) ^ 0x40] + hyps['T'][1:]                           # bit 1 (second MSB)
            tinv = [int(m[0]) ^ int(case.rng.integers(1, 64)), int(case.rng.integers(256))] + hyps['T'][2:]
            hyps['WL'] = hyps['T'][:2] + [int(m[2]) ^ 0x08] + hyps['T'][3:]          # bit 4: lag LSB (adjacent lag)
            hyps['WG'] = hyps['T'][:2] + [int(m[2]) ^ 0x02] + hyps['T'][3:]          # bit 6: gain LSB (same side)
            truth_suffix = tuple(int(v) for v in m[5:10])
            rec = dict(src=name, g=g, n_gate_true=ng, hyps={}, mask=[int(v) for v in m])
            # Tinv: identical spectra and gate outcome on every role-3 TCX20 frame, true suffix
            tc = np.where(case.tcx)[0]
            suf = {j: int(m[j]) for j in range(5, 10)}
            fa, fb = case.frames(tc, hyps['T'], suf), case.frames(tc, tinv, suf)
            ra, rb = tp.light(fa, compact=L.NL_FULL), tp.light(fb, compact=L.NL_FULL)
            rec['Tinv_randomised_bits'] = 'j0 b2-b7 and j1 (14 bits)'
            rec['Tinv_identical_x_all_frames'] = bool((ra['x'] == rb['x']).all() and (ra['kind'] == rb['kind']).all())
            rec['Tinv_identical_gate'] = bool((L.canonical(ra, fa)['ok'] == L.canonical(rb, fb)['ok']).all())
            rec['T_truth_passes_gate'] = bool(L.canonical(ra, fa)['ok'].all())
            vis_t = case.role_visible(np.array([int(v) for v in m], int))
            rec['role_visible_bits_truth'] = int(vis_t.sum())
            rec['role_invisible_bits_truth'] = ['j%d.b%d' % (q // 8, q % 8) for q in range(40) if not vis_t[q]]
            pooled = []
            for label, pre in hyps.items():
                if time.time() - t0 > a.max_seconds:
                    rec.setdefault('skipped_hyps', []).append(label)
                    res['stopped_early'] = 'time budget reached in case %d' % ci
                    continue
                dq = [8*j + bt for j in range(5) for bt in range(8) if ((pre[j] ^ int(m[j])) >> (7 - bt)) & 1]
                st = case.setup(pre)
                h = dict(n_gate=st['n_gate'], n_hm=st['n_hm'], n_sc=int(len(st['sc'])), n_self=int(len(st['selfp'])),
                         differs_in=['j%d.b%d' % (q // 8, q % 8) for q in dq],
                         differs_only_in_role_invisible_bits=bool(dq) and not any(vis_t[q] for q in dq))
                h['random_suffix_gate'] = case.random_suffix_pass(pre, st)
                if len(st['sc']) < 2:
                    h['note'] = 'fewer than 2 scored cycles under this hypothesis'
                    rec['hyps'][label] = h
                    continue
                beams = case.beam(pre, st)
                h['truth_in_beam'] = bool(label == 'T' and any(tuple(b) == truth_suffix[:3] for b in beams))
                h['true_j5_j7_in_beam'] = bool(any(tuple(b) == truth_suffix[:3] for b in beams))
                rows, curves = [], []
                for p in beams:
                    alive, curve = case.enumerate(pre, p, st)
                    curves.append(curve)
                    if len(alive):
                        r = np.zeros((len(alive), 5), int)
                        r[:, :3] = p
                        r[:, 3], r[:, 4] = alive >> 8, alive & 255
                        rows.append(r)
                cands = np.concatenate(rows) if rows else np.zeros((0, 5), int)
                h['gate_survivors'] = int(len(cands))
                h['survivor_curves'] = curves
                cl = case.classes(pre, cands, st, label, truth_suffix if label == 'T' else None)
                h['n_classes'] = len(cl)
                h['best_X'] = max((c['X'] for c in cl), default=None)
                h['truth_class_in_pool'] = any(c['has_truth'] for c in cl)
                pooled += cl
                rec['hyps'][label] = h
                print('  %s g%d %-4s n_gate %2d surv %6d classes %4d bestX %s  %.0fs' %
                      (name, g, label, st['n_gate'], len(cands), len(cl),
                       'None' if h['best_X'] is None else '%.4f' % h['best_X'], time.time() - t0), flush=True)
            # merged-class selection with the V commit rule, and the P / N controls on the same pools
            truth = np.array([int(v) for v in m], int)
            rec['selection'] = dict(B=select(case, pooled, truth), P=select(case, pooled, truth, drop_hyps=('T',)),
                                    N=select(case, pooled, truth, drop_truth_class=True))
            # pre-review pooled selection (v2-style over per-hypothesis classes: max X, accept iff S agrees)
            if pooled:
                Xp = np.array([c['X'] for c in pooled])
                Sp = np.array([c['S'] for c in pooled])
                top = int(np.argmax(Xp))
                T_ = np.abs(Xp - Xp[top]) <= 1e-12
                agree = bool((~T_).sum() == 0 or np.nanmax(Sp[T_]) > np.nanmax(Sp[~T_]))
                rec['pooled'] = dict(n_classes=len(pooled), selected_hyp=sorted(set(pooled[i]['hyp'] for i in np.where(T_)[0])),
                                     selected_has_truth=any(pooled[i]['has_truth'] for i in np.where(T_)[0]),
                                     agree=agree, X_sel=float(Xp[top]),
                                     X_best_wrong_hyp=max((c['X'] for c in pooled if c['hyp'] != 'T'), default=None))
            else:
                rec['pooled'] = dict(n_classes=0)
            print('  selection', {k: v.get('outcome') for k, v in rec['selection'].items()}, flush=True)
            res['cases'].append(rec)
            res['seconds'] = time.time() - t0
            L.jdump(res, 'exploratory_prefix_gate.json')                     # incremental, atomic
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_prefix_gate.json')
    print('wrote', p, '%.0fs' % res['seconds'])


if __name__ == '__main__':
    main()
