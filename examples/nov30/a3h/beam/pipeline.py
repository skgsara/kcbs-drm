"""Blind pure-HQ A3.H pipeline on labelled synthetic role cases (plan step 2).

    python3 work/a3h/beam/pipeline.py --cond A --ids 3,17 [--null] [--K 4] [--tag x]
    python3 work/a3h/beam/pipeline.py --cond A --ids ... --stage1-only

Conditions
  A  target role r in {2, 3}: every hidden byte of the role is searched (role 2: j0..j10, role 3: j0..j9;
     role 3 j10 is clear).  Reference = the TRUE role r-1 of the same group (in-stream pulses and exact
     envelope).  ORACLE: in deployment role r-1 would itself have to be recovered first.
  B  target role 1, j0..j4 known (as from the text side channel), role 0 exact as reference (decoded
     LIGHT from reset from its plaintext, which the text key gives).  No oracle beyond the broadcast.
  --null  same pipeline, but the reference role r-1 is taken from ANOTHER group (another source).

Candidate decodes use, for target frame 4c+r, the decoder context left by its predecessor 4c+r-1
(role r-1 plaintext decoded LIGHT from reset).  In A this context is part of the oracle reference; in B it
comes from role 0, which the text gives.  Under --null the reset context is used (no leak).  The context
only moves SPT-shortened bands (rare); bit positions and termination do not depend on it.

Stages
  1  (A only) envelope bytes j0..j3 by beam search (width B1 >= 256) with the exact envelope decoder
     (role0-labelled/envdec.c).  Score of a prefix = min over the four handoff fill patterns of
     [envelope MAD to the reference's exact envelope over paired cycles + LAM * fraction of the role's
     decoded 0xF8 frames whose energies hit the decoder's BER range (fill validity as a SOFT penalty)].
     A prefix must leave >= half of the paired frames HQ_NORMAL (class bit = MSB of j0).
  2  byte-wise beam j4 -> j5 -> j6 -> j7 (B: j5 -> j7).  A: the first step expands the top-P1 Stage-1
     prefixes.  Score of a partial candidate (bytes j0..jt) = mean over its scored frames of the masked
     cosine between smooth3(|pulses_raw| * det) and smooth3(|P_ref|) restricted to det, where det = the
     EXACT prefix-determined bins (band horizon <= 8 + 24 (t+1)).  Ties: Stage-1 score, then a seeded
     per-candidate hash.  Keep top-B2 per step.  Scores are per candidate (no pool normalisation), so
     every smaller (P1', B2') beam is an exact sub-simulation of the stored run.
  4  for the top-K Stage-2 prefixes (j0..j7), exhaustive enumeration of the late bytes:
       role 3: all 65,536 (j8, j9), j10 clear;
       roles 1/2: all (j8, j9) x every value of j10's bits that lie before the role's largest TCQ
                  block end (usually 6 bits; the bits at/after it are fine-gain bits, reported
                  unresolved): 2^22 candidates per prefix.
     HARD GATE (the only one): canonical TCQ termination (synthetic/common.canonical_termination,
     11,158/11,158 genuine frames) on EVERY LR frame (mode 0xF8..0xFB) of the role, applied frame by
     frame with early rejection.  Survivors are merged into classes of identical final pulses on all LR
     frames.  Select the class with the highest 'prev' (mean smooth3 cosine to the reference role's
     same-cycle frame over the scored frames).  ACCEPT only if the same class also has the strictly
     highest 'self' (mean smooth3 cosine between consecutive-cycle stationary 0xF8 frames of the role)
     among the classes; otherwise ABSTAIN.  No class, or no self pair: ABSTAIN.
     --truth-prefix (LABEL-side diagnostic): if the true j0..j7 is not among the top-K, Stage 4 is also
     run on it and a second decision is made over top-K + truth prefix ('what if Stage 2 had kept it'),
     i.e. the truth's completions compete against the wrong prefixes' completions.
Labels (the true mask) are used only to score the outcome and to report truth survival/ranks.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from a3hlib import (RESULTS, term_probe, term_pool, canonical_termination, envdec, energies, energy_ber, BQ0,  # noqa: E402
                    KEYED, KIND_PULSES, RESET_CTX, PROBE_SUFFIXES, suffix_fill, ctx_after, pulse_matrix,
                    smooth3f, mdct_cos, det_cont, set_bytes, tie_key, code_of, fub, LR_MODES, json_dump)

LAM = 1.0          # Stage-1 soft penalty per unit fraction of BER-invalid frames
CHUNK = 2048       # candidates per decode call


def order(primary, secondary, tie):
    """Indices sorted best first: primary ascending, then secondary ascending, then tie."""
    return np.lexsort((tie, secondary, primary))


# ============================================================================ case
class Case:
    def __init__(self, Z, row, cond, ref_gid=None, tp=None):
        self.row, self.cond = row, cond
        gid, r = row['gid'], row['role']
        self.role = r
        self.null = ref_gid is not None
        refg = gid if ref_gid is None else ref_gid
        self.ref_gid = refg
        self.rf = np.arange(r, 60, 4)
        self.cipher = Z['masked'][gid][self.rf]                      # (15, 33) target-role ciphertext
        self.truth = Z['mask'][gid][r].astype(np.int64)              # LABEL only
        self.modes = self.cipher[:, 0]
        self.lr = np.isin(self.modes, LR_MODES)
        self.f8 = self.modes == 0xF8
        self.cmsb = (self.cipher[:, 1] >> 7).astype(np.int64)         # ciphertext MSB of p0 (class bit)
        self.jmax = 9 if r == 3 else 10                               # role 3 j10 is clear
        self.known = list(range(5)) if cond == 'B' else []
        ref_clear = Z['clear'][refg][self.rf - 1]                      # (15, 33) reference role, plaintext
        pred_clear = Z['clear'][gid][self.rf - 1]                      # true predecessors (context only)
        rec_ref = tp.light(ref_clear)                                  # LIGHT from reset
        rec_pred = tp.light(pred_clear)
        if cond == 'A':        # ORACLE reference: in-stream pulses of the true role r-1
            self.P_ref = Z['P_true'][refg][self.rf - 1]
            self.ref_ok = (Z['kind_true'][refg][self.rf - 1] == KIND_PULSES) & (Z['trans_true'][refg][self.rf - 1] == 0)
        else:                  # role 0 plaintext from the text key, decoded from reset
            self.P_ref, okp = pulse_matrix(rec_ref)
            self.ref_ok = okp & (rec_ref['is_transient'] == 0)
        self.R = smooth3f(np.abs(self.P_ref).astype(np.float32))
        if self.null:
            self.ctx = np.tile(RESET_CTX, (15, 1))
        else:
            self.ctx = np.array([ctx_after(rec_pred[c:c + 1]) for c in range(15)], np.int16)
        # exact reference envelope (Stage 1): reference frames 0xF8 + class HQ_NORMAL
        d = envdec(ref_clear)
        self.ref_envok = (ref_clear[:, 0] == 0xF8) & (d['status'] == 0) & (d['ber'] == 0)
        self.Eref = energies(d, BQ0)
        tm = int(self.truth[0] >> 7)
        self.truth_scored = self.scored(tm)
        if not self.null:
            assert self.truth_scored.tolist() == row['scored_cycles'], (self.truth_scored, row['scored_cycles'])

    # cycles ------------------------------------------------------------------
    def stat(self, m):
        """target cycles that are stationary 0xF8 when j0's MSB is m."""
        return self.f8 & ((self.cmsb ^ m) == 0)

    def scored(self, m):
        return np.flatnonzero(self.stat(m) & self.ref_ok)

    def self_pairs(self, m):
        s = self.stat(m)
        return [(c, c + 1) for c in range(14) if s[c] and s[c + 1]]


