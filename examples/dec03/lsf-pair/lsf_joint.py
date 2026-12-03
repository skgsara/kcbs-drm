#!/usr/bin/env python3
"""Exhaustive joint (j0, j1) LSF key-byte search for a hidden ACELP role (development).

    python examples/dec03/lsf-pair/lsf_joint.py syn SYN.npz OUT.npz --roles 2,3 [--groups N]
    python examples/dec03/lsf-pair/lsf_joint.py dev DEVSET.npz OUT.npz --roles 1 --min-acelp 0.5 [--exclude-cap C]

Per group and role, the stock decoder with the lsf_sweep.py hook decodes the group as a live receiver
would (role 0 exact; role 1 j0-j4 exact, late bytes copied from the role-0 word before; the solved
role's unknown bytes copied from the nearest exact word; a role not yet solved erased, a solved role
decoded with its chosen bytes) and, at each of the role's ACELP frames, dequantises the LSF vector
for all 65,536 plaintext pairs (p0, p1) from the frame's real state.

Per frame, a log-likelihood-ratio table over (p0, p1):
  valid   BER_detect raised by the LSF decoder: log 1e-3
  anchor  per-dimension Laplace mixture of the LSF change to the nearest exact ACELP frame (role 0 or
          role 1) on each side within 3 frames, scales per lag fitted on DEV exact pairs
  order   pre-sort inversions present or not, against the frame's own rate over all pairs and a
          rate of 0.05 for true vectors
A key (k0, k1) scores the sum over frames of the table at (c0 ^ k0, c1 ^ k1); all 65,536 keys are
scored. Two rounds: the second decodes the role with its first-round key in place.

Saved per group and role: best key, the best key with each of the 16 key bits flipped (re-optimised:
the flip margin), the j0 byte maximised over j1, a 100-replicate per-frame random-mask null, the
even/odd split-half keys, and the truth (never used by the search).

v2 options, all off by default (v1 is the file at a111459; with the defaults this file behaves the same):
  --prior DEV.npz ...  j0/j1 plaintext prior per coder family in the table
  --combine-w W        pick from the chain top-K by chain + W * table score
  --rerank MODEL.pkl   pick from the chain top-K by rerank.py's learned model; saves its softmax
                       confidence (conf) and the v1 pick (v1_k0, v1_k1)
  --save-cands PATH    save every top-K candidate's decoded chain and per-frame table entries
"""
import argparse
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from lsf_solve import KEYED, acelp, fit_scales, lap, load_groups, neighbour  # noqa: E402
from lsf_sweep import sweep  # noqa: E402

V = np.arange(256)
P_INV_TRUE = 0.05


def family(m):
    m = int(m)
    return 'G' if 0x50 <= m <= 0x53 or 0x98 <= m <= 0x9b else 'V' if 0x58 <= m <= 0x5b else \
        'T' if 0x60 <= m <= 0x63 else 'I' if 0x70 <= m <= 0x77 else 'O'


def train_prior(paths):
    """Log P(plaintext j0) + log P(plaintext j1) per coder family, as a (65536,) table, from exact DEV words."""
    sys.path.insert(0, str(ROOT/'scripts'))
    from group_key_audit import group_words
    c = {}
    for path in paths:
        z = np.load(path)
        for g in np.flatnonzero(z['accepted']):
            m, pl = group_words(z['du'][g])
            ks = z['ks'][g]
            for s in range(60):
                if s % 4 == 0:
                    p0, p1 = pl[s, 0] ^ ks[0], pl[s, 3] ^ ks[1]
                elif s % 4 == 1:
                    p0, p1 = pl[s, 0] ^ ks[11], pl[s, 3] ^ ks[12]
                else:
                    continue
                h = c.setdefault(family(m[s]), np.ones((2, 256)))
                h[0, p0] += 1
                h[1, p1] += 1
    out = {}
    for f, h in c.items():
        lp = np.log(h/h.sum(1, keepdims=True)) - np.log(1/256)
        out[f] = (lp[0][:, None] + lp[1][None, :]).ravel()
    return out


