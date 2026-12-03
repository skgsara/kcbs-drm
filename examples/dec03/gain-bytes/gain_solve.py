#!/usr/bin/env python3
"""Gain key bytes j5, j7, j9 of an ACELP role from memoryless gain dequantisation (development).

    python examples/dec03/gain-bytes/gain_solve.py syn SYN.npz OUT.npy --roles 1,2,3 [--groups N]
    python examples/dec03/gain-bytes/gain_solve.py dev DEVSET.npz OUT.npy --roles 0 [--groups N]

At 13.2 kb/s GENERIC (0x50-53) and VOICED (0x58-5b) code one 6-bit gain index per subframe with
gain_dec_mless(): pitch gain = gain_qua_mless_6b[2i], and the code gain normalised by the innovation
energy = gain_qua_mless_6b[2i+1] * 10^(Es_pred/20), which does not depend on the (unknown) pulses.
Es_pred is a clear 4-bit (GENERIC, bits 50-53) or 5-bit (VOICED, 47-51) index into Es_pred_qua_4b/5b.
Gain indices (frame bits): GENERIC 93, 134, 178, 227; VOICED 91, 139, 179, 227 (6 bits each). The
masked bits: j5 = bits 128-135 (GENERIC sf1 index bits 5-4), j7 = 176-183 (GENERIC sf2 bits 5-0,
VOICED sf2 bits 5-1), j9 = 224-231 (sf3 index bits 5-1 in both). sf0 is clear in every role.

The 13 gain-relevant key bits (j5 bits 1-0, j7 bits 5-0, j9 bits 4-0) are searched jointly. A key
scores the sum over the role's GENERIC/VOICED frames of log densities of the subframe-to-subframe
changes in pitch gain and in log normalised code gain (sf0 -> sf1 -> sf2 -> sf3 -> next frame's sf0,
which is clear), and from the previous frame's sf3 when that frame is exact. Densities are histograms
over DEV exact role-0 frames (and role-0 -> role-1 sf0 pairs). The key bits outside the 13 are not
identified here. Saved rows: group, role, best 13-bit key, true 13-bit key, frames, per-bit flip margins.
"""
import argparse
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROM = ROOT/'work/ref/evs/src/c-code/lib_com/rom_com.c'
GEN = (0x50, 0x51, 0x52, 0x53)
VOI = (0x58, 0x59, 0x5a, 0x5b)
GPOS = {'G': (93, 134, 178, 227), 'V': (91, 139, 179, 227)}
EPOS = {'G': (50, 4), 'V': (47, 5)}
W = 1 << np.arange(15, -1, -1)


def table(name):
    src = ROM.read_text()
    m = re.search(r'const float ' + re.escape(name) + r'\[[^\]]*\]\s*=\s*\{(.*?)\};', src, re.S)
    body = re.sub(r'/\*.*?\*/', '', m.group(1), flags=re.S)
    return np.array([float(x.rstrip('fF')) for x in re.findall(r'-?[0-9.]+(?:e-?[0-9]+)?[fF]?', body)])


Q6 = table('gain_qua_mless_6b').reshape(64, 2)
ES = {4: table('Es_pred_qua_4b'), 5: table('Es_pred_qua_5b')}


def fam(m):
    return 'G' if m in GEN else 'V' if m in VOI else None


def field(bits, pos, n):
    return int((bits[pos:pos+n] * W[16-n:]).sum())


def gains_of(bits, f, idx=None):
    """(4,) pitch gains and log10 normalised code gains; idx overrides the four indices."""
    if idx is None:
        idx = [field(bits, p, 6) for p in GPOS[f]]
    pos, nb = EPOS[f]
    es = ES[nb][field(bits, pos, nb)]
    idx = np.asarray(idx)
    return Q6[idx, 0], np.log10(np.maximum(Q6[idx, 1], 1e-6)) + es/20


