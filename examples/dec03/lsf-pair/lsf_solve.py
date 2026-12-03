#!/usr/bin/env python3
"""Joint LSF key-byte solver (j0, j1) for hidden ACELP roles, by alternating decoder-in-the-loop scans.

    python examples/dec03/lsf-pair/lsf_solve.py syn  SYN.npz  OUT.npz --roles 2 [--groups N]
    python examples/dec03/lsf-pair/lsf_solve.py dev  DEVSET.npz OUT.npz --roles 1 --min-acelp 0.5 [--groups N]

Input groups carry (60, 33) frames, the true key (for scoring only) and which keyed bytes the receiver
knows: role 0 all, role 1 j0-j4 (live condition). In 'dev' mode role 1 j0-j4 are pseudo-hidden too
(the role-2 proxy on real broadcast). Unknown bytes of the solved role start as copies of the nearest
exact word (role 1 and 2: the word before; role 3: the role-0 word after).

Per role, four scans: j0 (j1 at its fill), j1 given j0, j0 given j1, j1 given j0. A scan feeds the
group with the solved role's frames erased (the fed state never depends on a hypothesis or on truth),
and at each of the role's ACELP frames evaluates the 256 plaintext values of the byte from that state,
the frame's other unknown bytes at the current hypothesis. Each frame gives a table of log-likelihood
ratios over plaintext (decoder flags; per-dimension Laplace mixtures of the end-frame LSF against the
nearest exact ACELP frame on each side within 3 frames, scales per lag fitted on DEV exact pairs); a
key's score is the sum of its frames' table entries at cipher ^ key. Saved per group and role: the
final key bytes, both conditional key tables, a per-frame random-mask null (100 replicates) and the
even/odd split-half keys, for calibration offline. Truth is stored but never used by the solver.
"""
import argparse
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
import mask_method_params as P  # noqa: E402

KEYED = np.arange(0, 32, 3)
V = np.arange(256)


def acelp(m):
    return (m >= 0x50) & (m < 0xa0)


def fit_scales(devvals, exclude_gids=()):
    z = np.load(devvals)
    v, m, good, gid = z['vals'], z['mode'], z['good'], z['gid']
    slot = np.arange(len(m)) % 60
    use = ~np.isin(gid, np.asarray(list(exclude_gids), int))
    r0 = np.flatnonzero(use & good & (slot % 4 == 0) & acelp(m))
    r1 = r0 + 1
    ok = good[r1] & acelp(m[r1])
    s1 = np.median(np.abs(v[r1[ok], :16] - v[r0[ok], :16]), 0)/np.log(2)
    r3 = r1 + 3
    ok3 = ok & (r3 < len(m))
    ok3[ok3] &= good[r3[ok3]] & acelp(m[r3[ok3]]) & (gid[r3[ok3]] == gid[r1[ok3]])
    s3 = np.median(np.abs(v[r3[ok3], :16] - v[r1[ok3], :16]), 0)/np.log(2)
    return {1: s1, 2: np.sqrt(s1*s3), 3: s3}


def lap(d, scale, w=0.85, broad=1500.0):
    p = w*np.exp(-np.abs(d)/scale)/(2*scale) + (1-w)*np.exp(-np.abs(d)/broad)/(2*broad)
    return np.log(p) - np.log(1/6400)


def load_groups(mode, path, a):
    """List of dicts: frames (60,33) with known plaintext and cipher elsewhere, known (60,11), ks44 (truth)."""
    out = []
    if mode == 'synr1':
        # synthetic groups in the DEV proxy geometry: role 1 pseudo-hidden, only role 0 known
        z = np.load(path)
        for g in range(a.skip, min(len(z['plain']), a.skip + a.groups)):
            plain, cipher = z['plain'][g], z['cipher'][g]
            known = np.zeros((60, 11), bool)
            known[0::4] = True
            fr = cipher.copy()
            fr[0::4] = plain[0::4]
            out.append(dict(gid=g, frames=fr, known=known, plain=plain, ks=z['ks'][g]))
        return out
    if mode == 'syn':
        z = np.load(path)
        for g in range(a.skip, min(len(z['plain']), a.skip + a.groups)):
            plain, cipher = z['plain'][g], z['cipher'][g]
            known = np.zeros((60, 11), bool)
            known[0::4] = True
            known[1::4, :5] = True
            known[3::4, 10] = True                 # role 3 j10 is clear on air
            fr = np.where(np.isin(np.arange(33)[None, :], 1 + KEYED), cipher, plain)
            for s in range(60):
                for j in range(11):
                    if known[s, j]:
                        fr[s, 1 + KEYED[j]] = plain[s, 1 + KEYED[j]]
            out.append(dict(gid=g, frames=fr, known=known, plain=plain, ks=z['ks'][g]))
    else:
        sys.path.insert(0, str(ROOT/'scripts'))
        from group_key_audit import group_words
        z = np.load(path)
        sel = np.flatnonzero(z['accepted'] & (z['acelp'].mean(1) >= a.min_acelp))[a.skip:a.skip + a.groups]
        for g in sel:
            modes, payload = group_words(z['du'][g])
            ks = z['ks'][g]
            fr = np.concatenate([modes[:, None], payload], 1)
            plain = fr.copy()
            plain[0::4, 1 + KEYED] ^= ks[:11]
            plain[1::4, 1 + KEYED[:5]] ^= ks[11:16]
            known = np.zeros((60, 11), bool)
            known[0::4] = True                       # role 1 pseudo-hidden: nothing known
            fr = plain.copy()
            fr[1::4, 1 + KEYED[:5]] = payload[1::4, KEYED[:5]]   # back to cipher
            ks44 = np.zeros(44, np.uint8)
            ks44[:16] = ks
            out.append(dict(gid=int(g), frames=fr, known=known, plain=plain, ks=ks44))
    return out