# ============================================================================ Stage 1
def stage1_score(case, cand, t):
    """cand (C, t+1) mask bytes j0..jt -> (score (C,), invalid (C,) bool)."""
    C = len(cand)
    f8c = np.flatnonzero(case.f8)
    paired = np.flatnonzero(case.f8 & case.ref_envok)
    prow = np.searchsorted(f8c, paired)
    need = (len(paired) + 1)//2
    unknown = list(range(t + 1, case.jmax + 1))
    base = set_bytes(case.cipher[f8c], list(range(t + 1)), cand)    # (C, F, 33)
    best = np.full(C, np.inf)
    for pat in PROBE_SUFFIXES:
        fr = base.copy()
        fill = suffix_fill(pat, len(unknown))
        for q, j in enumerate(unknown):
            fr[:, :, 1 + KEYED[j]] = fill[q]
        d = envdec(fr)
        E = energies(d, BQ0)
        normal = d['status'] == 0
        bad = (energy_ber(E).any(-1) | (d['ber'] == 1)) & normal
        npn = normal[:, prow]
        diff = (np.abs(E[:, prow] - case.Eref[paired][None]) * npn[..., None]).sum((1, 2))
        mad = np.where(npn.sum(1) > 0, diff / np.maximum(npn.sum(1)*22, 1), np.inf)
        frac = bad.sum(1) / np.maximum(normal.sum(1), 1)
        sc = mad + LAM*frac
        sc = np.where(npn.sum(1) >= need, sc, np.inf)
        best = np.minimum(best, sc)
    return best


