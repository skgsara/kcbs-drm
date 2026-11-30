"""Stage 3 (handoff section 3.4) on synthetic labelled groups: rank the true (j4, j5, j6) = (p12, p15, p18).

    python3 work/handoff-check/synthetic/stage3.py [--per-role 40] [--random 2000]

Setting (as in the handoff): the role's j0..j3 are known (true), the previous role r-1 is fully known
(oracle reference), j7..j10 are unknown and replaced by the four probe suffixes 00000000 / ffffffff /
55aa55aa / aa55aa55 (role 3: j7..j9; j10 is clear).  Scored frames: the role's stationary 0xF8 frames
whose same-cycle role r-1 frame is LR-MDCT non-transient (select_groups.py).  Every candidate frame is
decoded (exact LIGHT, stop_at_pulses) with the true in-stream context of that frame.

Metrics per candidate (mean over scored frames; ref = smooth3(|P_ref|), P_ref = true role r-1 pulses):
  avg4     mean_k cos(smooth3(|Q_k|), ref)
  inv4     cos(ref, smooth3(|Q0| * inv)),           inv = Q0 == Q1 == Q2 == Q3 (all four decodes valid)
  inv_both cos(ref * m, smooth3(|Q0|) * m),          m = smooth3(inv) > 0
  hit      sum(ref_n * smooth3(|Q0| * inv)) / (sum(smooth3(|Q0| * inv)) + 1e-12),  ref_n = ref / max(ref)
           (the handoff does not define ref_norm; max-normalisation is our choice)
  z_sum    sum of the four metrics' z-scores over the candidate pool (ddof = 1)
Pools: (a) truth + R uniform random triples (distinct, != truth);
       (b) truth + the random triples that are FLAG-FREE: for at least one of the four probe suffixes,
           the full 60-frame group (all other roles at their true values) decodes with bfi_out == 0 and
           ber_detect == 0 on every frame (exact candidate decoder from the true state at group start,
           8 kHz output).  Whether truth itself passes this filter is reported.
Controls: decoy = a random non-truth candidate ranked the same way (expected uniform rank);
          shuffled reference = role r-1 reference frames taken from another selected group.
Writes results/stage3.json (+ stage3_rows.jsonl).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT/'scripts'))
from common import (term_pool, term_probe, pulse_matrix, smooth3, cosine, KEYED, PROBE_SUFFIXES,  # noqa: E402
                    suffix_fill, json_dump, STREAMS)
from evs_candidates import CandidateDecoder  # noqa: E402

METRICS = ('avg4', 'inv4', 'inv_both', 'hit')


def pick_rows(rows, per_role, seed):
    """Stratified: round-robin over sources, random order within a source."""
    rng = np.random.default_rng(seed)
    out = []
    for role in (2, 3):
        by = {}
        for r in rows:
            if r['role'] == role:
                by.setdefault(r['source'], []).append(r)
        for v in by.values():
            rng.shuffle(v)
        srcs = sorted(by)
        picked, i = [], 0
        while len(picked) < per_role and any(by.values()):
            s = srcs[i % len(srcs)]
            if by[s]:
                picked.append(by[s].pop())
            i += 1
        out += picked
    return out


def build_candidates(masked_T, true_mask_r, triples, role, suffixes=PROBE_SUFFIXES):
    """(C, S, K, 33) plaintext candidate frames: j0..j3 true, j4..j6 from `triples` (mask bytes),
    unknown j7..j10 (role 3: j7..j9) set to the probe suffix bytes."""
    C, K = len(triples), len(masked_T)
    unknown = [7, 8, 9, 10] if role != 3 else [7, 8, 9]
    base = masked_T.copy()
    for j in range(11):
        if j not in unknown and j not in (4, 5, 6):
            base[:, 1 + KEYED[j]] ^= true_mask_r[j]
    out = np.broadcast_to(base, (C, len(suffixes), K, 33)).copy()
    for t, j in enumerate((4, 5, 6)):
        out[:, :, :, 1 + KEYED[j]] ^= triples[:, t][:, None, None]
    for s, suf in enumerate(suffixes):
        fill = suffix_fill(suf, len(unknown))
        for t, j in enumerate(unknown):
            out[:, s, :, 1 + KEYED[j]] = fill[t]
    return out


def metrics(Q, valid, ref):
    """Q (C, S, K, 640) int16, valid (C, S, K) bool, ref (K, 640) float -> dict of (C,) arrays."""
    A = np.abs(Q.astype(np.float64))
    avg4 = cosine(smooth3(A), ref[None, None]).mean(1)                         # (C, K)
    allv = valid.all(1)                                                        # (C, K)
    inv = (Q == Q[:, :1]).all(1) & allv[..., None]                             # (C, K, 640)
    A0 = A[:, 0]
    s_inv = smooth3(A0*inv)
    inv4 = cosine(ref[None], s_inv)
    m = smooth3(inv.astype(np.float64)) > 0
    inv_both = cosine(ref[None]*m, smooth3(A0)*m)
    ref_n = ref/np.maximum(ref.max(-1, keepdims=True), 1e-12)
    hit = (ref_n[None]*s_inv).sum(-1)/(s_inv.sum(-1) + 1e-12)
    return dict(avg4=avg4.mean(1), inv4=inv4.mean(1), inv_both=inv_both.mean(1), hit=hit.mean(1),
                inv_nonzero=(inv & (Q[:, 0] != 0)).sum(-1).mean(1), all_valid=allv.all(1))


def zsum(M, idx=None):
    """Sum of z-scores of the four metrics over pool rows idx (default all)."""
    idx = np.arange(len(M['avg4'])) if idx is None else idx
    z = np.zeros(len(idx))
    for k in METRICS:
        v = M[k][idx]
        sd = v.std(ddof=1)
        z += (v - v.mean())/sd if sd > 0 else 0
    return z


def rank_of(score, i):
    """1 + number of OTHER pool members scoring >= score[i] (pessimistic for ties)."""
    return int((score >= score[i]).sum())


def flag_free(dec, clear_group, masked_group, true_mask, role, triples, history):
    """(C,) bool: some probe suffix gives a flag-free full-group decode; also (S, C) per-suffix ok."""
    dec.reset()
    if len(history):
        dec.feed(history)
    fr_idx = np.arange(role, 60, 4)
    C = len(triples)
    cands_T = build_candidates(masked_group[fr_idx], true_mask[role], triples, role)   # (C, S, 15, 33)
    ok = np.zeros((len(PROBE_SUFFIXES), C), bool)
    todo = np.arange(C)
    for s in range(len(PROBE_SUFFIXES)):
        if not len(todo):
            break
        for a in range(0, len(todo), 1000):
            sel = todo[a:a + 1000]
            g = np.broadcast_to(clear_group, (len(sel), 60, 33)).copy()
            g[:, fr_idx] = cands_T[sel, s]
            r = dec.eval(g, pcm=False)
            ok[s, sel] = ((r.diag['bfi_out'] == 0) & (r.diag['ber_detect'] == 0)).all(1) & (r.status == 0)
        todo = todo[~ok[:s + 1, todo].any(0)]
    return ok.any(0), ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-role', type=int, default=40)
    ap.add_argument('--random', type=int, default=2000)
    ap.add_argument('--seed', type=int, default=7)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    Z = np.load(HERE/'results'/'groups.npz')
    rows = json.loads((HERE/'results'/'groups.json').read_text())['rows']
    picked = pick_rows(rows, a.per_role, a.seed)
    out_rows = []
    jl = open(HERE/'results'/'stage3_rows.jsonl', 'w')
    streams = {}
    t_all = time.time()
    with term_pool(2) as pool, term_probe() as tp, CandidateDecoder(rate=8000, jobs=2) as dec:
        for n, row in enumerate(picked):
            t0 = time.time()
            gid, role = row['id'], row['role']
            clear, masked, mask, ctx = Z['clear'][gid], Z['masked'][gid], Z['mask'][gid], Z['ctx'][gid]
            cyc = row['scored_cycles']
            T = np.array([4*c + role for c in cyc])
            R = T - 1
            # oracle reference: true role r-1 pulses (true context)
            rr = tp.light(clear[R], ctx=ctx[R])
            P_ref, okr = pulse_matrix(rr)
            assert okr.all()
            ref = smooth3(np.abs(P_ref.astype(np.float64)))
            # shuffled-reference control: role r-1 frames of another selected group
            other = picked[(n + len(picked)//2) % len(picked)]
            oT = np.array([4*c + other['role'] - 1 for c in other['scored_cycles']])
            ro = tp.light(Z['clear'][other['id']][oT], ctx=Z['ctx'][other['id']][oT])
            P_o, _ = pulse_matrix(ro)
            P_o = np.resize(P_o, (len(T), 640)) if len(P_o) < len(T) else P_o[:len(T)]
            ref_shuf = smooth3(np.abs(P_o.astype(np.float64)))
            # candidate triples: truth first
            true_t = mask[role, 4:7].astype(np.uint8)
            tv = int(true_t[0]) << 16 | int(true_t[1]) << 8 | int(true_t[2])
            draws = rng.choice(1 << 24, size=a.random + 1, replace=False)
            draws = draws[draws != tv][:a.random]
            triples = np.concatenate([[tv], draws])
            triples = np.stack([(triples >> 16) & 255, (triples >> 8) & 255, triples & 255], 1).astype(np.uint8)
            C = len(triples)
            M = {k: np.zeros(C) for k in METRICS + ('inv_nonzero',)}
            Ms = {k: np.zeros(C) for k in METRICS}
            allv = np.zeros(C, bool)
            for c0 in range(0, C, 250):
                cand = build_candidates(masked[T], mask[role], triples[c0:c0 + 250], role)
                Cc, S, K = cand.shape[:3]
                cctx = np.broadcast_to(ctx[T], (Cc, S, K, 5)).reshape(-1, 5)
                rec = pool.light(cand.reshape(-1, 33), ctx=cctx, stop_at_pulses=True).reshape(Cc, S, K)
                Q, valid = pulse_matrix(rec)
                m = metrics(Q, valid, ref)
                ms = metrics(Q, valid, ref_shuf)
                for k in METRICS + ('inv_nonzero',):
                    M[k][c0:c0 + Cc] = m[k]
                for k in METRICS:
                    Ms[k][c0:c0 + Cc] = ms[k]
                allv[c0:c0 + Cc] = m['all_valid']
            za = zsum(M)
            zs = zsum(Ms)
            decoy = int(rng.integers(1, C))
            res = dict(id=gid, source=row['source'], start=row['start'], role=role, n_scored=len(T),
                       pool_a=C, rank_a=rank_of(za, 0), z_true_a=round(float(za[0]), 3),
                       rank_a_metric={k: rank_of(M[k], 0) for k in METRICS},
                       rank_decoy_a=rank_of(za, decoy), rank_shuffled_ref_a=rank_of(zs, 0),
                       true_metrics={k: round(float(M[k][0]), 4) for k in METRICS},
                       random_metric_mean={k: round(float(M[k][1:].mean()), 4) for k in METRICS},
                       random_metric_sd={k: round(float(M[k][1:].std(ddof=1)), 4) for k in METRICS},
                       inv_nonzero_true=round(float(M['inv_nonzero'][0]), 2),
                       probe_decodes_all_valid=int(allv.sum()))
            # (b) flag-free pool
            src = row['source']
            if src not in streams:
                streams[src] = np.load(STREAMS/(src + '.npz'))['frames'].astype(np.uint8)
            hist = streams[src][:row['start']]
            ff, ff_s = flag_free(dec, clear, masked, mask, role, triples, hist)
            idx = np.concatenate([[0], np.flatnonzero(ff[1:]) + 1])
            zb = zsum(M, idx)
            res.update(truth_flag_free=bool(ff[0]), truth_flag_free_per_suffix=ff_s[:, 0].tolist(),
                       random_flag_free=int(ff[1:].sum()), pool_b=int(len(idx)), rank_b=rank_of(zb, 0),
                       z_true_b=round(float(zb[0]), 3))
            if len(idx) > 1:
                res['rank_decoy_b'] = rank_of(zb, int(rng.integers(1, len(idx))))
            res['seconds'] = round(time.time() - t0, 1)
            out_rows.append(res)
            jl.write(json.dumps(res) + '\n')
            jl.flush()
            print(n, gid, role, row['source'], 'K', len(T), 'rank_a', res['rank_a'], '/', C, 'z', res['z_true_a'],
                  'rank_b', res['rank_b'], '/', res['pool_b'], 'decoy', res['rank_decoy_a'], 'shuf', res['rank_shuffled_ref_a'],
                  'ff_true', res['truth_flag_free'], '%.1fs' % res['seconds'], flush=True)
    summary = {}
    for role in (2, 3, 'all'):
        rs = [r for r in out_rows if role == 'all' or r['role'] == role]
        if not rs:
            continue
        s = {}
        for key, pool_key in (('rank_a', 'pool_a'), ('rank_b', 'pool_b'), ('rank_decoy_a', 'pool_a'),
                              ('rank_shuffled_ref_a', 'pool_a')):
            rk = np.array([r[key] for r in rs])
            s[key] = dict(n=len(rk), top1=int((rk == 1).sum()), top16=int((rk <= 16).sum()), top32=int((rk <= 32).sum()),
                          median=float(np.median(rk)), mean=round(float(rk.mean()), 1),
                          quartiles=[float(np.percentile(rk, q)) for q in (25, 75)], max=int(rk.max()),
                          hist={'1': int((rk == 1).sum()), '2-16': int(((rk > 1) & (rk <= 16)).sum()),
                                '17-32': int(((rk > 16) & (rk <= 32)).sum()), '33-200': int(((rk > 32) & (rk <= 200)).sum()),
                                '>200': int((rk > 200).sum())})
        for k in METRICS:
            rk = np.array([r['rank_a_metric'][k] for r in rs])
            s['rank_a_' + k] = dict(top1=int((rk == 1).sum()), top32=int((rk <= 32).sum()), median=float(np.median(rk)))
        s['pool_b_size_median'] = float(np.median([r['pool_b'] for r in rs]))
        s['truth_flag_free'] = int(sum(r['truth_flag_free'] for r in rs))
        s['z_true_a_median'] = float(np.median([r['z_true_a'] for r in rs]))
        summary[str(role)] = s
    json_dump(dict(args=vars(a), seconds=round(time.time() - t_all, 1), summary=summary, rows=out_rows),
              HERE/'results'/'stage3.json')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
