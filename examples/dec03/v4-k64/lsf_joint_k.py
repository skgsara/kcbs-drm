#!/usr/bin/env python3
"""K-parameterised copy of examples/dec03/lsf-pair/lsf_joint.py (v4-k64 development; the frozen file is untouched).

    python examples/dec03/v4-k64/lsf_joint_k.py syn SYN.npz OUT.npz --roles 2,3 --chain-k 64 --rerank MODEL.pkl \
        [--emulate-k 32 --emulate-out OUT32.npz [--emulate-cands CANDS32.pkl]] [--save-cands CANDS.pkl]
    python examples/dec03/v4-k64/lsf_joint_k.py dev DEVSET.npz OUT.npz --roles 1 --exclude-gids LO:HI --save-cands C.pkl

The search is the frozen lsf_joint.py search, statement for statement, with the per-role body moved into
solve_role() so that it can be run a second time for the K' emulation track (below). With --chain-k 32 and --no-extra the
output npz (and the --save-cands pickle) are byte-identical to the frozen file's (see setup.json).

What differs from the frozen file:
  * the saved top_keys / top_S / top_chain rows are max(32, K) wide (the frozen file truncates them to 32);
  * extra per-record arrays, all prefixed x_ (left out with --no-extra):
      x_K            the chain K of the run
      x_top_rank     table rank (position in argsort(-S), the order the frozen code takes its top-K from) of each
                     saved candidate; candidate i of top_keys has table rank i, -1 past K
      x_top_util     the re-ranker's utility (F @ w) of each candidate; NaN without --rerank or past K
      x_top_p        the re-ranker's softmax over the K candidates; NaN without --rerank or past K
      x_pick_rank    table rank of the final pick; x_v1_rank: table rank of the v1 (chain) pick
      x_truth_rank   position of the true key in argsort(-S) over all 65,536 keys (same ordering as top_keys,
                     so the truth is in the chain top-K iff x_truth_rank < K)
      x_truth_ngt    keys with S strictly above the truth's; x_truth_nge: keys with S >= the truth's (ties incl.)
                     (the x_truth_ fields use G['ks'], the truth of syn/dev/synr1 inputs; they mean nothing on live
                     inputs, whose key stream is unknown)
    and, with --emulate-k K' (K' < K), the exact result a run with --chain-k K' would have given:
      x_e_k0, x_e_k1, x_e_conf, x_e_v1_k0, x_e_v1_k1, x_e_truth_in_top
      x_e_src        0: restricted from this role's own K search (the group state up to this role is the same in
                        both runs, so the K' search is the first K' candidates by table rank of this one);
                     1: a separate K' search of this role, because an earlier role's K' pick differed from its K pick
                        and so the decoded group state differs (the "K' track", see below)
  * --emulate-out PATH writes the K' run's output in the frozen format (no x_ fields), and --emulate-cands PATH its
    --save-cands pickle, so they can be compared byte for byte with a frozen --chain-k K' run.

Null modes (v4 measure phase; both off by default, and with both off the output is byte-identical to the file
without them, sha256 6e6456ed..., see measure.json "null_regression"):
  --truth-deleted      the role's true key is taken out of the key space, with every key that is LSF-equivalent to it.
                       Equivalence, decided per round from that round's per-frame sweep tables (the decoder's
                       dequantised LSF vector for all 65,536 plaintext pairs at each of the role's ACELP frames, from
                       the frame's real decoder state in that round): key k is equivalent to the truth t iff at every
                       ACELP frame s of the role the 16 LSF values (float32, columns 0-15 of the sweep record) at
                       plaintext (c0_s ^ k0, c1_s ^ k1) equal those at (c0_s ^ t0, c1_s ^ t1) exactly (NaN equal to
                       NaN); BER and pre-sort flags are not compared (x_td_n_flagdiff counts equivalents whose flags
                       differ). The non-ACELP frames of the role never carry the key. The set always holds the truth.
                       Removed keys are never picked in any round (round 1's pick, which sets round 2's decoding state,
                       is the best key outside round 1's set) and are removed from argsort(-S) before the top-K is cut
                       (the remaining keys keep their order, ties included). The flip margins, the j0 marginal,
                       table_best and the even/odd split-half keys of the v1 accept rule are maximised over the
                       remaining keys too; the 100-replicate random-mask null of the v1 rule is unchanged (it never
                       involves the truth). Chain re-score, re-ranker pick and confidence and the v1 rule then run as
                       normal. Extra fields: x_null (1 on a truth-deleted role), x_td_n_equiv / x_td_n_equiv_r1 (keys
                       removed in the last / first round, truth included), x_td_n_flagdiff, and two checks of the
                       table-based decision against full-group decodes of the candidates: x_td_full_eq_slots /
                       x_td_full_eq_all = how many of the top-K candidates decode (whole group, as the chain re-score
                       decodes them) to the same LSF vectors as the truth on all ACELP frames of the role / on every
                       frame of the group (both should be 0), and the converse for the removed keys other than the
                       truth (decoded the same way when there are at most 256 of them, else -1):
                       x_td_removed_not_full_eq_slots / _all = how many of them do NOT decode to the truth's LSF
                       vectors on the role's ACELP frames / on every frame.
  --random-mask-null SEED
                       the role's ciphertext bytes j0, j1 on every frame of the role (all 15 slots r, r+4, ...) are
                       replaced by independent uniform random bytes from default_rng([SEED, gid, role]) before
                       anything else, so no single key unmasks the role; search, chain re-score, re-ranker and accept
                       rules run as normal. t0/t1 stay the original key (meaningless for a masked role). x_null = 2
                       on a masked role; the candidate pickle also holds the masked c0/c1 of the role's ACELP frames
                       (rerank_k.py would read the unmasked ones from the source file).
  --null-roles R,...   the roles a null option applies to (default: every role in --roles). The other roles are solved
                       normally (x_null = 0). E.g. --roles 2,3 --null-roles 3: role 2 normal, role 3 under the null on
                       top of role 2's normal pick; --roles 2 --null-roles 2: role 2 under the null.
  Both work with --chain-k K --emulate-k K': the deleted / masked key space is the same for both tracks, so the K'
  candidates are still the first K' of the K list and a K' track search (x_e_src = 1) applies the same null.

K' emulation. Everything before the chain re-score is independent of K: the two rounds' tables, S, the round-1
pick, the null and the split halves. top = argsort(-S)[:K] is a slice of one full argsort, so the K' run's
candidates are exactly the first K' here. Each candidate's chain score, decoded chain and re-ranker features are
computed from that candidate alone, so they are bitwise the same. The K' v1 pick is argsort(-chain[:K'])[0]
and the K' re-ranker pick and confidence are the softmax of F[:K'] @ w, computed on the K'-row slice exactly as
rerank.rank() does on K' candidates. The only coupling across roles is the solved key: role 3 is decoded on top
of role 2's pick. Where role 2's K' pick differs from its K pick, role 3 is solved again on the K' track (role 2
with its K' pick, chain K'), at the cost of one extra role search for that group.

Frozen docstring follows.

Exhaustive joint (j0, j1) LSF key-byte search for a hidden ACELP role (development).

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

sys.dont_write_bytecode = True          # never write __pycache__ into the frozen examples/dec03/lsf-pair or scripts/

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LSF = ROOT/'examples/dec03/lsf-pair'      # frozen; imported read-only
sys.path.insert(0, str(LSF))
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


def truth_equiv(tables, slots, c0, c1, truth):
    """(65536,) bool over key16 = k0 << 8 | k1: keys whose dequantised LSF vector equals the truth's at every ACELP
    frame of the role (exact float32 equality of the 16 LSF values, NaN == NaN), from one round's sweep tables; and the
    subset of those whose BER or pre-sort-inversion flag differs from the truth's at some frame."""
    eq = np.ones(65536, bool)
    flag = np.zeros(65536, bool)
    ar = np.arange(65536)
    for s, a_, b_ in zip(slots, c0, c1):
        cs = (int(a_) << 8) | int(b_)
        T = tables[s]
        perm = ar ^ cs                       # plaintext index of each key16 at this frame
        L, ref = T[perm, :16], T[truth ^ cs, :16]
        eq &= np.all((L == ref) | (np.isnan(L) & np.isnan(ref)), axis=1)
        flag |= ((T[perm, 16] > 0) != (T[truth ^ cs, 16] > 0)) | ((T[perm, 17] > 0) != (T[truth ^ cs, 17] > 0))
    return eq, eq & flag