def stage1(case, B1, seed):
    steps, store = [], []
    cur = np.zeros((1, 0), np.int64)
    truth_alive = True
    for t in range(4):
        cand = np.concatenate([np.repeat(cur, 256, 0), np.tile(np.arange(256), len(cur))[:, None]], 1)
        sc = np.concatenate([stage1_score(case, cand[s:s + 16384], t) for s in range(0, len(cand), 16384)])
        tie = tie_key(cand, seed)
        o = order(sc, np.zeros(len(sc)), tie)
        keep = o[:B1]
        tmatch = np.flatnonzero((cand == case.truth[:t + 1][None]).all(1))
        st = dict(step='j%d' % t, n_cand=len(cand), n_finite=int(np.isfinite(sc).sum()))
        if len(tmatch):
            ti = int(tmatch[0])
            rank = int(np.flatnonzero(o == ti)[0]) + 1
            st.update(truth_rank=rank, truth_score=float(sc[ti]) if np.isfinite(sc[ti]) else None,
                      survives=bool(rank <= B1))
            truth_alive = truth_alive and rank <= B1
        else:
            st.update(truth_rank=None, survives=False)
            truth_alive = False
        steps.append(st)
        store.append(dict(code=code_of(cand), score=sc, tie=tie))
        cur = cand[keep]
    final = cur                                                       # (B1, 4), best first
    s3 = store[-1]
    pos = {int(c): i for i, c in enumerate(s3['code'])}
    final_scores = np.array([s3['score'][pos[int(c)]] for c in code_of(final)])
    return dict(steps=steps, truth_alive=truth_alive), final, final_scores, store


def simulate_beam(store, B, first_keep=None):
    """Exact sub-simulation of a smaller beam from a stored run (scores are per candidate).
    store: list of dicts(code, score(primary, lower better), sec, tie) per step; returns per-step
    sets of kept codes.  first_keep: codes allowed as parents of step 0 (None = no restriction)."""
    kept = []
    parents = first_keep
    for st in store:
        code = st['code']
        if parents is None:
            idx = np.arange(len(code))
        else:
            idx = np.flatnonzero(np.isin(code >> np.uint64(8), parents))
        o = idx[order(st['score'][idx], st.get('sec', np.zeros(len(code)))[idx], st['tie'][idx])]
        k = code[o[:B]]
        kept.append(k)
        parents = k
    return kept


# ============================================================================ Stage 2
def score_prefixes(case, pool, pref, first_unknown_bit):
    """Stage-2 score for prefixes pref (C, n) of mask bytes j0..j(n-1): mean det_cont over the
    candidate's scored frames (depends on j0's MSB).  Returns (score (C,), mean det bins (C,))."""
    C, n = pref.shape
    out = np.zeros(C, np.float32)
    nbin = np.zeros(C, np.float32)
    msb = pref[:, 0] >> 7
    for m in (0, 1):
        sel = np.flatnonzero(msb == m)
        if not len(sel):
            continue
        cyc = case.scored(m)
        if not len(cyc):
            continue
        F = len(cyc)
        for s0 in range(0, len(sel), CHUNK):
            ss = sel[s0:s0 + CHUNK]
            fr = set_bytes(case.cipher[cyc], list(range(n)), pref[ss])           # (c, F, 33)
            rec = pool.light(fr.reshape(-1, 33), ctx=np.broadcast_to(case.ctx[cyc], (len(ss), F, 5)).reshape(-1, 5),
                             stop_at_pulses=True).reshape(len(ss), F)
            cs, nb = det_cont(rec, case.R[cyc], first_unknown_bit)
            out[ss] = cs.mean(1)
            nbin[ss] = nb.mean(1)
    return out, nbin


