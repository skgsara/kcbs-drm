#!/usr/bin/env python3
"""Reference-assisted (j0, j1) LSF key labels for KCBS-2 groups (development data only).

    python reflabel.py KEYED_DIR ALIGN.json TRACK.npz OUT.npz [--delta-ms -1] [--roles v1,v0,2,3,2]
                       [--fit FIT.json] [--groups N] [--null-reps 50]

A clean stream reference that carries the DRM programme (aligned by align.py, its encoder
parameter track built by reftrack.py and the frame offset calibrated by calib.py) supplies, at each
20 ms slot, the unquantised end-frame LSF vector the stock encoder computes from that audio.
For a role's ACELP frames in one group, the patched decoder of lsf_sweep.py dequantises all 65,536
(p0, p1) plaintexts from the frame's real decoder state; each plaintext is scored by a per-dimension
Laplace mixture of (decoded LSF - reference LSF - bias), and a key (k0, k1) by the sum over the
role's frames at (c0 ^ k0, c1 ^ k1). Two rounds per role (the second decodes the role with the
first-round key in place).

Role codes: 'v0' and 'v1' are validation runs that pseudo-hide the KNOWN j0/j1 key of role 0 or 1
(their truth is the text-tail key ks[0..1] or ks[11..12]); '2' and '3' label the hidden roles
(ks[22..23], ks[33..34], no truth). A later '2' re-labels role 2 with role 3's label in place.
Unsolved hidden roles are erased, as in lsf_joint.py; labelled ones are decoded with their label.

Per group and role: best key, score margin to the runner-up key, margin to the best key differing
in j0, the even/odd split-half keys, a per-frame random-mask null maximum, the group's role-0
reference fit, and truth where it exists.
"""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_keyed, words, is_acelp, KEYED, Lags, RefTrack  # noqa: E402
from common import safe_sweep as sweep  # noqa: E402

V = np.arange(256)


def lapmix(d, scale, w=0.9, broad=1500.0):
    p = w*np.exp(-np.abs(d)/scale)/(2*scale) + (1-w)*np.exp(-np.abs(d)/broad)/(2*broad)
    return np.log(p) - np.log(1/6400)


def key_scores(tabs, c0, c1):
    S = np.zeros((256, 256))
    for t, a, b in zip(tabs, c0, c1):
        S += t[((a ^ V)[:, None] << 8) | (b ^ V)[None, :]]
    return S


def neighbour(r, s):
    """Nearest exact (role 0) slot for filling a role's unknown bytes."""
    return s - r if r in (1, 2) else min(s + 1, 59) if s + 1 < 60 else s - 3


def group_frames(du_row, ks):
    modes, payload = words(du_row)
    plain = payload.copy()
    plain[0::4][:, KEYED] ^= ks[:11]
    plain[1::4][:, KEYED[:5]] ^= ks[11:16]
    fr = np.zeros((60, 33), np.uint8)
    fr[:, 0] = modes
    fr[:, 1:] = plain
    for s in range(1, 60, 4):                      # role-1 late bytes from the role-0 word before
        fr[s, 1 + KEYED[5:]] = fr[s-1, 1 + KEYED[5:]]
    cipher = np.zeros((60, 33), np.uint8)
    cipher[:, 0] = modes
    cipher[:, 1:] = payload
    return fr, cipher


