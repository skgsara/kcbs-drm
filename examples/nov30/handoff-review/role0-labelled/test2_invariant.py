"""Test 2: the handoff's Stage 3 (pure-MDCT TCQ "invariant-bin" pre-ranking of
(p12, p15, p18)), with role 0 (fully known from the text tail) as the hidden, labelled target.

    python3 test2_invariant.py [--groups N] [--procs 2]   # -> results/test2_invariant.json

Setting per group (paired cycles P: role-0 AND role-1 frames are stationary 0xF8):
  * role 0: true j0..j3 (p0..p9) given; candidate (j4, j5, j6) = (p12, p15, p18);
    j7..j10 unknown -> the four probe suffixes 00000000 / ffffffff / 55aa55aa / aa55aa55
    are SET at payload bytes 21, 24, 27, 30 (pulse.invariant_bins convention).
  * reference: role 1 of the same cycle with ONLY its text-known j0..j4; its unknown
    j5..j10 are handled by the same 4-suffix rule (suffix pattern cycled over the six
    bytes), and only its invariant bins are kept: ref = smooth3(|Q0_ref| * inv_ref).
    No role-0 truth enters the reference.
  * metrics per frame, averaged over the paired frames (handoff 3.4):
      avg4     = mean_k cos(smooth3(|Q_k|), ref)
      inv4     = cos(ref, smooth3(|Q0| * inv))
      inv_both = cos(ref * m, smooth3(|Q0|) * m),   m = smooth3(inv) > 0
      hit      = sum(ref_norm * s) / (sum(s) + 1e-12), s = smooth3(|Q0| * inv),
                 ref_norm = ref / max(ref)   (our reading of "ref_norm")
    z-scored over the pool (ddof=1) and summed -> zsum; rank 1 = highest zsum.
  * pools: (a) truth + 2000 uniformly random triples (no filtering);
           (b) truth + the "flag-free" triples of a random draw of 5,668 (the handoff's
               larger pool size): every role-0 HQ LR-MDCT frame of the group (mode
               0xF8..0xFB, all cycles) reaches the TCQ pulses with BER_detect = 0 at
               hq_lr_dec exit for at least one of the four suffixes (a frame-wise witness
               for "some tail decodes"; a triple is dropped only when, for some frame,
               none of the 4 probe tails decodes);
           (c) "near-miss" stress pool (not in the handoff): truth + 2000 triples with the
               TRUE j4 (p12) and random (j5, j6).
  * negative control: the same candidate decodes scored against the role-1 reference of a
    different group of the same capture, >= 50 groups away (select_groups.py), on the
    cycles where that group's role 1 is stationary 0xF8 as well.
Decoding: probe LIGHT (full hq_lr_dec, reset context), ProbePool with --procs processes.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_all, NCYC  # noqa: E402
from pulse import (PulseProbe, ProbePool, PROBE_SUFFIXES, suffix_fill, smooth3,  # noqa: E402
                   invariant_bins, KIND_PULSES)

METRICS = ('avg4', 'inv4', 'inv_both', 'hit')
HQ_MODES = (0xF8, 0xF9, 0xFA, 0xFB)


def cos_rows(a, b):
    num = (a*b).sum(-1)
    den = np.sqrt((a*a).sum(-1) * (b*b).sum(-1))
    return np.where(den > 0, num/np.maximum(den, 1e-12), 0.0)


def reference(pp, g, cycles):
    """ref (len(cycles), 640) = smooth3(|Q0| * inv) of role 1 with known j0..j4 only."""
    fr, ks = g['frames'], g['ks16']
    rows = np.array([4*c + 1 for c in cycles])
    mask = np.zeros(11, np.uint8)
    mask[:5] = ks[11:16]
    inv = invariant_bins(pp, fr[rows], mask, unknown=list(range(5, 11)))
    vec = np.abs(inv.Q0.astype(np.float64)) * inv.inv
    return smooth3(vec), dict(ref_inv_nonzero=(vec > 0).sum(1).tolist(), ref_valid=inv.valid.all(0).tolist(),
                             ref_inv_bins=inv.inv.sum(1).tolist())


def metrics(Q, valid, ref):
    """Q (4, C, F, 640) int16, valid (4, C, F) bool, ref (F, 640) -> dict of (C,) averages
    over the F frames, plus per-candidate number of invariant nonzero bins."""
    A = np.abs(Q.astype(np.float32))
    S = smooth3(A).astype(np.float32)                               # (4, C, F, 640)
    inv = (Q[0] == Q[1]) & (Q[0] == Q[2]) & (Q[0] == Q[3]) & valid.all(0)[..., None]
    refb = ref[None].astype(np.float32)
    avg4 = np.mean([cos_rows(S[k], refb) for k in range(4)], 0)
    s_inv = smooth3(A[0] * inv).astype(np.float32)
    inv4 = cos_rows(refb, s_inv)
    m = smooth3(inv.astype(np.float32)) > 0
    inv_both = cos_rows(refb * m, S[0] * m)
    rmax = ref.max(-1, keepdims=True)
    ref_norm = np.where(rmax > 0, ref / np.maximum(rmax, 1e-12), 0.0)[None].astype(np.float32)
    hit = (ref_norm * s_inv).sum(-1) / (s_inv.sum(-1) + 1e-12)
    return dict(avg4=avg4.mean(-1), inv4=inv4.mean(-1), inv_both=inv_both.mean(-1), hit=hit.mean(-1),
                inv_nz=((A[0] * inv) > 0).sum(-1).mean(-1))


def zsum(M, idx):
    z = np.zeros(len(idx))
    zs = {}
    for k in METRICS:
        v = M[k][idx]
        sd = v.std(ddof=1)
        zk = (v - v.mean()) / sd if sd > 0 else np.zeros(len(v))
        zs[k] = zk
        z += zk
    return z, zs


def rank_info(z, ti_local):
    r = int((z > z[ti_local]).sum()) + 1
    ties = int((z == z[ti_local]).sum()) - 1
    return r, ties


def pool_report(M, idx, ti_local):
    z, zs = zsum(M, idx)
    r, ties = rank_info(z, ti_local)
    out = dict(size=int(len(idx)), truth_rank=r, truth_ties=ties, truth_zsum=float(z[ti_local]),
               zsum_top=float(np.sort(z)[-1]), zsum_second=float(np.sort(z)[-2]))
    for k in METRICS:
        v = M[k][idx]
        out['rank_' + k] = int((v > v[ti_local]).sum()) + 1
        out['z_' + k] = float(zs[k][ti_local])
        out['truth_' + k] = float(v[ti_local])
        out['pool_mean_' + k] = float(v.mean())
        out['pool_std_' + k] = float(v.std(ddof=1))
    return out


def run_group(pool_pp, pp1, Gall, row, n_random, n_draw, n_near, chunk, rng, procs=2):
    c = row['counter']
    g = Gall[c]
    fr, ks = g['frames'], g['ks16']
    P = list(row['paired'])
    hq = [cy for cy in range(NCYC) if fr[4*cy, 0] in HQ_MODES]          # role-0 HQ frames
    rows = np.array([4*cy for cy in hq])
    prow = np.array([hq.index(cy) for cy in P])
    ctrl_c = row['ctrl_counter']
    ctrl_cy = list(row['ctrl_cycles'])
    crow = np.array([hq.index(cy) for cy in ctrl_cy])
    ref, refinfo = reference(pp1, g, P)
    refc, refcinfo = reference(pp1, Gall[ctrl_c], ctrl_cy)
    truth = ks[4:7].astype(np.int64)
    # candidates: truth first, then n_draw distinct random triples != truth (pools a, b),
    # then n_near distinct triples with the TRUE j4 and random (j5, j6) (pool c)
    tkey = tuple(truth.tolist())
    draw, seen = [], {tkey}
    while len(draw) < n_draw:
        t = tuple(rng.integers(0, 256, 3).tolist())
        if t not in seen:
            seen.add(t)
            draw.append(t)
    near = []
    while len(near) < n_near:
        t = (tkey[0],) + tuple(rng.integers(0, 256, 2).tolist())
        if t not in seen:
            seen.add(t)
            near.append(t)
    cand = np.array([tkey] + draw + near, np.int64)
    C = len(cand)
    base = fr[rows].copy()
    for j in range(4):
        base[:, 1 + 3*j] ^= ks[j]
    M = {k: np.zeros(C) for k in METRICS + ('inv_nz',)}
    MC = {k: np.zeros(C) for k in METRICS + ('inv_nz',)}
    flag_free = np.zeros(C, bool)
    all4_ok = np.zeros(C, bool)
    for s in range(0, C, chunk):
        cc = cand[s:s + chunk]
        n = len(cc)
        frames = np.empty((4, n, len(rows), 33), np.uint8)
        for k, pat in enumerate(PROBE_SUFFIXES):
            f = np.repeat(base[None], n, 0)
            for q, j in enumerate((4, 5, 6)):
                f[:, :, 1 + 3*j] ^= cc[:, q][:, None].astype(np.uint8)
            fill = suffix_fill(pat, 4)
            for q, j in enumerate((7, 8, 9, 10)):
                f[:, :, 1 + 3*j] = fill[q]
            frames[k] = f
        flat = frames.reshape(-1, 33)
        rec = pool_pp.light(flat, chunk=max(1, -(-len(flat) // procs))).reshape(4, n, len(rows))
        ok = (rec['kind'] == KIND_PULSES) & (rec['ber_hq'] == 0)
        flag_free[s:s + n] = ok.any(0).all(-1)
        all4_ok[s:s + n] = ok.all(0).all(-1)
        valid = rec['kind'] == KIND_PULSES
        Q = np.where(valid[..., None], rec['pulses'], 0).astype(np.int16)
        mm = metrics(Q[:, :, prow], valid[:, :, prow], ref)
        for k in mm:
            M[k][s:s + n] = mm[k]
        mc = metrics(Q[:, :, crow], valid[:, :, crow], refc)
        for k in mc:
            MC[k][s:s + n] = mc[k]
    # pools (local index 0 = truth)
    idx_a = np.arange(0, 1 + n_random)
    ff = np.where(flag_free[1:1 + n_draw])[0] + 1
    idx_b = np.concatenate([[0], ff])
    idx_c = np.concatenate([[0], np.arange(1 + n_draw, 1 + n_draw + n_near)])
    out = dict(counter=c, capture=row['capture'], n_paired=len(P), paired=P, n_hq_frames=len(rows),
               ctrl_counter=ctrl_c, ctrl_cycles=ctrl_cy, truth_flag_free=bool(flag_free[0]),
               truth_all4_ok=bool(all4_ok[0]), n_draw=int(n_draw),
               draw_flag_free_rate=float(flag_free[1:1 + n_draw].mean()),
               draw_all4_ok_rate=float(all4_ok[1:1 + n_draw].mean()),
               near_flag_free_rate=float(flag_free[1 + n_draw:].mean()) if n_near else None,
               truth_inv_nonzero_mean=float(M['inv_nz'][0]),
               pool_inv_nonzero_mean=float(M['inv_nz'][1:1 + n_draw].mean()),
               ref=refinfo, ref_ctrl=refcinfo)
    out['pool_a'] = pool_report(M, idx_a, 0)
    out['pool_b'] = pool_report(M, idx_b, 0)
    out['ctrl_pool_a'] = pool_report(MC, idx_a, 0)
    out['ctrl_pool_b'] = pool_report(MC, idx_b, 0)
    if n_near:
        out['pool_c'] = pool_report(M, idx_c, 0)
        out['ctrl_pool_c'] = pool_report(MC, idx_c, 0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--groups', type=int, default=0)
    ap.add_argument('--procs', type=int, default=2)
    ap.add_argument('--n-random', type=int, default=2000)
    ap.add_argument('--n-draw', type=int, default=5668)
    ap.add_argument('--n-near', type=int, default=2000)
    ap.add_argument('--chunk', type=int, default=300)
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--out', default=str(HERE/'results/test2_invariant.json'))
    a = ap.parse_args()
    sel = json.loads((HERE/'results/selection.json').read_text())
    study = sel['study'][:a.groups] if a.groups else sel['study']
    Gall, _ = load_all()
    rng = np.random.default_rng(a.seed)
    res = []
    t0 = time.time()
    with ProbePool(procs=a.procs) as pool_pp, PulseProbe() as pp1:
        for k, row in enumerate(study):
            r = run_group(pool_pp, pp1, Gall, row, a.n_random, a.n_draw, a.n_near, a.chunk, rng, a.procs)
            res.append(r)
            print('[%d/%d] %d %s P=%d truthFF=%d ffrate=%.3f |b|=%d  rank a=%d b=%d c=%d (z %.2f/%.2f)  ctrl a=%d b=%d c=%d  refnz=%.1f (%.0fs)' % (
                k + 1, len(study), r['counter'], r['capture'], r['n_paired'], r['truth_flag_free'],
                r['draw_flag_free_rate'], r['pool_b']['size'], r['pool_a']['truth_rank'], r['pool_b']['truth_rank'],
                r.get('pool_c', {}).get('truth_rank', -1),
                r['pool_a']['truth_zsum'], r['pool_b']['truth_zsum'], r['ctrl_pool_a']['truth_rank'],
                r['ctrl_pool_b']['truth_rank'], r.get('ctrl_pool_c', {}).get('truth_rank', -1), float(np.mean(r['ref']['ref_inv_nonzero'])), time.time() - t0), flush=True)
            Path(a.out).write_text(json.dumps(dict(args=vars(a), groups=res), indent=1))


if __name__ == '__main__':
    main()