def stage2(case, pool, start_prefixes, start_sec, B2, seed):
    """start_prefixes (P, n0) ordered; returns info, final ordered prefixes (<= B2, 8), store."""
    n0 = start_prefixes.shape[1]
    cur, cur_sec = start_prefixes, start_sec
    steps, store = [], []
    for j in range(n0, 8):
        cand = np.concatenate([np.repeat(cur, 256, 0), np.tile(np.arange(256), len(cur))[:, None]], 1)
        sec = np.repeat(cur_sec, 256)
        t0 = time.time()
        sc, nb = score_prefixes(case, pool, cand, fub(j + 1))
        tie = tie_key(cand, seed)
        o = order(-sc.astype(np.float64), sec, tie)
        keep = o[:B2]
        st = dict(step='j%d' % j, first_unknown_bit=fub(j + 1), n_cand=len(cand), seconds=round(time.time() - t0, 1),
                  mean_det_bins_per_frame=round(float(nb.mean()), 1))
        tmatch = np.flatnonzero((cand == case.truth[:j + 1][None]).all(1))
        if len(tmatch):
            ti = int(tmatch[0])
            rank = int(np.flatnonzero(o == ti)[0]) + 1
            sib = np.flatnonzero((cand[:, :j] == case.truth[:j][None]).all(1))
            st.update(truth_rank=rank, truth_score=round(float(sc[ti]), 4), survives=bool(rank <= B2),
                      truth_sibling_rank=int((-sc[sib] < -sc[ti]).sum()) + 1,
                      truth_sibling_ties=int((sc[sib] == sc[ti]).sum()) - 1,
                      best_score=round(float(sc[o[0]]), 4))
        else:
            st.update(truth_rank=None, survives=False)
        steps.append(st)
        store.append(dict(code=code_of(cand), score=-sc.astype(np.float64), sec=sec, tie=tie))
        cur, cur_sec = cand[keep], sec[keep]
    return dict(steps=steps), cur, -store[-1]['score'], store


# ============================================================================ Stage 4
def gate_decode(case, pool, base, L, js, vals, m_bits=None):
    """Early-rejection canonical-termination gate.  base (nL, 33) frames with j0..j7 applied; js mask
    indices enumerated with values vals (C, len(js)).  Returns indices of vals passing on all L frames
    and the per-frame survivor counts."""
    alive = np.arange(len(vals))
    counts = []
    for k, c in enumerate(L):
        if not len(alive):
            counts.append(0)
            continue
        keep = []
        for s0 in range(0, len(alive), 32768):
            a = alive[s0:s0 + 32768]
            fr = set_bytes(base[k], js, vals[a])                                   # (c, 33)
            rec = pool.light(fr, ctx=np.broadcast_to(case.ctx[c], (len(a), 5)), stop_at_pulses=True)
            ok = canonical_termination(rec, fr)['ok']
            keep.append(a[ok])
        alive = np.concatenate(keep)
        counts.append(int(len(alive)))
    return alive, counts


def full_pulses(case, pool, base, L, js, vals):
    """Final pulses (C, nL, 640) for candidates vals."""
    C, nL = len(vals), len(L)
    fr = set_bytes(base, js, vals)                                                 # (C, nL, 33)
    rec = pool.light(fr.reshape(-1, 33), ctx=np.broadcast_to(case.ctx[L], (C, nL, 5)).reshape(-1, 5),
                     stop_at_pulses=True).reshape(C, nL)
    Q, ok = pulse_matrix(rec)
    return Q, ok, rec


def stats_prev_self(case, Q, L, m):
    """prev, self (C,) for candidate pulses Q (C, nL, 640) over the role's LR frames L."""
    pos = {int(c): i for i, c in enumerate(L)}
    sc = case.scored(m)
    sp = case.self_pairs(m)
    prev = np.mean([mdct_cos(Q[:, pos[c]], case.P_ref[c][None]) for c in sc], 0) if len(sc) else np.zeros(len(Q))
    slf = np.mean([mdct_cos(Q[:, pos[a]], Q[:, pos[b]]) for a, b in sp], 0) if sp else np.full(len(Q), np.nan)
    return prev, slf, len(sc), len(sp)


