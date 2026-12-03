#!/usr/bin/env python3
"""Development probe: identify masked byte j2 (first-subframe pitch) of one role from pitch continuity.

    python examples/dec03/pitch-byte/pitch_dev.py work/devsets/dev1246.npz [--target-role 1]

Truth comes from the per-group text-tail keys of accepted DEV groups. In real broadcast words the
target role's key byte j2 is treated as unknown: role 1 j2 = ks[13] by default, or role 0 j2 = ks[2].
The 10-bit absolute pitch index of every ACELP word whose mode has one is read directly from the
bits (the field position is fixed per mode byte). For each of the 256 candidate key bytes, the
target frames' indices are compared with those of exact neighbouring words, and the candidate is
scored by a heavy-tailed log-likelihood of the index differences. Reported: top-1, the rank of the
truth, and top-1 accuracy as a function of the score margin.
"""
import argparse
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED, group_words  # noqa: E402

# 10-bit absolute pitch field start (frame bit) per mode byte, from exact-word census
PIT10 = {**{m: 54 for m in (0x50, 0x51, 0x52, 0x53, 0x98, 0x99, 0x9a, 0x9b)},
         **{m: 52 for m in (0x58, 0x59, 0x5a, 0x5b)},
         **{m: 48 for m in (0x74, 0x75, 0x76, 0x77)}}


def field(frames_bits, pos, n=10):
    w = 1 << np.arange(n-1, -1, -1)
    return (frames_bits[..., pos:pos+n] * w).sum(-1)


def group_plain(du_row, ks16):
    modes, payload = group_words(du_row)
    plain = payload.copy()
    plain[0::4][:, KEYED] ^= ks16[:11]
    plain[1::4][:, KEYED[:5]] ^= ks16[11:16]
    return modes, payload, plain


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('devsets', nargs='+')
    ap.add_argument('--target-role', type=int, default=1, choices=(0, 1))
    ap.add_argument('--scale', type=float, default=8.0, help='Laplace scale of index differences (quarter samples)')
    ap.add_argument('--outlier', type=float, default=0.25)
    a = ap.parse_args()
    r = a.target_role
    kidx = 11*r + 2
    ranks, margins, nframes, hib, hib4 = [], [], [], [], []
    for path in a.devsets:
        z = np.load(path)
        for g in np.flatnonzero(z['accepted']):
            modes, payload, plain = group_plain(z['du'][g], z['ks'][g])
            words = np.concatenate([modes[:, None], plain], 1)
            bits = np.unpackbits(words, axis=1)
            idx = np.full(60, -1)
            for s in range(60):
                if int(modes[s]) in PIT10:
                    idx[s] = field(bits[s], PIT10[int(modes[s])])
            # exact neighbours: role 0 always; role 1 too when target is role 0 (j2 known for role 1)
            exact = (np.arange(60) % 4 == 0) | (np.arange(60) % 4 == 1)
            exact &= (np.arange(60) % 4 != r)
            tgt = [s for s in range(r, 60, 4) if idx[s] >= 0]
            pairs = []
            for s in tgt:
                for d in (-1, 1, -2, 2, -3, 3):
                    t = s + d
                    if 0 <= t < 60 and exact[t] and idx[t] >= 0:
                        pairs.append((s, t, abs(d)))
                        break
            if len(pairs) < 3:
                continue
            truth = int(z['ks'][g][kidx])
            cipher = payload[[p[0] for p in pairs], 6]      # payload offset 6 = j2
            scores = np.zeros(256)
            for v in range(256):
                b2 = bits[[p[0] for p in pairs]].copy()
                b2[:, 56:64] = np.unpackbits((cipher ^ v).astype(np.uint8)[:, None], axis=1)
                cand = np.array([field(b2[k], PIT10[int(modes[p[0]])]) for k, p in enumerate(pairs)])
                ref = idx[[p[1] for p in pairs]]
                dist = np.abs(cand - ref)
                lik = (1-a.outlier)*np.exp(-dist/a.scale)/(2*a.scale) + a.outlier/1024
                scores[v] = np.log(lik).sum()
            order = np.argsort(-scores)
            ranks.append(int(np.flatnonzero(order == truth)[0]))
            hib.append(((int(order[0]) ^ truth) & 0xE0) == 0)
            hib4.append(((int(order[0]) ^ truth) & 0xF0) == 0)
            margins.append(scores[order[0]] - scores[order[1]])
            nframes.append(len(pairs))
    ranks, margins = np.array(ranks), np.array(margins)
    print(f'target role {r} j2: groups {len(ranks)}  top-1 {np.mean(ranks == 0):.3f}  top-4 {np.mean(ranks < 4):.3f}  high3 {np.mean(hib):.3f}  high4 {np.mean(hib4):.3f}  median frames {np.median(nframes)}')
    for t in (0, 1, 2, 4, 8):
        sel = margins >= t
        print(f'  margin >= {t}: coverage {sel.mean():.3f}  top-1 {np.mean(ranks[sel] == 0) if sel.any() else float("nan"):.3f}')


if __name__ == '__main__':
    main()