def decode_real(rf, g2, slots, c0, c1, key):
    """(60, 16) decoded LSF of the whole group with key16 `key` on the role's ACELP frames, exactly as the chain
    re-score decodes a candidate (NaN where a frame has no LSF record)."""
    trial = rf.copy()
    trial[slots, 1] = (c0 ^ (key >> 8)).astype(np.uint8)
    trial[slots, 4] = (c1 ^ (key & 255)).astype(np.uint8)
    real_k, _ = sweep(trial, g2, [])
    out = np.full((60, 16), np.nan, np.float32)
    for f_, v_ in real_k.items():
        if 0 <= f_ < 60:
            out[f_] = v_
    return out


def random_mask(G, roles, seed):
    """--random-mask-null: a copy of group G with the ciphertext bytes j0, j1 (columns 1, 4) of every frame of each
    given role replaced by independent uniform random bytes from default_rng([seed, gid, role])."""
    G = dict(G)
    fr = G['frames'].copy()
    for r in sorted(roles):
        rng = np.random.default_rng([int(seed), int(G['gid']), int(r)])
        m = rng.integers(0, 256, (len(range(r, 60, 4)), 2))
        fr[r::4, 1] = m[:, 0]
        fr[r::4, 4] = m[:, 1]
    G['frames'] = fr
    return G