def stage4_prefix(case, pool, pref8, seed):
    """Gate survivors for one 8-byte prefix.  Returns dict with candidate arrays (full 11-byte masks)."""
    t0 = time.time()
    m = int(pref8[0] >> 7)
    L = np.flatnonzero(case.lr)
    base = set_bytes(case.cipher[L], list(range(8)), pref8[None])[0]               # (nL, 33)
    info = dict(prefix='%s' % ''.join('%02x' % b for b in pref8), n_lr=int(len(L)))
    # block ends (prefix-determined unless the TCQ block starts after bit 200)
    rec0 = pool.light(base, ctx=case.ctx[L], stop_at_pulses=True)
    blk = rec0['bit_tcq_block_end'].astype(int)
    info['block_end'] = blk.tolist()
    info['tcq_start_after_200'] = int((rec0['bit_tcq_start'] > 200).sum())
    xy = np.arange(65536)
    pairs = np.stack([xy >> 8, xy & 255], 1)
    if case.role == 3:
        js = [8, 9]
        vals = pairs
        info['j10_bits_enumerated'] = 0
    else:
        nb10 = int(np.clip(blk.max() - 248, 0, 8))
        info['j10_bits_enumerated'] = nb10
        v10 = (np.arange(2**nb10) << (8 - nb10)).astype(np.int64)
        js = [8, 9, 10]
        vals = np.concatenate([np.repeat(pairs, len(v10), 0), np.tile(v10, 65536)[:, None]], 1)
    info['n_enumerated'] = int(len(vals))
    alive, counts = gate_decode(case, pool, base, L, js, vals)
    info['gate_survivors_per_frame'] = counts
    sv = vals[alive]
    full = np.concatenate([np.repeat(pref8[None], len(sv), 0), sv], 1)
    if case.role == 3:
        full = np.concatenate([full, np.zeros((len(full), 1), np.int64)], 1)
    info['n_survivors'] = int(len(full))
    out = dict(info=info, masks=full)
    if len(full):
        Q, ok, rec = full_pulses(case, pool, base, L, js, sv)
        assert ok.all()
        prev, slf, nsc, nsp = stats_prev_self(case, Q, L, m)
        keys = np.array([hash(q.tobytes()) for q in Q])
        out.update(prev=prev, self=slf, keys=keys)
        info['n_prev_frames'], info['n_self_pairs'] = nsc, nsp
    info['seconds'] = round(time.time() - t0, 1)
    return out


def truth_eval(case, pool):
    """LABEL-side: prev/self of the true mask (with the same decoding conditions) + its block ends."""
    L = np.flatnonzero(case.lr)
    tmask = case.truth.copy()
    base = set_bytes(case.cipher[L], list(range(11)), tmask[None])[0]
    rec = pool.light(base, ctx=case.ctx[L], stop_at_pulses=True)
    Q, ok = pulse_matrix(rec)
    canon = canonical_termination(rec, base)['ok']
    m = int(tmask[0] >> 7)
    prev, slf, nsc, nsp = stats_prev_self(case, Q[None], L, m)
    return dict(truth_canon_all=bool(canon.all()), truth_prev=float(prev[0]),
                truth_self=None if np.isnan(slf[0]) else float(slf[0]), n_prev_frames=nsc, n_self_pairs=nsp,
                block_end=rec['bit_tcq_block_end'].tolist(), key=hash(Q.tobytes()))


def part_truth_ranks(p, truth, role, j10_free):
    """LABEL-side: rank of the truth among the classes of its OWN prefix's gate survivors."""
    if not len(p['masks']):
        return None
    cmpmask = np.ones(11, np.int64)*255
    if role != 3:
        cmpmask[10] = (0xff << j10_free) & 0xff
    teq = ((p['masks'] & cmpmask) == (truth & cmpmask)).all(1)
    if not teq.any():
        return dict(truth_in_part=False)
    uk, first = np.unique(p['keys'], return_index=True)
    tk = p['keys'][np.flatnonzero(teq)[0]]
    ti = int(np.flatnonzero(uk == tk)[0])
    cp, cs = p['prev'][first], p['self'][first]
    oth = np.arange(len(uk)) != ti
    return dict(truth_in_part=True, n_classes=int(len(uk)), truth_prev_rank=int((cp > cp[ti]).sum()) + 1,
                truth_self_rank=None if np.isnan(cs[ti]) else int((cs > cs[ti]).sum()) + 1,
                truth_prev_margin=round(float(cp[ti] - cp[oth].max()), 4) if oth.any() else None,
                truth_self_margin=(round(float(cs[ti] - np.nanmax(cs[oth])), 4) if oth.any() and not np.isnan(cs[ti]) else None))


