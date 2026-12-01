"""Test 1: the handoff's Stage 1 (HQ envelope byte-by-byte beam p0 -> p3 -> p6 -> p9),
with role 0 (fully known from the text tail) as the hidden, labelled target.

    python3 test1_beam.py [--beam 64] [--groups N]   # -> results/test1_beam.json

Hidden: role-0 j0..j3 (payload bytes p0, p3, p6, p9).  j4..j10 are treated as unknown too
(never used).  Allowed information: role-0 ciphertext, decoder validity of role-0 0xF8
frames, and the exactly known envelope of role 1 (j0..j4 known; env_end <= bit 128 checked
in select_groups.py) in the same cycle.  Score = envelope MAD = mean |E_r0(b) - E_r1(b)|
over the 22 log2 band energies of the paired cycles (handoff 3.2).

Envelopes come from envdec.c (exact; validate_envdec.py).  At step t (bytes j0..jt
assigned) the known frame bits are [0, K_t), K_t = 8 + 24 (t+1) = 32, 56, 80, 104.

Two scorings of a partial prefix:
  exact : only (frame, band) cells whose energy is provably fixed by bits < K_t
          (band horizon h_k <= K_t) are scored; validity = no determined band outside
          [-6.7, 45] (the decoder's BER check, hq_lr_dec.c:156) on any role-0 0xF8 frame
          decoded HQ_NORMAL.  A prefix with no determined paired cell has no score and
          sorts after every scored prefix (ties broken by a seeded random order).
  fill  : the handoff-like heuristic: every still-unknown masked byte (j > t, incl. j4..j10)
          is SET to one of the four probe patterns (00000000, ffffffff, 55aa55aa,
          aa55aa55, cycled over the unknown j in order); full 22-band envelopes are decoded,
          MAD over all paired cells; a pattern is valid when no role-0 0xF8 frame hits the
          energy BER; prefix score = min MAD over its valid patterns (invalid if none).
Frames whose class bit decodes as HQ_TRANSIENT under a candidate are not scored/checked; a
candidate must leave >= half of the paired role-0 frames HQ_NORMAL.

Per group, the script reports for each scoring: the beam (width B) with survival of the
true prefix and its rank at every step; and sibling ranks without a beam (true parents
fixed, rank of the true next byte among 256).  For the exact scoring also two exhaustive
65,536-candidate checks: (p6, p9) with the true (p0, p3), and (p0, p3) with the true (p6, p9).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_all, envdec, energies, energy_ber, stationary_f8, NCYC  # noqa: E402
from pulse import PROBE_SUFFIXES, suffix_fill  # noqa: E402

BQ0 = 40     # calibrated in validate_envdec.py (24389/24389 real frames exact)
HIDDEN = (0, 1, 2, 3)
K = [8 + 24*(t + 1) for t in range(4)]


class Group:
    def __init__(self, g, paired):
        fr, ks = g['frames'], g['ks16']
        self.truth = ks[:4].copy()
        self.paired = np.asarray(paired)
        self.f8 = np.array([4*c for c in range(NCYC) if fr[4*c, 0] == 0xF8])      # role-0 F8 frames
        self.pair_rows = np.array([list(self.f8).index(4*c) for c in self.paired])
        self.cipher = fr[self.f8].copy()
        p1 = fr[4*self.paired + 1].copy()
        for j in range(5):
            p1[:, 1 + 3*j] ^= ks[11 + j]
        d1 = envdec(p1)
        assert (d1['status'] == 0).all() and (d1['env_end'] <= 128).all()
        self.Eref = energies(d1, BQ0)                       # (P, 22) exact role-1 envelope

    def frames(self, cand, t, fill_pattern=None):
        """Plaintext role-0 F8 frames (C, F, 33) for candidates cand (C, t+1)."""
        C = len(cand)
        out = np.repeat(self.cipher[None], C, 0)
        for j in range(t + 1):
            out[:, :, 1 + 3*j] ^= cand[:, j][:, None].astype(np.uint8)
        unknown = [j for j in range(11) if j > t]
        if fill_pattern is not None:
            fill = suffix_fill(fill_pattern, len(unknown))
            for q, j in enumerate(unknown):
                out[:, :, 1 + 3*j] = fill[q]
        return out

    def score(self, cand, t, mode, chunk=8192):
        if len(cand) == 0:
            return np.zeros(0), np.zeros(0, bool), np.zeros(0, int), np.zeros(0, int)
        parts = [self._score(cand[s:s + chunk], t, mode) for s in range(0, len(cand), chunk)]
        return tuple(np.concatenate([p[i] for p in parts]) for i in range(4))

    def _score(self, cand, t, mode):
        """(score (C,) float, valid (C,) bool, ncell (C,) int, sig (C,) hashes of the
        scored envelope cells over all F8 frames)."""
        C = len(cand)
        nP = len(self.paired)
        need = (nP + 1)//2
        if mode == 'exact':
            fr = self.frames(cand, t, PROBE_SUFFIXES[0])
            d = envdec(fr)
            E = energies(d, BQ0)                                  # (C, F, 22)
            normal = d['status'] == 0                             # (C, F)
            det = (d['h'] <= K[t]) & normal[..., None]
            ber = (energy_ber(E) & det).any((1, 2))
            Ep = E[:, self.pair_rows]
            detp = det[:, self.pair_rows]
            diff = np.abs(Ep - self.Eref[None]) * detp
            ncell = detp.sum((1, 2))
            sc = np.where(ncell > 0, diff.sum((1, 2)) / np.maximum(ncell, 1), np.inf)
            valid = ~ber & (normal[:, self.pair_rows].sum(1) >= need)
            sigE = np.where(det, E, 1e9)
            sig = np.array([hash(x.tobytes()) for x in sigE.reshape(C, -1)])
            return sc, valid, ncell, sig
        best = np.full(C, np.inf)
        anyv = np.zeros(C, bool)
        sigs = []
        for pat in PROBE_SUFFIXES:
            fr = self.frames(cand, t, pat)
            d = envdec(fr)
            E = energies(d, BQ0)
            normal = d['status'] == 0
            ber = ((energy_ber(E) & normal[..., None]).any((1, 2))) | ((d['ber'] == 1) & normal).any(1)
            Ep = E[:, self.pair_rows]
            np_ = normal[:, self.pair_rows]
            diff = (np.abs(Ep - self.Eref[None]) * np_[..., None]).sum((1, 2))
            nc = np_.sum(1) * 22
            sc = np.where(nc > 0, diff / np.maximum(nc, 1), np.inf)
            v = ~ber & (np_.sum(1) >= need)
            sc = np.where(v, sc, np.inf)
            best = np.minimum(best, sc)
            anyv |= v
            sigs.append(np.where(normal[..., None], E, 1e9).reshape(C, -1))
        sig = np.array([hash(x.tobytes()) for x in np.concatenate(sigs, 1)])
        return best, anyv, np.full(C, nP*22), sig


def rank_of(sc, valid, ti):
    """1 + number of valid candidates strictly better than candidate ti; and ties."""
    s = np.where(valid, sc, np.inf)
    if not valid[ti]:
        return None, None
    return int((s < s[ti]).sum()) + 1, int((s == s[ti]).sum()) - 1


def order(sc, valid, rng):
    s = np.where(valid, sc, np.inf)
    tieb = rng.random(len(s))
    return np.lexsort((tieb, s))


def beam(G, B, mode, rng):
    steps = []
    cur = np.zeros((1, 0), np.int64)
    alive = True
    for t in range(4):
        cand = np.concatenate([np.repeat(cur, 256, 0), np.tile(np.arange(256), len(cur))[:, None]], 1)
        sc, valid, ncell, sig = G.score(cand, t, mode)
        tmatch = np.where((cand == G.truth[:t + 1][None]).all(1))[0]
        ti = int(tmatch[0]) if len(tmatch) else None
        o = order(sc, valid, rng)
        keep = o[:B]
        keep = keep[valid[keep]]
        st = dict(step=t, K=K[t], n_cand=int(len(cand)), n_valid=int(valid.sum()),
                  n_scored=int((valid & np.isfinite(sc)).sum()),
                  truth_in_candidates=ti is not None)
        if ti is not None:
            r, ties = rank_of(sc, valid, ti)
            st.update(truth_valid=bool(valid[ti]), truth_rank=r, truth_ties=ties,
                      truth_score=float(sc[ti]) if np.isfinite(sc[ti]) else None,
                      truth_cells=int(ncell[ti]), survives=bool(ti in set(keep.tolist())))
            if t == 3:
                # equivalence classes: distinct scored-envelope signatures ranked above truth
                s = np.where(valid, sc, np.inf)
                better = s < s[ti]
                st['distinct_envelopes_better'] = int(len(set(sig[better].tolist())))
                same = sig == sig[ti]
                st['candidates_same_envelope_as_truth'] = int(same.sum())
                wrong = valid & ~same
                if wrong.any():
                    bw = int(np.argmin(np.where(wrong, sc, np.inf)))
                    st['best_wrong_score'] = float(sc[bw]) if np.isfinite(sc[bw]) else None
                    st['best_wrong_cells'] = int(ncell[bw])
            alive = alive and st['survives']
        else:
            st.update(survives=False)
            alive = False
        steps.append(st)
        cur = cand[keep]
    return dict(beam=B, mode=mode, steps=steps, truth_survives_all=bool(alive))


def sibling_ranks(G, mode):
    out = []
    for t in range(4):
        cand = np.concatenate([np.repeat(G.truth[None, :t], 256, 0), np.arange(256)[:, None]], 1)
        sc, valid, ncell, sig = G.score(cand, t, mode)
        ti = int(G.truth[t])
        r, ties = rank_of(sc, valid, ti)
        same = int((sig == sig[ti]).sum())
        out.append(dict(step=t, n_valid=int(valid.sum()), n_scored=int((valid & np.isfinite(sc)).sum()),
                        truth_valid=bool(valid[ti]), truth_rank=r, truth_ties=ties,
                        same_envelope_as_truth=same,
                        truth_score=float(sc[ti]) if np.isfinite(sc[ti]) else None))
    return out


def exhaustive_pair(G, fixed_first):
    """exact scoring at K=104 over 65,536 candidates: (p6, p9) with true (p0, p3) if
    fixed_first else (p0, p3) with true (p6, p9)."""
    a, b = np.meshgrid(np.arange(256), np.arange(256), indexing='ij')
    a, b = a.ravel(), b.ravel()
    tr = G.truth.astype(np.int64)
    if fixed_first:
        cand = np.stack([np.full_like(a, tr[0]), np.full_like(a, tr[1]), a, b], 1)
        ti = int(tr[2])*256 + int(tr[3])
    else:
        cand = np.stack([a, b, np.full_like(a, tr[2]), np.full_like(a, tr[3])], 1)
        ti = int(tr[0])*256 + int(tr[1])
    sc, valid, ncell, sig = G.score(cand, 3, 'exact')
    r, ties = rank_of(sc, valid, ti)
    s = np.where(valid, sc, np.inf)
    better = s < s[ti] if valid[ti] else np.zeros(len(s), bool)
    same = sig == sig[ti]
    wrong = valid & ~same
    bw = float(np.min(np.where(wrong, sc, np.inf))) if wrong.any() else None
    return dict(n_valid=int(valid.sum()), truth_valid=bool(valid[ti]), truth_rank=r, truth_ties=ties,
                distinct_envelopes_better=int(len(set(sig[better].tolist()))),
                same_envelope_as_truth=int(same.sum()),
                truth_score=float(sc[ti]) if np.isfinite(sc[ti]) else None,
                best_wrong_score=bw if bw is not None and np.isfinite(bw) else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--beam', type=int, nargs='+', default=[64, 1024])
    ap.add_argument('--groups', type=int, default=0)
    ap.add_argument('--out', default=str(HERE/'results/test1_beam.json'))
    a = ap.parse_args()
    sel = json.loads((HERE/'results/selection.json').read_text())
    study = sel['study'][:a.groups] if a.groups else sel['study']
    Gall, _ = load_all()
    res = []
    t0 = time.time()
    for k, row in enumerate(study):
        c = row['counter']
        G = Group(Gall[c], row['paired'])
        # truth envelope facts (label side only)
        pt = G.frames(G.truth[None], 3, PROBE_SUFFIXES[0])[0]
        dt = envdec(pt)
        Et = energies(dt, BQ0)
        prow = G.pair_rows
        r = dict(counter=c, capture=row['capture'], n_paired=len(G.paired), n_f8=int(len(G.f8)),
                 truth_env_end_paired=dt['env_end'][prow].tolist(),
                 truth_paired_env_end_gt104=int((dt['env_end'][prow] > 104).sum()),
                 truth_mad_full=float(np.abs(Et[prow] - G.Eref).mean()),
                 truth_cells_at_104=int((dt['h'][prow] <= 104).sum()))
        rng = np.random.default_rng(1000 + k)
        r['sibling'] = {m: sibling_ranks(G, m) for m in ('exact', 'fill')}
        r['exhaustive_p6p9_given_true_p0p3'] = exhaustive_pair(G, True)
        r['exhaustive_p0p3_given_true_p6p9'] = exhaustive_pair(G, False)
        r['beams'] = [beam(G, B, m, rng) for m in ('exact', 'fill') for B in a.beam]
        res.append(r)
        bs = ' '.join('%s/B%d:%s' % (b['mode'], b['beam'], ''.join('1' if s['survives'] else '0' for s in b['steps']))
                      for b in r['beams'])
        print('[%d/%d] %d %s paired=%d gt104=%d MADtrue=%.3f exh66=%s exh03=%s %s (%.0fs)' % (
            k + 1, len(study), c, row['capture'], r['n_paired'], r['truth_paired_env_end_gt104'],
            r['truth_mad_full'], r['exhaustive_p6p9_given_true_p0p3']['truth_rank'],
            r['exhaustive_p0p3_given_true_p6p9']['truth_rank'], bs, time.time() - t0), flush=True)
    Path(a.out).write_text(json.dumps(dict(beams=a.beam, bq0=BQ0, groups=res), indent=1))


if __name__ == '__main__':
    main()