def neighbour(role, s):
    return {0: s + 1, 1: s - 1, 2: s - 1, 3: s + 1}[role] if 0 <= {0: s + 1, 1: s - 1, 2: s - 1, 3: s + 1}[role] < 60 else s - 1


def scan(dec, base, good_fed, role, j, scales):
    """Per-frame plaintext tables (n, 256) for byte j of `role` and the frame slots used."""
    col = 1 + KEYED[j]
    modes = base[:, 0]
    lsf = np.zeros((60, 16))
    tables, slots = [], []
    dec.reset(P.RATE)
    cand_lsf = {}
    for s in range(60):
        if s % 4 == role and acelp(modes[s]):
            cand = np.repeat(base[s][None, None], 256, 0)
            cand[:, 0, col] = V.astype(np.uint8)
            res = dec.eval(cand, np.ones((256, 1), bool))
            L = P.parse_logs(res.pcm.reshape(256, -1))
            bad = (res.diag['bfi_out'][:, 0] != 0) | (res.diag['ber_detect'][:, 0] != 0)
            cand_lsf[s] = (L['vals'][:, :16].astype(np.float64), bad)
        pcm, _ = dec.feed(base[s:s+1], good_fed[s:s+1])
        lsf[s] = P.parse_logs(pcm)['vals'][0, :16]
    exact = good_fed & (np.arange(60) % 4 != role)
    for s, (L, bad) in cand_lsf.items():
        t = np.where(bad, np.log(1e-3), 0.0)
        for sign in (-1, 1):
            for lag in (1, 2, 3):
                u = s + sign*lag
                if 0 <= u < 60 and exact[u] and u % 4 in (0, 1):
                    if acelp(modes[u]):
                        d = (L - lsf[u]) if sign < 0 else (lsf[u] - L)
                        t = t + lap(d, scales[lag]).sum(1)
                    break
        tables.append(t)
        slots.append(s)
    return np.array(tables), np.array(slots, int)


def key_table(T, cph):
    return T[np.arange(len(T))[:, None], cph[:, None] ^ V[None, :]].sum(0)


def stats(T, cph, seed, reps=100):
    score = key_table(T, cph)
    rng = np.random.default_rng(seed)
    null = np.array([key_table(T, cph ^ rng.integers(0, 256, len(cph))).max() for _ in range(reps)])
    ev, od = np.arange(0, len(T), 2), np.arange(1, len(T), 2)
    kev = int(np.argmax(key_table(T[ev], cph[ev]))) if len(ev) else -1
    kod = int(np.argmax(key_table(T[od], cph[od]))) if len(od) else -1
    return score, null, kev, kod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=('syn', 'dev'))
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--roles', default='2')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--skip', type=int, default=0)
    ap.add_argument('--min-acelp', type=float, default=0.5)
    ap.add_argument('--devvals', default=str(ROOT/'work/devsets/devvals.npz'))
    ap.add_argument('--rounds', type=int, default=2)
    a = ap.parse_args()
    roles = [int(r) for r in a.roles.split(',')]
    groups = load_groups(a.mode, a.src, a)
    scales = fit_scales(a.devvals)
    dec = P.open_decoder(jobs=1)
    rec = []
    t0 = time.time()
    for gi, G in enumerate(groups):
        fr = G['frames'].copy()
        known = G['known']
        good_fed = np.zeros(60, bool)
        good_fed[0::4] = True
        good_fed[1::4] = True
        # role-1 late bytes copied from the preceding role-0 word (live listener)
        for s in range(1, 60, 4):
            for jj in range(11):
                if not known[s, jj] and 1 not in roles:
                    fr[s, 1 + KEYED[jj]] = fr[s-1, 1 + KEYED[jj]]
        for r in roles:
            rf = fr.copy()
            for s in range(r, 60, 4):
                nb = neighbour(r, s)
                for jj in range(11):
                    if not known[s, jj]:
                        rf[s, 1 + KEYED[jj]] = fr[nb, 1 + KEYED[jj]]
            fed = good_fed.copy()
            fed[r::4] = False
            cipher = {jj: G['frames'][r::4, 1 + KEYED[jj]].astype(int) for jj in (0, 1)}
            hyp = {}
            hist = []
            for rnd in range(a.rounds):
                for jj in (0, 1):
                    T, slots = scan(dec, rf, fed, r, jj, scales)
                    if len(T) == 0:
                        break
                    cph = G['frames'][slots, 1 + KEYED[jj]].astype(int)
                    score = key_table(T, cph)
                    k = int(np.argmax(score))
                    hyp[jj] = k
                    hist.append((rnd, jj, k))
                    rf[r::4, 1 + KEYED[jj]] = (cipher[jj] ^ k).astype(np.uint8)
                    if rnd == a.rounds - 1:
                        sc, null, kev, kod = stats(T, cph, seed=G['gid']*16 + r*2 + jj)
                        rec.append(dict(gid=G['gid'], role=r, j=jj, key=k, truth=int(G['ks'][11*r + jj]),
                                        score=sc.astype(np.float32), null=null.astype(np.float32), kev=kev, kod=kod,
                                        nframes=len(T), history=np.array(hist)))
            # role r's frames now carry the hypothesis; later roles see them decoded
            fr = rf
            good_fed[r::4] = True
        if (gi + 1) % 10 == 0:
            print(gi + 1, f'{time.time()-t0:.0f}s', flush=True)
    keys = rec[0].keys() if rec else []
    np.savez_compressed(a.out, **{k: np.array([x[k] for x in rec], dtype=object if k == 'history' else None) for k in keys})


if __name__ == '__main__':
    main()