def frame_table(T, ref, fit):
    lsf, ber = T[:, :16].astype(np.float64), T[:, 16] > 0
    t = lapmix(lsf - ref - fit['bias'], fit['scale']).sum(1)
    return np.where(ber, t + np.log(1e-3), t)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('keyed')
    ap.add_argument('align')
    ap.add_argument('track')
    ap.add_argument('out')
    ap.add_argument('--delta-ms', type=float, default=-1.0)
    ap.add_argument('--roles', default='v1,v0,2,3,2')
    ap.add_argument('--fit', default=None, help='JSON with per-dimension bias and scale (Hz); fitted here if absent')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--null-reps', type=int, default=50)
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--min-frames', type=int, default=2)
    ap.add_argument('--shift-groups', type=float, default=0.0,
                    help='null run: move the reference by this many 1.2 s groups (truth absent)')
    a = ap.parse_args()
    K = load_keyed(a.keyed)
    lags = Lags(a.align)
    T = RefTrack(a.track)
    roles = a.roles.split(',')

    # groups: accepted, complete, every slot aligned at one lag
    todo = []
    for i, c in enumerate(K['counters']):
        if not (K['accepted'][i] and K['present'][i].all()):
            continue
        base = (int(c) - K['first'])*60
        Ls = [lags.at(base + s) for s in (0, 30, 59)]
        if np.isnan(Ls).any() or max(Ls) - min(Ls) > 0.003:
            continue
        L = Ls[1]
        q = [(K['t0'] + (base + s)*0.02 + L + a.shift_groups*1.2 - T.t0)*T.rate + a.delta_ms*32 for s in range(60)]
        ref = [T.get(x) for x in q]
        if any(r is None for r in ref):
            continue
        todo.append((i, int(c), L, np.array(ref, np.float64)))
    todo = todo[:a.groups]
    print('groups to label:', len(todo), flush=True)

    # per-dimension bias and scale from exact role-0 words (decoded with roles 2-3 erased)
    if a.fit and Path(a.fit).exists():
        fj = json.loads(Path(a.fit).read_text())
        fit = dict(bias=np.array(fj['bias']), scale=np.array(fj['scale']))
    else:
        res = []
        for i, c, L, ref in todo:
            fr, _ = group_frames(K['du'][i], K['ks'][i])
            good = np.zeros(60, bool)
            good[0::4] = good[1::4] = True
            real, _ = sweep(fr, good, [])
            for s in range(0, 60, 4):
                if s in real and is_acelp(fr[s, 0]):
                    res.append(real[s] - ref[s])
        res = np.array(res)
        bias = np.median(res, 0)
        scale = np.median(np.abs(res - bias), 0)/np.log(2)
        fit = dict(bias=bias, scale=scale)
        if a.fit:
            Path(a.fit).write_text(json.dumps(dict(bias=bias.tolist(), scale=scale.tolist(), n=len(res)), indent=1))
        print('fit from', len(res), 'role-0 frames; bias', bias.round(0), 'scale', scale.round(0), flush=True)

    rec = []
    t0 = time.time()
    for gi, (i, c, L, ref) in enumerate(todo):
        fr, cipher = group_frames(K['du'][i], K['ks'][i])
        ks = K['ks'][i]
        good = np.zeros(60, bool)
        good[0::4] = good[1::4] = True
        # group fit: role-0 ACELP frames against the reference
        real0, _ = sweep(fr, good, [])
        d0 = [np.abs(real0[s] - ref[s] - fit['bias']).mean() for s in range(0, 60, 4) if s in real0 and is_acelp(fr[s, 0])]
        gfit = float(np.median(d0)) if d0 else np.nan
        labelled = {}
        for code in roles:
            val = code.startswith('v')
            r = int(code[-1])
            slots = [s for s in range(r, 60, 4) if is_acelp(fr[s, 0])]
            if len(slots) < a.min_frames:
                continue
            rf = fr.copy()
            g2 = good.copy()
            for rr, key in labelled.items():          # labelled hidden roles decoded with their label
                g2[rr::4] = True
            for rr in (2, 3):
                if rr in labelled or rr == r:
                    continue
            if not val:
                for s in range(r, 60, 4):             # unknown bytes from the neighbour exact word
                    nb = neighbour(r, s)
                    rf[s, 1 + KEYED] = fr[nb, 1 + KEYED]
                for rr, key in labelled.items():
                    if rr != r:
                        for s in range(rr, 60, 4):
                            nb = neighbour(rr, s)
                            rf[s, 1 + KEYED] = fr[nb, 1 + KEYED]
                            rf[s, 1] = cipher[s, 1] ^ key[0]
                            rf[s, 4] = cipher[s, 4] ^ key[1]
            g2[r::4] = True
            c0 = cipher[slots, 1].astype(int)
            c1 = cipher[slots, 4].astype(int)
            truth = (int(ks[11*r]), int(ks[11*r + 1])) if val else (-1, -1)
            best = None
            for rnd in range(a.rounds):
                _, tables = sweep(rf, g2, slots)
                tabs = [frame_table(tables[s], ref[s], fit) for s in slots]
                S = key_scores(tabs, c0, c1)
                k0, k1 = np.unravel_index(int(np.argmax(S)), S.shape)
                best = (int(k0), int(k1))
                rf[slots, 1] = (c0 ^ best[0]).astype(np.uint8)
                rf[slots, 4] = (c1 ^ best[1]).astype(np.uint8)
            KK = (V[:, None] << 8) | V[None, :]
            key16 = (best[0] << 8) | best[1]
            flips = np.array([S[best] - S[((KK >> b) & 1) != ((key16 >> b) & 1)].max() for b in range(16)])
            ix = ((c0 ^ best[0]) << 8) | (c1 ^ best[1])
            ber_rate = float(np.mean([tables[s][v, 16] > 0 for s, v in zip(slots, ix)]))
            inv_rate = float(np.mean([tables[s][v, 17] > 0 for s, v in zip(slots, ix)]))
            base_inv = float(np.mean([(tables[s][:, 17] > 0).mean() for s in slots]))
            flat = np.sort(S.ravel())
            margin = flat[-1] - flat[-2]
            j0m = S.max(1)
            o = np.argsort(-j0m)
            n = len(slots)
            rng = np.random.default_rng(c*8 + r)
            null = np.array([key_scores(tabs, c0 ^ rng.integers(0, 256, n), c1 ^ rng.integers(0, 256, n)).max()
                             for _ in range(a.null_reps)]) if a.null_reps else np.zeros(1)

            def half(ix):
                if not ix:
                    return (-1, -1)
                Sh = key_scores([tabs[q] for q in ix], c0[ix], c1[ix])
                return tuple(int(x) for x in np.unravel_index(int(np.argmax(Sh)), Sh.shape))
            ev, od = half(list(range(0, n, 2))), half(list(range(1, n, 2)))
            rec.append(dict(counter=c, role=r, val=val, k0=best[0], k1=best[1], t0=truth[0], t1=truth[1],
                            nframes=n, smax=float(flat[-1]), margin=float(margin),
                            j0_margin=float(j0m[o[0]] - j0m[o[1]]), j0_best=int(o[0]),
                            null_max=float(null.max()), ev0=ev[0], ev1=ev[1], od0=od[0], od1=od[1],
                            truth_score=float(S[truth]) if val else np.nan,
                            truth_rank=int((S.ravel() > S[truth]).sum()) if val else -1,
                            gfit=gfit, lag=L, flips=flips, ber_rate=ber_rate, inv_rate=inv_rate,
                            base_inv=base_inv, shift=a.shift_groups,
                            modes=np.pad(fr[slots, 0], (0, 15 - n)).astype(np.uint8)))
            if not val:
                labelled[r] = best
        if (gi + 1) % 10 == 0:
            v = [x for x in rec if x['val']]
            ok = sum(1 for x in v if (x['k0'], x['k1']) == (x['t0'], x['t1']))
            print(f'{gi+1} groups {time.time()-t0:.0f}s  validation exact {ok}/{len(v)}', flush=True)
    np.savez_compressed(a.out, **{k: np.array([x[k] for x in rec]) for k in rec[0]},
                        bias=fit['bias'], scale=fit['scale'])
    v = [x for x in rec if x['val']]
    ok = sum(1 for x in v if (x['k0'], x['k1']) == (x['t0'], x['t1']))
    print('done', len(rec), 'records; validation exact', ok, '/', len(v))


if __name__ == '__main__':
    main()