# key bits (13): k5 (2 bits, j5 bits 1-0), k7 (6 bits, j7 bits 5-0), k9 (5 bits, j9 bits 4-0)
K = np.arange(1 << 13)
K5, K7, K9 = (K >> 11) & 3, (K >> 5) & 63, K & 31


def cand_indices(bits, f, c5, c7, c9):
    """Candidate gain indices (8192, 4) for ciphertext bytes c5, c7, c9 of one frame."""
    i0 = np.full(len(K), field(bits, GPOS[f][0], 6))
    p5, p7, p9 = c5 ^ K5, c7 ^ K7, c9 ^ K9        # plaintext of the relevant low bits
    if f == 'G':
        i1 = ((p5 & 3) << 4) | field(bits, 136, 4)
        i2 = p7 & 63
    else:
        i1 = np.full(len(K), field(bits, 139, 6))
        i2 = ((p7 & 31) << 1) | int(bits[184])
    i3 = ((p9 & 31) << 1) | int(bits[232])
    return np.stack([i0, i1, i2, i3], 1)


class Dens:
    def __init__(self, lo, hi, nb=60, floor=0.02):
        self.edges = np.linspace(lo, hi, nb + 1)
        self.h = {}
        self.floor = floor

    def add(self, key, d):
        h = self.h.setdefault(key, np.ones(len(self.edges) - 1))
        np.add.at(h, np.clip(np.digitize(d, self.edges) - 1, 0, len(h) - 1), 1)

    def logp(self, key, d):
        h = self.h[key]
        p = h/h.sum()
        q = np.clip(np.digitize(d, self.edges) - 1, 0, len(h) - 1)
        return np.log((1 - self.floor)*p[q] + self.floor/len(h)) - np.log(1/len(h))


def train(devsets):
    sys.path.insert(0, str(ROOT/'scripts'))
    from group_key_audit import KEYED, group_words
    dgp, dgn = Dens(-1.3, 1.3), Dens(-2.0, 2.0)
    for path in devsets:
        z = np.load(path)
        for g in np.flatnonzero(z['accepted']):
            modes, payload = group_words(z['du'][g])
            ks = z['ks'][g]
            fr = np.concatenate([modes[:, None], payload], 1)
            fr[0::4, 1 + KEYED] ^= ks[:11]
            fr[1::4, 1 + KEYED[:5]] ^= ks[11:16]
            bits = np.unpackbits(fr, axis=1)
            for s in range(0, 60, 4):
                f = fam(int(modes[s]))
                if f is None:
                    continue
                gp, gn = gains_of(bits[s], f)
                for k in range(3):
                    dgp.add('intra', gp[k+1] - gp[k])
                    dgn.add('intra', gn[k+1] - gn[k])
                f1 = fam(int(modes[s+1]))
                if f1 is not None:
                    gp1, gn1 = gains_of(bits[s+1], f1, [field(bits[s+1], GPOS[f1][0], 6)]*4)
                    dgp.add('cross', gp1[0] - gp[3])
                    dgn.add('cross', gn1[0] - gn[3])
    return dgp, dgn