def pick_from(top, chain, S_top, combine_w, F, model, k):
    """The frozen pick rule on the first k candidates (by table rank): (v1 index, chain margin, final index, conf,
    utilities, probabilities). Called with k = K this is the frozen computation; with k = K' < K it is what a
    --chain-k K' run computes, on arrays that are bitwise the K' run's."""
    ch = chain[:k]
    oc = np.argsort(-ch) if combine_w == 0 else np.argsort(-(ch + combine_w*S_top[:k]), kind='stable')
    v1i = int(oc[0])
    margin = ch[oc[0]] - ch[oc[1]] if len(oc) > 1 else np.inf
    if F is None:
        return v1i, margin, v1i, np.nan, None, None
    from rerank_k import rank_from_F
    s, pk = rank_from_F(model, F[:k])
    bi = int(np.argmax(pk))
    return v1i, margin, bi, float(pk[bi]), s, pk


def solve_role(G, fr, good, r, a, K, scales, model, emulate_k=0, null_mode=None):
    """The frozen per-role loop body. fr/good are the group state before this role (not modified).
    Returns None when the role has no ACELP frame (the frozen `continue`), else a dict with the record, the
    candidate dict (or None), the new frame array rf and, if emulate_k, the K' record, candidate dict and rf.
    null_mode: None (normal), 'td' (--truth-deleted on this role) or 'rm' (--random-mask-null on this role; the masking
    itself is applied to G by the caller, so here it only labels the record)."""
    td = null_mode == 'td'
    null_on = bool(getattr(a, 'truth_deleted', False) or getattr(a, 'random_mask_null', None) is not None)
    n_eq = []
    known = G['known']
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
    truth = (int(G['ks'][11*r]) << 8) | int(G['ks'][11*r + 1])
    best = None
    E = None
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
        if td:
            Eq, Eflag = truth_equiv(tables, slots, c0, c1, truth)
            n_eq.append((int(Eq.sum()), int(Eflag.sum())))
            Sd = S.copy()
            Sd.ravel()[Eq] = -np.inf
        else:
            Sd = S
        k0, k1 = np.unravel_index(int(np.argmax(Sd)), S.shape)
        best = (int(k0), int(k1))
        if K and rnd == a.rounds - 1:
            order = np.argsort(-S.ravel())
            top = order[~Eq[order]][:K] if td else order[:K]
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
            S_top = S.ravel()[top]
            if td:                              # check the table-based equivalence against full-group decodes
                rt = decode_real(rf, g2, slots, c0, c1, truth)
                same = (cand_real == rt[None]) | (np.isnan(cand_real) & np.isnan(rt[None]))
                td_full = [int(same[:, slots].all((1, 2)).sum()), int(same.all((1, 2)).sum()), -1, -1]
                members = np.flatnonzero(Eq)
                members = members[members != truth]
                if len(members) <= 256:         # the removed keys, decoded the same way (cheap: the set is small)
                    nb_s = nb_a = 0
                    for key in members:
                        rm_ = decode_real(rf, g2, slots, c0, c1, int(key))
                        sm = (rm_ == rt) | (np.isnan(rm_) & np.isnan(rt))
                        nb_s += int(not sm[slots].all())
                        nb_a += int(not sm.all())
                    td_full[2:] = [nb_s, nb_a]
            F = None
            if model is not None:
                from rerank_k import rank_features
                idx = [((c0 ^ (int(k_) >> 8)) << 8) | (c1 ^ (int(k_) & 255)) for k_ in top]
                ber_k = np.array([[tables[s_][ix[i_], 16] > 0 for i_, s_ in enumerate(slots)] for ix in idx])
                inv_k = np.array([[tables[s_][ix[i_], 17] > 0 for i_, s_ in enumerate(slots)] for ix in idx])
                F = rank_features(model, top, S_top, chain, cand_real, ber_k, inv_k, slots, fr[:, 0], g2, c0, c1)
            v1i, chain_margin, bi, conf, util, pk = pick_from(top, chain, S_top, a.combine_w, F, model, len(top))
            v1_best = (int(top[v1i]) >> 8, int(top[v1i]) & 255)
            best = (int(top[bi]) >> 8, int(top[bi]) & 255)
            chain_truth_in_top = bool(np.any(top == truth))
            if emulate_k and emulate_k < len(top):
                ke = emulate_k
                v1e, margin_e, be, conf_e, _, _ = pick_from(top, chain, S_top, a.combine_w, F, model, ke)
                E = dict(k=ke, top=top[:ke], chain=chain[:ke], S_top=S_top[:ke], margin=margin_e, conf=conf_e,
                         v1=(int(top[v1e]) >> 8, int(top[v1e]) & 255), best=(int(top[be]) >> 8, int(top[be]) & 255),
                         truth_in_top=bool(np.any(top[:ke] == truth)))
            pre_final = rf.copy()
        rf[slots, 1] = (c0 ^ best[0]).astype(np.uint8)
        rf[slots, 4] = (c1 ^ best[1]).astype(np.uint8)
    if best is None:
        return None
    n = len(slots)
    K_ = (V[:, None] << 8) | V[None, :]
    j0_marg = Sd.max(1)
    o = np.argsort(-j0_marg)
    rng = np.random.default_rng(G['gid']*8 + r)
    null = np.array([key_scores(tabs, c0 ^ rng.integers(0, 256, n), c1 ^ rng.integers(0, 256, n)).max()
                     for _ in range(a.null_reps)])
    ev, od = list(range(0, n, 2)), list(range(1, n, 2))

    def half(ix):
        if not ix:
            return (-1, -1)
        Sh = key_scores([tabs[i] for i in ix], c0[ix], c1[ix])
        if td:
            Sh.ravel()[Eq] = -np.inf
        return tuple(int(x) for x in np.unravel_index(int(np.argmax(Sh)), Sh.shape))
    hev, hod = half(ev), half(od)

    def record(best, kk, top, top_S, chain, chain_margin, chain_truth_in_top, conf, v1_best):
        smax = S[best[0], best[1]]
        flips = []
        key16 = (best[0] << 8) | best[1]
        for b in range(16):
            other = ((K_ >> b) & 1) != ((key16 >> b) & 1)
            flips.append(smax - Sd[other].max())
        W = max(32, kk)
        return dict(gid=G['gid'], role=r, k0=best[0], k1=best[1],
                    t0=int(G['ks'][11*r]), t1=int(G['ks'][11*r + 1]), nframes=n, smax=smax,
                    null_max=null.max(), null_q95=np.quantile(null, 0.95), flips=np.array(flips),
                    j0_marg_best=int(o[0]), j0_marg_margin=j0_marg[o[0]] - j0_marg[o[1]],
                    ev=np.array(hev), od=np.array(hod),
                    truth_score=S[int(G['ks'][11*r]), int(G['ks'][11*r + 1])],
                    table_best=int(np.argmax(Sd)), chain_margin=chain_margin if kk else np.nan,
                    truth_in_top=chain_truth_in_top if kk else False,
                    top_keys=np.pad(top, (0, max(0, W - len(top))), constant_values=-1)[:W] if kk else np.full(32, -1),
                    top_S=np.pad(top_S, (0, max(0, W - len(top))))[:W] if kk else np.zeros(32),
                    top_chain=np.pad(chain, (0, max(0, W - len(chain))))[:W] if kk else np.zeros(32),
                    conf=conf if kk else np.nan,
                    v1_k0=v1_best[0] if kk else best[0], v1_k1=v1_best[1] if kk else best[1])

    def cand(top):
        idx = [((c0 ^ (int(k_) >> 8)) << 8) | (c1 ^ (int(k_) & 255)) for k_ in top]
        d = dict(gid=G['gid'], role=r, top=top.astype(np.int32), real=np.ascontiguousarray(cand_real[:len(top)]).copy(),
                 tab=np.array([[tabs[i][ix[i]] for i in range(n)] for ix in idx], np.float32),
                 ber=np.array([[tables[s_][ix[i], 16] > 0 for i, s_ in enumerate(slots)] for ix in idx]),
                 inv=np.array([[tables[s_][ix[i], 17] > 0 for i, s_ in enumerate(slots)] for ix in idx]),
                 slots=np.array(slots, np.int32), modes=fr[:, 0].copy(), good=g2.copy(),
                 truth=truth)
        if null_mode == 'rm':
            d['c0'], d['c1'] = c0.astype(np.int32), c1.astype(np.int32)
        return d

    if K:
        rec = record(best, K, top, S_top, chain, chain_margin, chain_truth_in_top, conf, v1_best)
    else:
        rec = record(best, 0, None, None, None, np.nan, False, np.nan, best)
    out = dict(rec=rec, rf=rf, cand=cand(top) if (a.save_cands and K) else None, g2=g2)
    if not a.no_extra:
        W = max(32, K)
        x = dict(x_K=K, x_top_rank=np.full(W, -1), x_top_util=np.full(W, np.nan), x_top_p=np.full(W, np.nan),
                 x_pick_rank=-1, x_v1_rank=-1, x_truth_rank=-1, x_truth_ngt=-1, x_truth_nge=-1)
        St = S.ravel()[truth]
        x['x_truth_ngt'] = int((S.ravel() > St).sum())
        x['x_truth_nge'] = int((S.ravel() >= St).sum())
        if K:
            x['x_top_rank'][:len(top)] = np.arange(len(top))
            if util is not None:
                x['x_top_util'][:len(top)] = util
                x['x_top_p'][:len(top)] = pk
            x['x_pick_rank'], x['x_v1_rank'] = bi, v1i
            x['x_truth_rank'] = int(np.flatnonzero(order == truth)[0])
        if null_on:
            x['x_null'] = 1 if td else 2 if null_mode == 'rm' else 0
            x['x_td_n_equiv'] = n_eq[-1][0] if td else -1
            x['x_td_n_equiv_r1'] = n_eq[0][0] if td else -1
            x['x_td_n_flagdiff'] = n_eq[-1][1] if td else -1
            x['x_td_full_eq_slots'] = td_full[0] if (td and K) else -1
            x['x_td_full_eq_all'] = td_full[1] if (td and K) else -1
            x['x_td_removed_not_full_eq_slots'] = td_full[2] if (td and K) else -1
            x['x_td_removed_not_full_eq_all'] = td_full[3] if (td and K) else -1
        rec.update(x)
    if E is not None:
        out['rec_e'] = record(E['best'], E['k'], E['top'], E['S_top'], E['chain'], E['margin'], E['truth_in_top'],
                              E['conf'], E['v1'])
        rf_e = pre_final.copy()
        rf_e[slots, 1] = (c0 ^ E['best'][0]).astype(np.uint8)
        rf_e[slots, 4] = (c1 ^ E['best'][1]).astype(np.uint8)
        out['rf_e'] = rf_e
        out['cand_e'] = cand(E['top']) if a.save_cands else None
    return out


