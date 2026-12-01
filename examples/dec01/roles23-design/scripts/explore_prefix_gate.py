#!/usr/bin/env python3
"""EXPLORATORY (not registered): does the role-1 machinery (beam over j5..j7, exhaustive (j8, j9) under the
strict exact gate, classes scored by cross-role X and same-role S) reject WRONG j0..j4 prefixes for role 3?

A handful of role-3 cases from the ten spent round-2 sources.  Each case draws a random true mask m0..m9 for
role 3 (j10 is clear on air) and builds the ciphertext.  Prefix hypotheses for j0..j4 (mask values):
  T      true m0..m4
  Tinv   true spectrum-visible bits, wrong invisible bits (j0 bits 2..7 and all of j1 randomised): decoded
         only, to check that the integer spectrum and gate outcome are identical to T on every frame
  W4a/b  j4 replaced by a random wrong value
  W3     j3 replaced by a random wrong value
  W2     j2 bit 7 flipped (the ctx-HM flag position on LTP-on frames)
  W0     j0 bit 1 flipped (the first overlap-code bit)
For each hypothesis (except Tinv): width-5 det beam over j5 -> j7 against the FOLLOWING role 0 (c = 0..13),
then all 65,536 (j8, j9) through the strict gate on every role-3 TCX20 frame (frames without ctx-HM under that
hypothesis first), then evidence classes (identical |x| on all lines of the used frames), X against the
following role 0 and S over same-role pairs.  The pooled classes of all hypotheses are then selected as in
v2 (max X; accept iff S agrees).  Also: random-suffix gate pass rates per hypothesis (2,000 draws), i.e. how
often a prefix survives the gate jointly with WRONG later bytes.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 explore_prefix_gate.py [--cases 4] [--max-seconds 420]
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
        for idx in keys.values():
            mem = cands[idx]
            out.append(dict(hyp=label, X=float(Xs[idx[0]]), S=float(Ss[idx[0]]), n=len(idx),
                            has_truth=bool(truth_suffix is not None and
                                           any(tuple(int(u) for u in r) == truth_suffix for r in mem)),
                            v58=sorted(set(tuple(int(u) for u in r[:4]) for r in mem))[:4]))
        return out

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', type=int, default=4)
    ap.add_argument('--max-seconds', type=float, default=420)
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
            truth_suffix = tuple(int(v) for v in m[5:10])
            rec = dict(src=name, g=g, n_gate_true=ng, hyps={}, mask=[int(v) for v in m])
            # Tinv: identical spectra and gate outcome on every role-3 TCX20 frame, true suffix
            tc = np.where(case.tcx)[0]
            suf = {j: int(m[j]) for j in range(5, 10)}
            fa, fb = case.frames(tc, hyps['T'], suf), case.frames(tc, tinv, suf)
            ra, rb = tp.light(fa, compact=L.NL_FULL), tp.light(fb, compact=L.NL_FULL)
            rec['Tinv_identical_x_all_frames'] = bool((ra['x'] == rb['x']).all() and (ra['kind'] == rb['kind']).all())
            rec['Tinv_identical_gate'] = bool((L.canonical(ra, fa)['ok'] == L.canonical(rb, fb)['ok']).all())
            rec['T_truth_passes_gate'] = bool(L.canonical(ra, fa)['ok'].all())
            pooled = []
            for label, pre in hyps.items():
                st = case.setup(pre)
                h = dict(n_gate=st['n_gate'], n_hm=st['n_hm'], n_sc=int(len(st['sc'])), n_self=int(len(st['selfp'])))
                h['random_suffix_gate'] = case.random_suffix_pass(pre, st)
                if len(st['sc']) < 2:
                    h['note'] = 'fewer than 2 scored cycles under this hypothesis'
                    rec['hyps'][label] = h
                    continue
                beams = case.beam(pre, st)
                h['truth_in_beam'] = bool(label == 'T' and any(tuple(b) == truth_suffix[:3] for b in beams))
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
            # pooled selection over all hypotheses (v2-style: max X, accept iff S agrees)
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
            res['cases'].append(rec)
            res['seconds'] = time.time() - t0
            L.jdump(res, 'exploratory_prefix_gate.json')                     # incremental, atomic
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_prefix_gate.json')
    print('wrote', p, '%.0fs' % res['seconds'])


if __name__ == '__main__':
    main()