def solve(frames, cipher, known_frames, r, dgp, dgn):
    """Scores (8192,) of the 13-bit gain key for role r. frames: (60,33) with clear bits valid."""
    bits = np.unpackbits(frames, axis=1)
    score = np.zeros(len(K))
    n = 0
    for s in range(r, 60, 4):
        f = fam(int(frames[s, 0]))
        if f is None:
            continue
        n += 1
        idx = cand_indices(bits[s], f, int(cipher[s, 1 + 15]), int(cipher[s, 1 + 21]), int(cipher[s, 1 + 27]))
        gp = Q6[idx, 0]
        pos, nb = EPOS[f]
        gn = np.log10(np.maximum(Q6[idx, 1], 1e-6)) + ES[nb][field(bits[s], pos, nb)]/20
        for k in range(3):
            score += dgp.logp('intra', gp[:, k+1] - gp[:, k]) + dgn.logp('intra', gn[:, k+1] - gn[:, k])
        if s + 1 < 60:
            f1 = fam(int(frames[s+1, 0]))
            if f1 is not None:
                gp1, gn1 = gains_of(bits[s+1], f1, [field(bits[s+1], GPOS[f1][0], 6)]*4)
                score += dgp.logp('cross', gp1[0] - gp[:, 3]) + dgn.logp('cross', gn1[0] - gn[:, 3])
        if s >= 1 and known_frames[s-1]:
            fp = fam(int(frames[s-1, 0]))
            if fp is not None:
                gpp, gnp = gains_of(bits[s-1], fp)
                score += dgp.logp('cross', gp[:, 0] - gpp[3]) + dgn.logp('cross', gn[:, 0] - gnp[3])
    return score, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=('syn', 'dev'))
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--roles', default='1,2,3')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--train', nargs='+', default=[str(ROOT/'work/devsets/dev1246.npz'), str(ROOT/'work/devsets/dev0448.npz')])
    ap.add_argument('--min-acelp', type=float, default=0.5)
    a = ap.parse_args()
    roles = [int(x) for x in a.roles.split(',')]
    dgp, dgn = train(a.train)
    rows = []
    if a.mode == 'syn':
        z = np.load(a.src)
        items = [(g, z['plain'][g], z['cipher'][g], z['ks'][g]) for g in range(min(a.groups, len(z['plain'])))]
    else:
        sys.path.insert(0, str(ROOT/'scripts'))
        from group_key_audit import KEYED, group_words
        z = np.load(a.src)
        items = []
        for g in np.flatnonzero(z['accepted'] & (z['acelp'].mean(1) >= a.min_acelp))[:a.groups]:
            modes, payload = group_words(z['du'][g])
            cipher = np.concatenate([modes[:, None], payload], 1)
            plain = cipher.copy()
            plain[0::4, 1 + KEYED] ^= z['ks'][g][:11]
            ks44 = np.zeros(44, np.uint8)
            ks44[:16] = z['ks'][g]
            items.append((int(g), plain, cipher, ks44))
    for g, plain, cipher, ks in items:
        known = np.zeros(60, bool)
        known[0::4] = True                     # role 0 exact (live condition); role 1 late bytes unknown
        if a.mode == 'dev':
            known[:] = False                   # role 0 pseudo-hidden: no exact gain neighbours
        for r in roles:
            score, n = solve(plain, cipher, known if r != 0 else np.zeros(60, bool), r, dgp, dgn)
            if n == 0:
                continue
            best = int(np.argmax(score))
            truth = ((int(ks[11*r + 5]) & 3) << 11) | ((int(ks[11*r + 7]) & 63) << 5) | (int(ks[11*r + 9]) & 31)
            flips = [score[best] - score[((K >> b) & 1) != ((best >> b) & 1)].max() for b in range(13)]
            rows.append([g, r, best, truth, n] + flips)
    R = np.array(rows, float)
    np.save(a.out, R)
    names = ['j9b0', 'j9b1', 'j9b2', 'j9b3', 'j9b4', 'j7b0', 'j7b1', 'j7b2', 'j7b3', 'j7b4', 'j7b5', 'j5b0', 'j5b1']
    for r in roles:
        x = R[R[:, 1] == r]
        if not len(x):
            continue
        print(f'role {r}: groups {len(x)}  all 13 bits {np.mean(x[:,2]==x[:,3]):.3f}')
        line = []
        for b in range(12, -1, -1):
            right = ((x[:, 2].astype(int) ^ x[:, 3].astype(int)) >> b) & 1 == 0
            fm = x[:, 5 + b]
            line.append(f'{names[b]} {right.mean():.2f}|{right[fm>=4].mean() if (fm>=4).any() else np.nan:.2f}/{(fm>=4).mean():.2f}')
        print('   ' + '  '.join(line))


if __name__ == '__main__':
    main()