def decide(parts, truth, role, j10_free_bits):
    """Merge survivors of all prefixes into pulse classes, select by prev, accept by self."""
    masks = [p['masks'] for p in parts if len(p['masks'])]
    if not masks:
        return dict(decision='abstain', reason='no gate survivor', n_classes=0, truth_in_survivors=False)
    M = np.concatenate(masks)
    prev = np.concatenate([p['prev'] for p in parts if len(p['masks'])])
    slf = np.concatenate([p['self'] for p in parts if len(p['masks'])])
    keys = np.concatenate([p['keys'] for p in parts if len(p['masks'])])
    uk, first = np.unique(keys, return_index=True)
    cp, cs = prev[first], slf[first]
    ncls = len(uk)
    # truth among survivors (bytes equal on every enumerated bit)
    cmpmask = np.ones(11, np.int64)*255
    if role != 3:
        cmpmask[10] = (0xff << j10_free_bits) & 0xff
    teq = ((M & cmpmask) == (truth & cmpmask)).all(1)
    tin = bool(teq.any())
    tkey = keys[np.flatnonzero(teq)[0]] if tin else None
    res = dict(n_survivors=int(len(M)), n_classes=int(ncls), truth_in_survivors=tin)
    if tin:
        ti = int(np.flatnonzero(uk == tkey)[0])
        res['truth_class_size'] = int((keys == tkey).sum())
        res['truth_prev_rank'] = int((cp > cp[ti]).sum()) + 1
        res['truth_self_rank'] = None if np.isnan(cs[ti]) else int((cs > cs[ti]).sum()) + 1
        oth = np.arange(ncls) != ti
        if oth.any():
            res['truth_prev_margin'] = round(float(cp[ti] - cp[oth].max()), 4)
            if not np.isnan(cs[ti]):
                res['truth_self_margin'] = round(float(cs[ti] - np.nanmax(cs[oth])), 4) if np.isfinite(np.nanmax(cs[oth])) else None
    sel = int(np.argmax(cp))
    res['selected_prev'] = round(float(cp[sel]), 4)
    res['selected_self'] = None if np.isnan(cs[sel]) else round(float(cs[sel]), 4)
    others = np.arange(ncls) != sel
    if np.isnan(cs[sel]):
        res.update(decision='abstain', reason='no self pair')
    elif others.any() and not (cs[sel] > np.nanmax(np.where(others, cs, -np.inf))):
        res.update(decision='abstain', reason='self does not rank the prev-selected class first')
    else:
        res.update(decision='accept')
    if others.any():
        res['selected_prev_margin'] = round(float(cp[sel] - cp[others].max()), 4)
        res['selected_self_margin'] = None if np.isnan(cs[sel]) else round(float(cs[sel] - np.nanmax(np.where(others, cs, -np.inf))), 4)
    smask = M[np.flatnonzero(keys == uk[sel])[0]]
    res['selected_mask'] = ''.join('%02x' % b for b in smask)
    res['selected_is_truth'] = bool(tin and uk[sel] == tkey)
    return res


