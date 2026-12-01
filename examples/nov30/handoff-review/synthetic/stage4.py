"""Stage 4 false-positive load on synthetic labelled groups: exhaustive two-byte late-byte enumeration.

    python3 work/handoff-check/synthetic/stage4.py [--per-role 16] [--mode A|B] [--roles 2,3]

mode A: enumerate (j8, j9) = (p24, p27) jointly (65,536 mask pairs), j0..j7 and j10 TRUE.
        This is 2 of the 3 bytes of the handoff's Stage-4 search (p24, p27, p30), with the prefix
        (p12..p21) assumed correct.
mode B: enumerate (j9, j10) = (p27, p30), j0..j8 TRUE (role 2 only; role-3 j10 is clear) - puts the
        TCQ termination byte p30 under enumeration.
mode C: enumerate (j8, j10) = (p24, p30), j9 TRUE (role 2 only) - tests whether a wrong p24 behaves
        like a wrong p27 when p30 is free (needed for the 3-byte extrapolation).
For each candidate every LR-MDCT frame of the role is decoded (exact LIGHT, full hq_lr_dec, true
in-stream context).  Per candidate we record, for each such frame:
  flag_ok   kind == 1 and ber_detect == 0 at hq_lr_dec exit (the only decoder flags reachable here;
            no BER site exists in tcq_core_LR_dec / fine gains / LR BWE)
  canon     canonical TCQ arithmetic termination + zero padding (common.canonical_termination; the
            decoder-side equivalent of the handoff's 'probe-layout' bit-exact re-encode gate)
  pid       final pulses (inp_vector) identical to the truth's
  cos       pure-MDCT smooth3 cosine to the true same-cycle role r-1 pulses (scored frames only)
Survivors of canon on ALL the role's LR frames are re-checked with the exact candidate decoder on the
full 60-frame group at 48 kHz (bfi_out, ber_detect, clip_count on every frame).  A random subsample of
2000 candidates gets the same full-group flag check (8 kHz) to measure flags from non-LR role frames.
Writes results/stage4_<mode>.json (+ .jsonl rows).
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
from common import (term_pool, term_probe, pulse_matrix, smooth3, mdct_cos, KEYED, KIND_PULSES,  # noqa: E402
                    canonical_termination, json_dump, STREAMS)
from evs_candidates import CandidateDecoder  # noqa: E402
from stage3 import pick_rows  # noqa: E402


def enumerate_pairs(masked_L, true_mask_r, js):
    """(65536, nL, 33) plaintext frames: every j not in js at its true mask byte, js = (ja, jb) set
    to all (x, y) mask pairs; candidate index = x * 256 + y."""
    base = masked_L.copy()
    for j in range(11):
        if j not in js:
            base[:, 1 + KEYED[j]] ^= true_mask_r[j]
    xy = np.arange(65536)
    out = np.broadcast_to(base, (65536,) + base.shape).copy()
    out[:, :, 1 + KEYED[js[0]]] ^= (xy >> 8).astype(np.uint8)[:, None]
    out[:, :, 1 + KEYED[js[1]]] ^= (xy & 255).astype(np.uint8)[:, None]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-role', type=int, default=16)
    ap.add_argument('--mode', default='A', choices=['A', 'B', 'C'])
    ap.add_argument('--roles', default='2,3')
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--chunk', type=int, default=2048)
    ap.add_argument('--ids', default='', help='comma-separated group ids (subset of the picked cases)')
    ap.add_argument('--tag', default='', help='output name suffix')
    a = ap.parse_args()
    roles = [int(x) for x in a.roles.split(',')]
    if a.mode in ('B', 'C'):
        roles = [r for r in roles if r != 3]
    js = {'A': (8, 9), 'B': (9, 10), 'C': (8, 10)}[a.mode]
    rng = np.random.default_rng(a.seed + 100)
    Z = np.load(HERE/'results'/'groups.npz')
    rows = json.loads((HERE/'results'/'groups.json').read_text())['rows']
    # same stratified order as stage3; take the first per-role of each role
    picked = [r for r in pick_rows(rows, 40, a.seed) if r['role'] in roles]
    picked = [r for role in roles for r in [x for x in picked if x['role'] == role][:a.per_role]]
    if a.ids:
        keep = {int(x) for x in a.ids.split(',')}
        picked = [r for r in picked if r['id'] in keep]
    name = a.mode + a.tag
    out_rows = []
    jl = open(HERE/'results'/('stage4_%s_rows.jsonl' % name), 'w')
    streams = {}
    t_all = time.time()
    with term_pool(2) as pool, term_probe() as tp:
        for n, row in enumerate(picked):
            t0 = time.time()
            gid, role = row['id'], row['role']
            clear, masked, mask, ctx = Z['clear'][gid], Z['masked'][gid], Z['mask'][gid], Z['ctx'][gid]
            rf = np.arange(role, 60, 4)
            true_rec = tp.light(clear[rf], ctx=ctx[rf])
            L = rf[true_rec['kind'] == KIND_PULSES]                 # role's LR-MDCT frames
            tL = true_rec[true_rec['kind'] == KIND_PULSES]
            is_f8 = clear[L, 0] == 0xF8
            is_stat = is_f8 & (tL['is_transient'] == 0)
            scored = np.array([4*c + role for c in row['scored_cycles']])
            s_pos = np.searchsorted(L, scored)
            assert np.array_equal(L[s_pos], scored)
            P_true, _ = pulse_matrix(tL)
            rr = tp.light(clear[scored - 1], ctx=ctx[scored - 1])
            P_ref, okr = pulse_matrix(rr)
            assert okr.all()
            nL = len(L)
            cand = enumerate_pairs(masked[L], mask[role], js)       # (65536, nL, 33)
            truth = int(mask[role, js[0]]) * 256 + int(mask[role, js[1]])
            flag_ok = np.zeros((65536, nL), bool)
            canon = np.zeros((65536, nL), bool)
            pid = np.zeros((65536, nL), bool)
            pid_raw = np.zeros((65536, nL), bool)
            cosv = np.zeros((65536, len(scored)), np.float32)
            ar_end = np.zeros((65536, nL), np.int16)
            for c0 in range(0, 65536, a.chunk):
                cc = cand[c0:c0 + a.chunk]
                Cc = len(cc)
                rec = pool.light(cc.reshape(-1, 33), ctx=np.broadcast_to(ctx[L], (Cc, nL, 5)).reshape(-1, 5))
                rec = rec.reshape(Cc, nL)
                flag_ok[c0:c0 + Cc] = (rec['kind'] == KIND_PULSES) & (rec['ber_detect'] == 0)
                canon[c0:c0 + Cc] = canonical_termination(rec, cc)['ok']
                Q, _ = pulse_matrix(rec)
                pid[c0:c0 + Cc] = (Q == P_true[None]).all(-1)
                pid_raw[c0:c0 + Cc] = (rec['pulses_raw'] == tL['pulses_raw'][None]).all(-1)
                cosv[c0:c0 + Cc] = mdct_cos(Q[:, s_pos], P_ref[None])
                ar_end[c0:c0 + Cc] = rec['bit_ar_end']
            wrong = np.arange(65536) != truth
            res = dict(id=gid, source=row['source'], start=row['start'], role=role, mode=a.mode, enumerated=list(js),
                       n_lr=int(nL), n_f8=int(is_f8.sum()), n_f8_stationary=int(is_stat.sum()), n_scored=len(scored),
                       lr_modes=''.join('%02x' % m for m in clear[L, 0]),
                       block_end=tL['bit_tcq_block_end'].tolist(), true_ar_end=tL['bit_ar_end'].tolist(),
                       truth_flag_ok_all=bool(flag_ok[truth].all()), truth_canon_all=bool(canon[truth].all()))
            res['flag_free_all_f8'] = int(flag_ok[:, is_f8].all(1).sum())
            res['flag_free_all_lr'] = int(flag_ok.all(1).sum())
            res['per_frame_canon_rate_wrong'] = [round(float(x), 4) for x in canon[wrong].mean(0)]
            st = np.flatnonzero(is_stat)
            surv = []
            alive = wrong.copy()
            for k in st:                                            # frame order
                alive &= canon[:, k]
                surv.append(int(alive.sum()))
            res['survival_stationary_f8_wrong'] = surv
            res['expected_independent_stationary'] = [round(65535*float(np.prod(canon[wrong][:, st[:i + 1]].mean(0))), 3)
                                                      for i in range(len(st))]
            equiv = pid.all(1) & wrong                              # truth's equivalence class (pulse-identical)
            free_bits = [int(np.clip(16 + 24*j - min(res['block_end']), 0, 8)) for j in js]
            res['free_bits_after_min_block_end'] = free_bits
            S_all = canon.all(1)
            S_f8 = canon[:, is_f8].all(1)
            S_st = canon[:, is_stat].all(1)
            res['survivors_canon_stationary_f8'] = int((S_st & wrong).sum())
            res['survivors_canon_all_f8'] = int((S_f8 & wrong).sum())
            res['survivors_canon_all_lr'] = int((S_all & wrong).sum())
            res['pulse_identical_all_lr_wrong'] = int((pid.all(1) & wrong).sum())
            res['pulse_identical_all_f8_wrong'] = int((pid[:, is_f8].all(1) & wrong).sum())
            res['pulse_raw_identical_all_lr_wrong'] = int((pid_raw.all(1) & wrong).sum())
            res['pulse_identical_and_canon_all_lr_wrong'] = int((pid.all(1) & S_all & wrong).sum())
            distinct = np.flatnonzero(S_all & wrong & ~equiv)
            res['survivors_distinct_canon_all_lr'] = int(len(distinct))
            # classes: candidates differing only in bits after the smallest TCQ block end count once
            cls = {((x >> 8) >> free_bits[0], (x & 255) >> free_bits[1]) for x in distinct.tolist()}
            res['survivor_classes_canon_all_lr'] = len(cls)
            # MDCT continuity score (handoff gate 6 statistic) = mean cosine over scored frames
            score = cosv.mean(1)
            res['truth_score'] = round(float(score[truth]), 4)
            res['rank_truth_all_65536'] = int((score[~equiv] >= score[truth]).sum())
            for nm, S in (('canon_stationary_f8', S_st), ('canon_all_lr', S_all)):
                idx = np.flatnonzero(S & ~equiv)
                if truth in idx and len(idx) > 1:
                    sc = score[idx]
                    res['rank_truth_among_' + nm] = int((sc >= score[truth]).sum())
                    res['pool_' + nm] = int(len(idx))
                    oth = sc[idx != truth]
                    res['gap_truth_minus_best_other_' + nm] = round(float(score[truth] - oth.max()), 4)
            # top-200 by score among survivors of only the first 2 stationary frames (bigger pool)
            if len(st) >= 2:
                S2 = canon[:, st[:2]].all(1) & ~equiv
                idx = np.flatnonzero(S2)
                res['pool_canon_first2_stationary'] = int(len(idx))
                res['rank_truth_among_canon_first2_stationary'] = int((score[idx] >= score[truth]).sum())
            out_rows.append(res)
            # ---- full-group exact checks (candidate decoder) ----
            src = row['source']
            if src not in streams:
                streams[src] = np.load(STREAMS/(src + '.npz'))['frames'].astype(np.uint8)
            hist = streams[src][:row['start']]
            # full plaintext groups for a candidate subset
            base_role = masked[rf].copy()
            for j in range(11):
                if j not in js:
                    base_role[:, 1 + KEYED[j]] ^= mask[role, j]

            def groups_for(idx):
                g = np.broadcast_to(clear, (len(idx), 60, 33)).copy()
                rr_ = np.broadcast_to(base_role, (len(idx),) + base_role.shape).copy()
                rr_[:, :, 1 + KEYED[js[0]]] ^= (idx >> 8).astype(np.uint8)[:, None]
                rr_[:, :, 1 + KEYED[js[1]]] ^= (idx & 255).astype(np.uint8)[:, None]
                g[:, rf] = rr_
                return g

            with CandidateDecoder(rate=48000, jobs=2) as dec:
                if len(hist):
                    dec.feed(hist)
                surv_idx = np.flatnonzero(S_all)[:5000]
                r = dec.eval(groups_for(surv_idx), pcm=False)
                ok = ((r.diag['bfi_out'] == 0) & (r.diag['ber_detect'] == 0) & (r.diag['clip_count'] == 0)).all(1) & (r.status == 0)
                w_ = surv_idx != truth
                res['survivors_removed_by'] = dict(bfi_out=int(((r.diag['bfi_out'] != 0).any(1) & w_).sum()),
                                                   ber_detect=int(((r.diag['ber_detect'] != 0).any(1) & w_).sum()),
                                                   clip_count=int(((r.diag['clip_count'] != 0).any(1) & w_).sum()),
                                                   status=int(((r.status != 0) & w_).sum()),
                                                   in_nonlr_role_frame=int(((r.diag[:, np.setdiff1d(rf, L)]['ber_detect'] != 0).any(1) & w_).sum()) if len(np.setdiff1d(rf, L)) else 0)
                res['survivors_all_lr_full_group_flag_free'] = int(ok[surv_idx != truth].sum())
                res['truth_full_group_flag_free'] = bool(ok[surv_idx == truth].all()) if truth in surv_idx else None
                dec.reset(8000)
                if len(hist):
                    dec.feed(hist)
                sub = rng.choice(65536, 2000, replace=False)
                r = dec.eval(groups_for(sub), pcm=False)
                ok = ((r.diag['bfi_out'] == 0) & (r.diag['ber_detect'] == 0)).all(1) & (r.status == 0)
                res['random2000_full_group_flag_free'] = int(ok.sum())
                nonlr = np.setdiff1d(rf, L)
                res['n_nonlr_role_frames'] = int(len(nonlr))
            np.savez_compressed(HERE/'results'/('stage4_%s_case%d.npz' % (name, gid)), canon=canon, pid_all=pid.all(1),
                                flag_ok_all=flag_ok.all(1), score=score, truth=truth, L=L, is_stat=is_stat)
            res['seconds'] = round(time.time() - t0, 1)
            jl.write(json.dumps(res) + '\n')
            jl.flush()
            print(n, gid, role, row['source'], 'nLR', nL, 'nStat', int(is_stat.sum()), 'flagfreeF8', res['flag_free_all_f8'],
                  'surv_st', res['survivors_canon_stationary_f8'], 'surv_lr', res['survivors_canon_all_lr'],
                  'pid', res['pulse_identical_all_lr_wrong'], 'rank_surv', res.get('rank_truth_among_canon_all_lr'),
                  '/', res.get('pool_canon_all_lr'), 'rank_all', res['rank_truth_all_65536'],
                  'full_ff', res['survivors_all_lr_full_group_flag_free'], 'rnd2000ff', res['random2000_full_group_flag_free'],
                  '%.0fs' % res['seconds'], flush=True)
    json_dump(dict(args=vars(a), seconds=round(time.time() - t_all, 1), rows=out_rows),
              HERE/'results'/('stage4_%s.json' % name))


if __name__ == '__main__':
    main()
