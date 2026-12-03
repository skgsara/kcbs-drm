#!/usr/bin/env python3
"""Development probe 2: identify the pitch key byte j2 of one role from the decoded pitch contour.

    python examples/dec03/pitch-byte/pitch_dev2.py work/devsets/devvals.npz work/devsets/dev1246.npz work/devsets/dev0448.npz

devvals.npz is the params-decoder pass over the accepted groups of the two DEV captures (role 0 exact,
role 1 j0-j4 exact with late bytes filled, roles 2-3 left as ciphertext), in the same group order.

Pitch layout at 13.2 kb/s SWB (frame bit positions, from the params decoder's field log):
  GENERIC 0x50-53, 0x98-9b   sf0 10 b @54 (lag 20+i/4)  sf1 6 b rel @99  sf2 9 b abs @140  sf3 6 b rel @184
  VOICED  0x58-5b            sf0 10 b @52 (lag 17+i/4)  sf1 5 b rel @97  sf2 5 b rel @145  sf3 5 b rel @185
  relative: T0_min = round(prev) - d (d = 8 for 6 b, 4 for 5 b), clamped to [pmin, pmax], lag = T0_min + i/4
Byte j2 is frame bits 56-63: GENERIC sf0 index bits 7..0; VOICED sf0 index bits 5..0 then two non-pitch
bits. GENERIC sf2 and sf3 lie in clear bits, so a GENERIC frame's sf3 is known in any role.

Candidate contour c(v) for each of the 256 key bytes; score = sum over target frames of log densities of
  left   sf0(target) - sf3(previous frame), when the previous frame's sf3 is known
  right  sf0(next frame) - sf3(target), when the next frame's sf0 is known
  intra  sf2(target, clear) - sf1(target), GENERIC only
Densities are histograms in quarter samples, trained on exact role-0 -> role-1 pairs of the OTHER capture.
Proxies: --target-role 1 (key byte ks[13]; left anchor exact role 0, no right anchor: the role-2 context)
and --target-role 0 (ks[2]; left anchor role 3 only when GENERIC, right anchor exact role 1: the role-3
context). Reported per capture: top-1, top-1 on the six high key bits, and accuracy against margin.
"""
import argparse
import numpy as np

GEN = (0x50, 0x51, 0x52, 0x53, 0x98, 0x99, 0x9a, 0x9b)
VOI = (0x58, 0x59, 0x5a, 0x5b)
W = 1 << np.arange(15, -1, -1)
PMAX = 231.0


def field(bits, pos, n):
    return (bits[..., pos:pos+n] * W[16-n:]).sum(-1)


def rel(prev, idx, d, pmin):
    t = np.floor(prev + 0.5)
    lo = np.maximum(t - d, pmin)
    hi = lo + 2*d - 1
    lo = np.where(hi > PMAX, PMAX - 2*d + 1, lo)
    return lo + idx/4


def contour(bits, mode, vals, j2plain):
    """Candidate lags (sf0, sf1, sf2, sf3) for plaintext byte j2plain (array) of one frame."""
    p = j2plain.astype(np.int64)
    if mode in GEN:
        i0 = (field(bits, 54, 2) << 8) | p
        s0 = 20 + i0/4
        s1 = rel(s0, field(bits, 99, 6), 8, 20.0)
        s2 = np.full_like(s0, vals[22]) if vals is not None else np.full_like(s0, 34 + field(bits, 140, 9)/4)
        s3 = np.full_like(s0, vals[23]) if vals is not None else rel(s2, field(bits, 184, 6), 8, 20.0)
        return s0, s1, s2, s3
    if mode in VOI:
        i0 = (field(bits, 52, 4) << 6) | (p >> 2)
        s0 = 17 + i0/4
        s1 = rel(s0, field(bits, 97, 5), 4, 17.0)
        s2 = rel(s1, field(bits, 145, 5), 4, 17.0)
        s3 = rel(s2, field(bits, 185, 5), 4, 17.0)
        return s0, s1, s2, s3
    return None


def cls(mode):
    return 0 if mode in GEN else 1 if mode in VOI else 2