# ============================================================================ driver
def run_case(Z, row, a, pool, tp, ref_gid=None):
    t_all = time.time()
    case = Case(Z, row, a.cond, ref_gid, tp)
    seed = 7919*row['id'] + (1 if case.null else 0)
    out = dict(id=row['id'], gid=row['gid'], source=row['source'], start=row['start'], role=row['role'], cond=a.cond,
               null=case.null, ref_gid=int(case.ref_gid), n_scored_truth=len(case.truth_scored),
               n_self_pairs_truth=len(case.self_pairs(int(case.truth[0] >> 7))), n_lr=int(case.lr.sum()),
               hidden_bytes=[j for j in range(case.jmax + 1) if j not in case.known],
               oracle=('reference role r-1 = TRUE in-stream role r-1 pulses/envelope (oracle); context from its plaintext'
                       if a.cond == 'A' else 'none beyond broadcast: role 0 plaintext (text key) + role 1 j0..j4 (text)'))
    if case.null:
        out['oracle'] = 'NULL: reference role r-1 from another group (gid %d); reset context' % case.ref_gid
    out['label'] = truth_eval(case, pool)
    out['label'].pop('key')
    # ---------------- Stage 1
    t0 = time.time()
    if a.cond == 'A':
        s1, final1, final1_sc, store1 = stage1(case, a.B1, seed)
        s1['seconds'] = round(time.time() - t0, 1)
        sim = {}
        for B in sorted({64, 128, a.B1}):
            if B <= a.B1:
                kept = simulate_beam(store1, B)
                sim['B%d' % B] = [bool(np.isin(code_of(case.truth[None, :t + 1])[0], kept[t])) for t in range(4)]
        s1['sim_survival_by_B'] = sim
        tr = np.flatnonzero((final1 == case.truth[:4][None]).all(1))
        s1['truth_final_rank'] = int(tr[0]) + 1 if len(tr) else None
        out['stage1'] = s1
        start = final1[:a.P1]
        start_sec = final1_sc[:a.P1]
    else:
        start = case.truth[None, :5].copy()      # j0..j4 from the text side channel
        start_sec = np.zeros(1)
        out['stage1'] = dict(skipped='j0..j4 known from text')
    # ---------------- Stage 2
    if a.stage1_only:
        out['seconds'] = round(time.time() - t_all, 1)
        return out
    t0 = time.time()
    s2, final2, final2_sc, store2 = stage2(case, pool, start, start_sec, a.B2, seed)
    s2['seconds'] = round(time.time() - t0, 1)
    tr = np.flatnonzero((final2 == case.truth[:8][None]).all(1))
    s2['truth_final_rank'] = int(tr[0]) + 1 if len(tr) else None
    # nested sub-simulations: (P1', B2') survival per step
    sim = {}
    P1s = [1, 4, 16, a.P1] if a.cond == 'A' else [1]
    for P1 in sorted(set(p for p in P1s if p <= len(start))):
        firstk = code_of(start[:P1])
        for B in (16, 32, 64, 128, a.B2):
            if B > a.B2:
                continue
            kept = simulate_beam(store2, B, firstk)
            n0 = start.shape[1]
            surv = [bool(np.isin(code_of(case.truth[None, :n0 + i + 1])[0], kept[i])) for i in range(len(kept))]
            tcode = code_of(case.truth[None, :8])[0]
            # rank of truth in the final kept list (kept is in best-first order)
            fk = kept[-1]
            rk = int(np.flatnonzero(fk == tcode)[0]) + 1 if tcode in set(fk.tolist()) else None
            sim['P%d_B%d' % (P1, B)] = dict(survival=surv, final_rank=rk)
    s2['sim'] = sim
    out['stage2'] = s2
    # ---------------- Stage 4
    t0 = time.time()
    parts, infos = [], []
    for k in range(min(a.K, len(final2))):
        p = stage4_prefix(case, pool, final2[k], seed)
        p['info']['stage2_rank'] = k + 1
        p['info']['is_truth_prefix'] = bool((final2[k] == case.truth[:8]).all())
        parts.append(p)
        infos.append(p['info'])
        print('   stage4 prefix', k + 1, p['info']['n_survivors'], p['info']['seconds'], flush=True)
        if p['info']['is_truth_prefix']:
            p['info']['truth_within_own_prefix'] = part_truth_ranks(p, case.truth, case.role,
                                                                    0 if case.role == 3 else 8 - int(np.clip(np.max(out['label']['block_end']) - 248, 0, 8)))
    tb = np.array(out['label']['block_end'])
    j10_free = 0 if case.role == 3 else 8 - int(np.clip(tb.max() - 248, 0, 8))
    dec = decide(parts, case.truth, case.role, j10_free)
    out['stage4'] = dict(prefixes=infos, seconds=round(time.time() - t0, 1), j10_fine_gain_bits_unresolved=j10_free)
    out['decision'] = dec
    truth_in_topk = any(i['is_truth_prefix'] for i in infos)
    if a.truth_prefix and not truth_in_topk:
        t1 = time.time()
        p = stage4_prefix(case, pool, case.truth[:8].copy(), seed)
        p['info']['stage2_rank'] = s2['truth_final_rank']
        p['info']['is_truth_prefix'] = True
        p['info']['label_side_diagnostic'] = True
        p['info']['truth_within_own_prefix'] = part_truth_ranks(p, case.truth, case.role, j10_free)
        parts_diag = parts + [p]
        out['stage4']['truth_prefix_diag'] = p['info']
        out['decision_with_truth_prefix'] = decide(parts + [p], case.truth, case.role, j10_free)
        out['stage4']['truth_prefix_seconds'] = round(time.time() - t1, 1)
        print('   stage4 truth prefix', p['info']['n_survivors'], p['info']['seconds'], flush=True)
    elif truth_in_topk:
        out['decision_with_truth_prefix'] = dec
        parts_diag = parts
    else:
        parts_diag = parts
    sv = {}
    for i, p in enumerate(parts_diag):
        if len(p['masks']):
            sv['p%d_masks' % i] = p['masks'].astype(np.uint8)
            sv['p%d_prev' % i] = p['prev'].astype(np.float32)
            sv['p%d_self' % i] = p['self'].astype(np.float32)
            sv['p%d_keys' % i] = p['keys']
    np.savez_compressed(RESULTS/'cases'/('%s_case%d%s%s_s4.npz' % (a.cond, row['id'], '_null' if case.null else '', a.tag)), **sv)
    # ---------------- outcome
    rank2 = s2['truth_final_rank']
    if a.cond == 'A' and not s1['truth_alive']:
        lost = 'stage1'
    elif a.cond == 'A' and (out['stage1']['truth_final_rank'] or 10**9) > a.P1:
        lost = 'stage1->2 (not in top-P1)'
    elif rank2 is None:
        lost = 'stage2'
    elif rank2 > a.K:
        lost = 'stage2->4 (not in top-K)'
    elif not dec.get('truth_in_survivors'):
        lost = 'stage4 gate'
    else:
        lost = None
    out['truth_lost_at'] = lost
    if dec['decision'] == 'accept':
        outcome = 'exact' if dec['selected_is_truth'] else 'wrong_accept'
    else:
        outcome = 'abstain'
    out['outcome'] = outcome
    if 'decision_with_truth_prefix' in out:
        d2 = out['decision_with_truth_prefix']
        out['outcome_with_truth_prefix'] = ('abstain' if d2['decision'] != 'accept' else
                                            'exact' if d2['selected_is_truth'] else 'wrong_accept')
    out['seconds'] = round(time.time() - t_all, 1)
    np.savez_compressed(RESULTS/'cases'/('%s_case%d%s.npz' % (a.cond, row['id'], '_null' if case.null else '')),
                        **{'s2_step%d_%s' % (i, k): (st[k] if k == 'code' else st[k].astype(np.float32))
                           for i, st in enumerate(store2) for k in ('code', 'score')},
                        final2=final2, final2_score=final2_sc)
    return out


