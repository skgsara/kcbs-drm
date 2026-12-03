#!/usr/bin/env python3
"""Fill unknown FCB index bits so the pulses line up with the decoder's adaptive excitation (development).

align(frames (N,33), good (N,), unknown (N,264) bool, passes=1) -> frames

The stream is decoded once with the FCB dump decoder (fcb_dump.py), which gives every GENERIC/VOICED
subframe's adaptive excitation v and FCB bit range. In the 28- and 36-bit codebooks each track's state
is a fixed set of index bits, so for every track with unknown bits the free bits are set to the state
whose signed pulses maximise sum(sign * v[pos]) over that track, with the known bits held. The aim is
that wrong pulses add to the periodic part instead of adding noise. v comes from the stream as given
(one pass); more passes re-decode with the new fill.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fcb_dump as F  # noqa: E402

AMP = {p: np.array([F._arith(s, p) for s in range(1 << (4*p + 1))]) for p in (1, 2)}   # (states, 16)


def bit_map(pos, nbits):
    """For each FCB frame bit (offset from pos): (track, state bit)."""
    out = []
    if nbits == 28:
        for o in range(28):
            k = 15 - o if o < 16 else 16 + (11 - (o - 16))          # index bit (LSB 0) of (w1 << 16) + w0
            if k < 5:
                out.append((3, k))
            elif k < 10:
                out.append((2, k - 5))
            elif k < 19:
                out.append((1, k - 10))
            else:
                out.append((0, k - 19))
        return out, [2, 2, 1, 1]
    if nbits == 36:
        for o in range(36):
            if o < 16:
                q = 15 - o                                           # bit of w0: high byte track 0, low track 1
                out.append((0, q - 8) if q >= 8 else (1, q))
            elif o < 32:
                q = 15 - (o - 16)
                out.append((2, q - 8) if q >= 8 else (3, q))
            else:
                q = 3 - (o - 32)                                     # bit of w2
                out.append((3 - q, 8) if q < 3 else (0, 8))
        return out, [2, 2, 2, 2]
    return None, None


def align(frames, good, unknown, passes=1, binary=F.BIN):
    frames = frames.copy()
    for _ in range(passes):
        R = F.dump(frames, good, binary)
        bits = np.unpackbits(frames, axis=1)
        for rec in R:
            f, pos, nb = int(rec['frame']), int(rec['pos']), int(rec['nbits'])
            if not unknown[f, pos:pos+nb].any():
                continue
            bm, npt = bit_map(pos, nb)
            if bm is None:
                continue
            v = rec['v'].astype(float)
            for t in range(4):
                offs = [o for o in range(nb) if bm[o][0] == t]
                free = [o for o in offs if unknown[f, pos + o]]
                if not free:
                    continue
                state = sum(int(bits[f, pos + o]) << bm[o][1] for o in offs)
                fmask = sum(1 << bm[o][1] for o in free)
                p = npt[t]
                cand = np.arange(len(AMP[p]))
                ok = (cand & ~fmask) == (state & ~fmask)
                sc = AMP[p][ok] @ v[t::4]
                best = int(cand[ok][int(np.argmax(sc))])
                for o in free:
                    bits[f, pos + o] = (best >> bm[o][1]) & 1
        frames = np.packbits(bits, axis=1)
    return frames