def emu_fields(rec_e, src):
    return dict(x_e_k0=rec_e['k0'], x_e_k1=rec_e['k1'], x_e_conf=rec_e['conf'], x_e_v1_k0=rec_e['v1_k0'],
                x_e_v1_k1=rec_e['v1_k1'], x_e_truth_in_top=rec_e['truth_in_top'], x_e_src=src)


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
    ap.add_argument('--no-extra', action='store_true', help='v4: leave out the x_ fields (output then has exactly the frozen file\'s arrays)')
    ap.add_argument('--emulate-k', type=int, default=0, help='v4: also produce the exact result of a --chain-k K\' run (K\' < K; 0: off)')
    ap.add_argument('--emulate-out', default=None, help='v4: write the K\' run\'s output npz in the frozen format')
    ap.add_argument('--emulate-cands', default=None, help='v4: write the K\' run\'s --save-cands pickle (needs --save-cands)')
    ap.add_argument('--truth-deleted', action='store_true', help='v4 null: remove the true key and every LSF-equivalent key from the key space of the null roles (see the docstring; off by default)')
    ap.add_argument('--random-mask-null', type=int, default=None, metavar='SEED', help='v4 null: replace the null roles\' j0/j1 ciphertext on every frame by uniform random bytes seeded by (SEED, gid, role) (off by default)')
    ap.add_argument('--null-roles', default=None, help='v4 null: the roles a null option applies to (default: every role in --roles)')
    a = ap.parse_args()
    if a.emulate_k:
        assert 0 < a.emulate_k < a.chain_k, 'need 0 < --emulate-k < --chain-k'
    if a.emulate_cands:
        assert a.save_cands and a.emulate_k, '--emulate-cands needs --save-cands and --emulate-k'
    roles = [int(r) for r in a.roles.split(',')]
    assert not (a.truth_deleted and a.random_mask_null is not None), 'one null option at a time'
    null_kind = 'td' if a.truth_deleted else 'rm' if a.random_mask_null is not None else None
    if a.null_roles is not None:
        assert null_kind, '--null-roles needs --truth-deleted or --random-mask-null'
    null_roles = set(roles) if a.null_roles is None else {int(x) for x in a.null_roles.split(',')}
    assert null_roles <= set(roles), '--null-roles must be a subset of --roles'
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
        with open(a.rerank, 'rb') as fh:
            model = pickle.load(fh)
    groups = load_groups(a.mode, a.src, a)
    rec, cands, rec_e, cands_e = [], [], [], []
    n_track = 0
    t0 = time.time()
    for gi, G in enumerate(groups):
        if null_kind == 'rm':
            G = random_mask(G, null_roles, a.random_mask_null)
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
        fr_e = None                    # the K' track's frames once they differ from the K run's (None: identical)
        for r in roles:
            nk = null_kind if r in null_roles else None
            R = solve_role(G, fr, good, r, a, a.chain_k, scales, model, a.emulate_k if fr_e is None else 0, nk)
            if R is None:
                continue
            if a.emulate_k:
                if fr_e is None:
                    Re = dict(rec=R['rec_e'], cand=R['cand_e'], rf=R['rf_e'])
                    src = 0
                else:
                    Re = solve_role(G, fr_e, good, r, a, a.emulate_k, scales, model, 0, nk)
                    Re['rec'] = {k: v for k, v in Re['rec'].items() if not k.startswith('x_')}
                    src = 1
                    n_track += 1
                rec_e.append(Re['rec'])
                if a.emulate_cands:
                    cands_e.append(Re['cand'])
                if not a.no_extra:
                    R['rec'].update(emu_fields(Re['rec'], src))
                if fr_e is None and not np.array_equal(Re['rf'], R['rf']):
                    fr_e = Re['rf']
                elif fr_e is not None:
                    fr_e = Re['rf']
            rec.append(R['rec'])
            if a.save_cands and a.chain_k:
                cands.append(R['cand'])
            fr = R['rf']
            good[r::4] = True
        if (gi + 1) % 20 == 0:
            print(gi + 1, f'{time.time()-t0:.0f}s', flush=True)
    np.savez_compressed(a.out, **{k: np.array([x[k] for x in rec]) for k in rec[0]})
    if a.save_cands:
        import pickle
        with open(a.save_cands, 'wb') as fh:
            pickle.dump(cands, fh, protocol=4)
    if a.emulate_k:
        print(f'emulate K\'={a.emulate_k}: {n_track} role searches re-run on the K\' track', flush=True)
        if a.emulate_out:
            np.savez_compressed(a.emulate_out, **{k: np.array([x[k] for x in rec_e]) for k in rec_e[0]})
        if a.emulate_cands:
            import pickle
            with open(a.emulate_cands, 'wb') as fh:
                pickle.dump(cands_e, fh, protocol=4)


if __name__ == '__main__':
    main()