def pick_null_ref(Z, rows_all, row, cond):
    """Another group (different source) whose role r-1 frames are LR non-transient on as many of the
    target's scored cycles as possible (ties: seeded random)."""
    r = row['role']
    rng = np.random.default_rng(row['id'])
    best, bestn = None, -1
    gids = np.arange(len(Z['clear']))
    rng.shuffle(gids)
    src = Z['src']
    for g in gids:
        if src[g].split('@')[0] == row['source']:
            continue
        k = Z['kind_true'][g][np.arange(r - 1, 60, 4)]
        tr = Z['trans_true'][g][np.arange(r - 1, 60, 4)]
        ok = (k == KIND_PULSES) & (tr == 0)
        n = int(ok[row['scored_cycles']].sum())
        if n > bestn:
            best, bestn = int(g), n
    return best, bestn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cond', choices=['A', 'B'], required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--null', action='store_true')
    ap.add_argument('--B1', type=int, default=256)
    ap.add_argument('--P1', type=int, default=32)
    ap.add_argument('--B2', type=int, default=256)
    ap.add_argument('--K', type=int, default=4)
    ap.add_argument('--truth-prefix', action='store_true')
    ap.add_argument('--stage1-only', action='store_true')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    (RESULTS/'cases').mkdir(exist_ok=True)
    Z = np.load(RESULTS/'cases.npz')
    rows = json.loads((RESULTS/'cases.json').read_text())['rows']
    ids = [int(x) for x in a.ids.split(',')]
    name = 'e2e_%s%s%s%s' % (a.cond, '_null' if a.null else '', '_s1' if a.stage1_only else '', a.tag)
    jl = open(RESULTS/(name + '.jsonl'), 'a')
    with term_pool(2) as pool, term_probe() as tp:
        for i in ids:
            row = rows[i]
            ref = None
            if a.null:
                ref, n = pick_null_ref(Z, rows, row, a.cond)
            res = run_case(Z, row, a, pool, tp, ref)
            res['args'] = vars(a)
            jl.write(json.dumps(res, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)) + '\n')
            jl.flush()
            s4 = res.get('stage4', {})
            print('case', i, 'role', row['role'], row['source'], 'outcome', res.get('outcome'), 'lost', res.get('truth_lost_at'),
                  's1', res['stage1'].get('truth_final_rank'), 's2', res.get('stage2', {}).get('truth_final_rank'),
                  'surv', res.get('decision', {}).get('n_classes'), '%.0fs' % res['seconds'], flush=True)


if __name__ == '__main__':
    main()