class Hist:
    def __init__(self, span=96, floor=0.03):
        self.span, self.floor = span, floor
        self.c = {}

    def add(self, key, d):
        h = self.c.setdefault(key, np.ones(2*self.span + 1))
        q = np.clip(np.round(np.asarray(d)*4).astype(int), -self.span, self.span) + self.span
        np.add.at(h, q, 1)

    def logp(self, key, d):
        h = self.c.get(key)
        if h is None:
            return np.zeros_like(d)
        p = h / h.sum()
        q = np.round(np.asarray(d)*4).astype(int)
        inside = np.abs(q) < self.span
        pi = p[np.clip(q, -self.span, self.span) + self.span]
        pi = np.where(inside, pi, p[0]/400)        # tail bins spread over the far range
        return np.log((1 - self.floor)*pi + self.floor/1000) - np.log(1/1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('devvals')
    ap.add_argument('devsets', nargs='+')
    ap.add_argument('--target-role', type=int, default=1, choices=(0, 1))
    ap.add_argument('--terms', default='left,right,intra')
    a = ap.parse_args()
    terms = set(a.terms.split(','))
    z = np.load(a.devvals)
    vals, modes, good, frames = z['vals'], z['mode'], z['good'], z['frames']
    bits = np.unpackbits(frames, axis=1)
    ks, cap = [], []
    for c, path in enumerate(a.devsets):
        d = np.load(path)
        for g in np.flatnonzero(d['accepted']):
            ks.append(d['ks'][g])
            cap.append(c)
    ks, cap = np.array(ks), np.array(cap)
    ng = len(ks)
    assert ng*60 == len(modes), (ng, len(modes))
    M = modes.reshape(ng, 60)
    V = vals.reshape(ng, 60, -1)
    B = bits.reshape(ng, 60, -1)
    F = frames.reshape(ng, 60, 33)
    pitch = lambda m: (m in GEN) or (m in VOI)
    # training pairs per capture: exact role 0 (t) -> role 1 (t+1); intra GEN on role 0
    hists = []
    for c in range(len(a.devsets)):
        h = Hist()
        for g in np.flatnonzero(cap != c):
            for s in range(0, 60, 4):
                m0, m1 = int(M[g, s]), int(M[g, s+1])
                if m0 in GEN:
                    h.add('intra', V[g, s, 22] - V[g, s, 21])
                if pitch(m0) and pitch(m1):
                    h.add((cls(m0), cls(m1)), V[g, s+1, 20] - V[g, s, 23])
        hists.append(h)
    r = a.target_role
    kidx = 11*r + 2
    for c in range(len(a.devsets)):
        h = hists[c]
        res, bitres = [], []
        for g in np.flatnonzero(cap == c):
            score = np.zeros(256)
            nterm = 0
            v = np.arange(256)
            for s in range(r, 60, 4):
                m = int(M[g, s])
                if not pitch(m):
                    continue
                cipher = int(F[g, s, 7]) if True else 0
                # payload offset 6 is frame byte 7; for the target role the frame holds plaintext (role 0/1)
                plain_true = int(F[g, s, 7])
                cipher = plain_true ^ int(ks[g][kidx])
                c0, c1, c2, c3 = contour(B[g, s], m, V[g, s] if m in GEN and m < 0x98 else None, cipher ^ v)
                # left anchor
                if 'left' in terms and s >= 1:
                    t = s - 1
                    mt = int(M[g, t])
                    known = None
                    if r == 1 and pitch(mt):
                        known = V[g, t, 23]                       # exact role 0
                    elif r == 0 and mt in GEN and mt < 0x98:      # hidden role 3, GENERIC: sf3 from clear bits
                        known = contour(B[g, t], mt, None, np.zeros(1))[3][0]
                    if known is not None:
                        score += h.logp((cls(mt), cls(m)), c0 - known)
                        nterm += 1
                if 'right' in terms and r == 0 and s + 1 < 60:
                    u = s + 1
                    mu = int(M[g, u])
                    if pitch(mu):
                        score += h.logp((cls(m), cls(mu)), V[g, u, 20] - c3)
                        nterm += 1
                if 'intra' in terms and m in GEN and m < 0x98:
                    score += h.logp('intra', c2 - c1)
                    nterm += 1
            if nterm < 2:
                continue
            truth = int(ks[g][kidx])
            order = np.argsort(-score)
            best = int(order[0])
            for b in range(8):
                mb = (v >> b) & 1
                same = score[mb == ((best >> b) & 1)].max()
                other = score[mb != ((best >> b) & 1)].max()
                bitres.append((b, ((best ^ truth) >> b) & 1 == 0, same - other))
            res.append((best == truth, ((best ^ truth) & 0xFC) == 0, score[order[0]] - score[order[1]],
                        int(np.flatnonzero(order == truth)[0]), nterm,
                        score[order[0]] - score[[x for x in order if (x ^ best) & 0xFC][0]]))
        R = np.array(res, dtype=float)
        print(f'capture {c} target role {r}: groups {len(R)}  top-1 {R[:,0].mean():.3f}  high6 {R[:,1].mean():.3f}  '
              f'top-4 {np.mean(R[:,3] < 4):.3f}  median terms {np.median(R[:,4])}')
        BR = np.array(bitres, dtype=float)
        for b in range(7, -1, -1):
            x = BR[BR[:, 0] == b]
            line = ' '.join(f'm>={t}: {np.mean(x[x[:,2]>=t,1]) if (x[:,2]>=t).any() else np.nan:.3f}/{np.mean(x[:,2]>=t):.2f}' for t in (0, 1, 2, 3, 4))
            print(f'   key bit {b}: acc/coverage  {line}')
        for t in (2, 4, 6, 8, 12):
            sel = R[:, 5] >= t
            print(f'   high6 margin >= {t:2d}: coverage {sel.mean():.3f}  high6 acc {R[sel,1].mean() if sel.any() else np.nan:.3f}  n {sel.sum()}')


if __name__ == '__main__':
    main()