PRIOR = None


def frame_table(T, anchors, scales, fam=None):
    lsf, ber, inv = T[:, :16].astype(np.float64), T[:, 16] > 0, T[:, 17] > 0
    t = np.where(ber, np.log(1e-3), 0.0)
    if PRIOR is not None and fam in PRIOR:
        t = t + PRIOR[fam]
    for lag, a in anchors:
        t += lap(lsf - a, scales[lag]).sum(1)
    q = min(max(inv.mean(), 1e-3), 0.999)
    t += np.where(inv, np.log(P_INV_TRUE/q), np.log((1 - P_INV_TRUE)/(1 - q)))
    return t


def chain_score(real, frames_good, scales, tabs, slots, c0, c1, key):
    """Log-density of the decoded LSF chain of a group under one key for the solved role."""
    fr = sorted(f for f in real if frames_good[f])
    sc = 0.0
    for u, w in zip(fr[:-1], fr[1:]):
        if w - u <= 3:
            sc += lap(real[w].astype(np.float64) - real[u], scales[w - u]).sum()
    for t, s, a, b in zip(tabs, slots, c0, c1):
        sc += t[((a ^ key[0]) << 8) | (b ^ key[1])] * 0      # own-frame anchors are inside the chain already
    return sc


def key_scores(tabs, c0, c1):
    S = np.zeros((256, 256))
    for t, a, b in zip(tabs, c0, c1):
        S += t[((a ^ V)[:, None] << 8) | (b ^ V)[None, :]]
    return S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=('syn', 'dev', 'synr1'))
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--roles', default='2,3')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--skip', type=int, default=0)
    ap.add_argument('--min-acelp', type=float, default=0.5)
    ap.add_argument('--devvals', default=str(ROOT/'work/devsets/devvals.npz'))
    ap.add_argument('--exclude-gids', default='', help='devvals group ids to leave out of the density fit')
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--null-reps', type=int, default=100)
    ap.add_argument('--chain-k', type=int, default=32, help='re-score the top K keys by a full-group decoded LSF chain (0: off)')
    ap.add_argument('--combine-w', type=float, default=0.0, help='pick from the chain top-K by chain + w * table score (v1: 0)')
    ap.add_argument('--prior', nargs='*', default=None, help='DEV npz files for a j0/j1 plaintext prior per coder family (v2 experiment; off by default)')
    ap.add_argument('--rerank', default=None, help='rerank.py model: pick from the chain top-K by the learned re-ranker and save its softmax confidence (v2; off by default)')
    ap.add_argument('--save-cands', default=None, help='also save every chain top-K candidate\'s decoded LSF chain and per-frame table entries (v2 re-ranker data; off by default)')
    a = ap.parse_args()
    roles = [int(r) for r in a.roles.split(',')]
    ex = [int(x) for x in a.exclude_gids.split(',') if x] if ',' in a.exclude_gids or a.exclude_gids.isdigit() else []
    if a.exclude_gids and ':' in a.exclude_gids:
        lo, hi = (int(x) for x in a.exclude_gids.split(':'))
        ex = list(range(lo, hi))
    scales = fit_scales(a.devvals, ex)
    global PRIOR
    if a.prior:
        PRIOR = train_prior(a.prior)
    model = None
    if a.rerank:
        import pickle
        from rerank import rank
        with open(a.rerank, 'rb') as fh:
            model = pickle.load(fh)
    groups = load_groups(a.mode, a.src, a)
    rec = []
    cands = []
    t0 = time.time()
    for gi, G in enumerate(groups):
        fr = G['frames'].copy()
        known = G['known']
        good = np.zeros(60, bool)
        good[0::4] = True
        good[1::4] = True
        if 1 not in roles:
            for s in range(1, 60, 4):
                for jj in range(11):
                    if not known[s, jj]:
                        fr[s, 1 + KEYED[jj]] = fr[s-1, 1 + KEYED[jj]]
        for r in roles:
            rf = fr.copy()
            for s in range(r, 60, 4):
                nb = neighbour(r, s)
                for jj in range(11):
                    if not known[s, jj]:
                        rf[s, 1 + KEYED[jj]] = fr[nb, 1 + KEYED[jj]]
            g2 = good.copy()
            g2[r::4] = True
            slots = [s for s in range(r, 60, 4) if acelp(fr[s, 0])]
            c0 = G['frames'][slots, 1].astype(int)
            c1 = G['frames'][slots, 4].astype(int)
            exact = good & (np.arange(60) % 4 != r) & (np.arange(60) % 4 < 2)
            best = None
            for rnd in range(a.rounds):
                if not slots:
                    break
                real, tables = sweep(rf, g2, slots)
                tabs = []
                for s in slots:
                    anchors = []
                    for sign in (-1, 1):
                        for lag in (1, 2, 3):
                            u = s + sign*lag
                            if 0 <= u < 60 and exact[u]:
                                if acelp(fr[u, 0]) and u in real:
                                    anchors.append((lag, real[u]))
                                break
                    tabs.append(frame_table(tables[s], anchors, scales, family(fr[s, 0])))
                S = key_scores(tabs, c0, c1)
                k0, k1 = np.unravel_index(int(np.argmax(S)), S.shape)
                best = (int(k0), int(k1))
                if a.chain_k and rnd == a.rounds - 1:
                    top = np.argsort(-S.ravel())[:a.chain_k]
                    chain = []
                    cand_real = np.full((len(top), 60, 16), np.nan, np.float32)
                    for ci, key in enumerate(top):
                        kk = (int(key) >> 8, int(key) & 255)
                        trial = rf.copy()
                        trial[slots, 1] = (c0 ^ kk[0]).astype(np.uint8)
                        trial[slots, 4] = (c1 ^ kk[1]).astype(np.uint8)
                        real_k, _ = sweep(trial, g2, [])
                        for f_, v_ in real_k.items():
                            if 0 <= f_ < 60:
                                cand_real[ci, f_] = v_
                        order_valid = sum(np.log(1e-3) if tables[s_][((a_ ^ kk[0]) << 8) | (b_ ^ kk[1]), 16] > 0 else 0.0
                                          for s_, a_, b_ in zip(slots, c0, c1))
                        chain.append(chain_score(real_k, g2, scales, tabs, slots, c0, c1, kk) + order_valid)
                    chain = np.array(chain)
                    oc = np.argsort(-chain) if a.combine_w == 0 else np.argsort(-(chain + a.combine_w*S.ravel()[top]), kind='stable')
                    best = (int(top[oc[0]]) >> 8, int(top[oc[0]]) & 255)
                    chain_margin = chain[oc[0]] - chain[oc[1]] if len(oc) > 1 else np.inf
                    v1_best = best
                    conf = np.nan
                    if model is not None:
                        idx = [((c0 ^ (int(k_) >> 8)) << 8) | (c1 ^ (int(k_) & 255)) for k_ in top]
                        ber_k = np.array([[tables[s_][ix[i_], 16] > 0 for i_, s_ in enumerate(slots)] for ix in idx])
                        inv_k = np.array([[tables[s_][ix[i_], 17] > 0 for i_, s_ in enumerate(slots)] for ix in idx])
                        _, pk = rank(model, top, S.ravel()[top], chain, cand_real, ber_k, inv_k, slots, fr[:, 0], g2, c0, c1)
                        bi = int(np.argmax(pk))
                        best = (int(top[bi]) >> 8, int(top[bi]) & 255)
                        conf = float(pk[bi])
                    truth_rank = np.flatnonzero(top == (int(G['ks'][11*r]) << 8 | int(G['ks'][11*r + 1])))
                    chain_truth_in_top = len(truth_rank) > 0
                rf[slots, 1] = (c0 ^ best[0]).astype(np.uint8)
                rf[slots, 4] = (c1 ^ best[1]).astype(np.uint8)
            if best is None:
                continue
            smax = S[best[0], best[1]]
            flips = []
            K = (V[:, None] << 8) | V[None, :]
            key16 = (best[0] << 8) | best[1]
            for b in range(16):
                other = ((K >> b) & 1) != ((key16 >> b) & 1)
                flips.append(smax - S[other].max())
            j0_marg = S.max(1)
            o = np.argsort(-j0_marg)
            rng = np.random.default_rng(G['gid']*8 + r)
            n = len(slots)
            null = np.array([key_scores(tabs, c0 ^ rng.integers(0, 256, n), c1 ^ rng.integers(0, 256, n)).max()
                             for _ in range(a.null_reps)])
            ev, od = list(range(0, n, 2)), list(range(1, n, 2))
            def half(ix):
                if not ix:
                    return (-1, -1)
                Sh = key_scores([tabs[i] for i in ix], c0[ix], c1[ix])
                return tuple(int(x) for x in np.unravel_index(int(np.argmax(Sh)), Sh.shape))
            rec.append(dict(gid=G['gid'], role=r, k0=best[0], k1=best[1],
                            t0=int(G['ks'][11*r]), t1=int(G['ks'][11*r + 1]), nframes=n, smax=smax,
                            null_max=null.max(), null_q95=np.quantile(null, 0.95), flips=np.array(flips),
                            j0_marg_best=int(o[0]), j0_marg_margin=j0_marg[o[0]] - j0_marg[o[1]],
                            ev=np.array(half(ev)), od=np.array(half(od)),
                            truth_score=S[int(G['ks'][11*r]), int(G['ks'][11*r + 1])],
                            table_best=int(np.argmax(S)), chain_margin=chain_margin if a.chain_k else np.nan,
                            truth_in_top=chain_truth_in_top if a.chain_k else False,
                            top_keys=np.pad(top, (0, max(0, 32 - len(top))), constant_values=-1)[:32] if a.chain_k else np.full(32, -1),
                            top_S=np.pad(S.ravel()[top], (0, max(0, 32 - len(top))))[:32] if a.chain_k else np.zeros(32),
                            top_chain=np.pad(chain, (0, max(0, 32 - len(chain))))[:32] if a.chain_k else np.zeros(32),
                            conf=conf if a.chain_k else np.nan,
                            v1_k0=v1_best[0] if a.chain_k else best[0], v1_k1=v1_best[1] if a.chain_k else best[1]))
            if a.save_cands and a.chain_k:
                idx = [((c0 ^ (int(k_) >> 8)) << 8) | (c1 ^ (int(k_) & 255)) for k_ in top]
                cands.append(dict(gid=G['gid'], role=r, top=top.astype(np.int32), real=cand_real,
                                  tab=np.array([[tabs[i][ix[i]] for i in range(n)] for ix in idx], np.float32),
                                  ber=np.array([[tables[s_][ix[i], 16] > 0 for i, s_ in enumerate(slots)] for ix in idx]),
                                  inv=np.array([[tables[s_][ix[i], 17] > 0 for i, s_ in enumerate(slots)] for ix in idx]),
                                  slots=np.array(slots, np.int32), modes=fr[:, 0].copy(), good=g2.copy(),
                                  truth=(int(G['ks'][11*r]) << 8) | int(G['ks'][11*r + 1])))
            fr = rf
            good[r::4] = True
        if (gi + 1) % 20 == 0:
            print(gi + 1, f'{time.time()-t0:.0f}s', flush=True)
    np.savez_compressed(a.out, **{k: np.array([x[k] for x in rec]) for k in rec[0]})
    if a.save_cands:
        import pickle
        with open(a.save_cands, 'wb') as fh:
            pickle.dump(cands, fh, protocol=4)


if __name__ == '__main__':
    main()
