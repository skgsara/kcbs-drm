"""Stage-2 candidates for condition B (role 1), scored with the checkpointed enum probe.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/stage2.py --split tuning --n 14 [--tag x]

Per case, all scores are the beam study's Stage-2 score (mean over the role's scored frames of the masked
smooth3 cosine to role 0 on prefix-determined bins, a3hlib.det_cont; bit-identical, see validate_enum.json):
  S152[j5]       at H = 152 (256)
  S176[j5,j6]    at H = 176 (all 65,536, exhaustive)
  S200[j5,j6,j7] at H = 200 for the top-B6 (j5,j6) by S176 (B6 = 4096 -> 1,048,576), plus every j7 child of the
                 baseline beam's 256 (j5,j6) survivors
Candidates (ranked lists of j5..j7 prefixes handed to Stage 4):
  base   baseline control: byte-wise beam j5->j6->j7, width 256, hash tie-break (a3h/beam pipeline.stage2)
  tie    the baseline ranking handed on in whole tie groups (cost = tie-group-inclusive count)
  defer  deferred window: rank all B6*256 children by S200 (j5, j6 decided only after j7's bits are scored)
  self   defer's top-M (M = 2048) re-ranked by S200 + lam * SELF200 (same-role continuity on bins determined
         in both frames of consecutive stationary 0xF8 cycles); lam in {0.25, 0.5, 1}
  d224   defer's top-M re-ranked by max over j8 of the H = 224 score (marginalising j8, idea e)
Output per case: truth ranks under each candidate -> results/stage2_<split><tag>.jsonl
LABELS are used only to locate the truth in each ranking.
"""
import argparse
import json
import time

import numpy as np

from common import (Role1, EnumPool, term_probe, term_pool, role1_ids, split_of, RESULTS, tie_key, det_bins,  # noqa
                    smooth3f, KEYED, KIND_PULSES, set_bytes)

B6 = 4096
M = 2048
LAMS = (0.25, 0.5, 1.0)


def mean_score(pool, r, js, tuples, H, prefix=None, prefix_js=None):
    res = pool.map(r.frame_jobs(js, tuples, H, prefix=prefix, prefix_js=prefix_js))
    S = np.stack([x[0] for x in res], 0)               # (F, N)
    return S.mean(0), [x[1] for x in res]


def order_desc(score, tie):
    return np.lexsort((tie, -score.astype(np.float64)))


def rank_of(cands, scores_order, truth):
    """1-based rank of truth row in cands[scores_order]; None if absent."""
    hit = np.flatnonzero((cands[scores_order] == truth[None]).all(1))
    return int(hit[0]) + 1 if len(hit) else None


def tie_inclusive(scores_sorted, rank):
    """number of candidates with score >= the score at `rank` (1-based)."""
    if rank is None:
        return None
    s = scores_sorted[rank - 1]
    return int((scores_sorted >= s).sum())


def self_det(r, tp_pool, cands, H):
    """same-role continuity on bins determined (H) in both frames of each stationary 0xF8 self pair."""
    if not r.pairs:
        return np.full(len(cands), np.nan, np.float32)
    cyc = sorted({c for p in r.pairs for c in p})
    fr = np.stack([r.base5[cyc]]*len(cands), 0)          # (C, nc, 33)
    for i, j in enumerate((5, 6, 7)[:cands.shape[1]]):
        fr[:, :, 1 + KEYED[j]] ^= cands[:, i][:, None]
    ctx = np.broadcast_to(r.case.ctx[cyc], (len(cands), len(cyc), 5)).reshape(-1, 5)
    rec = tp_pool.light(fr.reshape(-1, 33), ctx=ctx, stop_at_pulses=True).reshape(len(cands), len(cyc))
    det = det_bins(rec.reshape(-1), H).reshape(len(cands), len(cyc), 640) & (rec['kind'] == KIND_PULSES)[..., None]
    A = np.abs(rec['pulses_raw']).astype(np.float32)
    pos = {c: i for i, c in enumerate(cyc)}
    out = []
    for a, b in r.pairs:
        d = det[:, pos[a]] & det[:, pos[b]]
        Sa = smooth3f(A[:, pos[a]] * d) * d
        Sb = smooth3f(A[:, pos[b]] * d) * d
        num = (Sa*Sb).sum(-1)
        den = np.sqrt((Sa*Sa).sum(-1) * (Sb*Sb).sum(-1))
        out.append(np.where(den > 0, num/np.maximum(den, 1e-12), 0.0))
    return np.mean(out, 0).astype(np.float32)


def run_case(cid, pool, tp, tp_pool):
    t0 = time.time()
    r = Role1(cid, tp)
    truth = r.case.truth
    seed = 7919*cid
    out = dict(id=cid, gid=r.row['gid'], source=r.row['source'], split=split_of(r.row), n_lr=int(len(r.L)),
               n_scored=int(len(r.cyc)), n_self_pairs=len(r.pairs))
    # ---------- S152, S176 (exhaustive)
    j5 = np.arange(256, dtype=np.uint8)[:, None]
    s152, st = mean_score(pool, r, [5], j5, 152)
    out['pre_tcq_branch_frames_j5'] = int(sum(x['pre_tcq_branches'] > 0 for x in st))
    xy = np.arange(65536)
    p56 = np.stack([xy >> 8, xy & 255], 1).astype(np.uint8)
    s176, _ = mean_score(pool, r, [5, 6], p56, 176)
    t56 = int(truth[5])*256 + int(truth[6])
    # ---------- baseline beam (width 256, hash tie-break; start_sec = 0 as in pipeline.stage2 cond B)
    o5 = order_desc(s152, tie_key(np.concatenate([np.repeat(truth[None, :5], 256, 0), j5], 1), seed))
    keep5 = o5[:256]                                    # all 256 (j5 step cannot lose the truth)
    cand6 = np.concatenate([np.repeat(keep5[:, None], 256, 0), np.tile(np.arange(256), 256)[:, None]], 1)
    sc6 = s176[cand6[:, 0]*256 + cand6[:, 1]]
    full6 = np.concatenate([np.repeat(truth[None, :5], len(cand6), 0), cand6], 1)
    o6 = order_desc(sc6, tie_key(full6, seed))
    keep6 = cand6[o6[:256]]
    out['base_j6_truth_rank'] = rank_of(cand6, o6, truth[5:7])
    # ---------- S200 on the union of baseline children and deferred top-B6 children
    o176 = order_desc(s176, tie_key(np.concatenate([np.repeat(truth[None, :5], 65536, 0), p56], 1), seed))
    top6 = p56[o176[:B6]]
    out['defer_j56_truth_rank_S176'] = rank_of(p56, o176, truth[5:7])
    par = np.unique(np.concatenate([top6, keep6]), axis=0)
    c7 = np.concatenate([np.repeat(par, 256, 0), np.tile(np.arange(256), len(par))[:, None]], 1).astype(np.uint8)
    s200, _ = mean_score(pool, r, [5, 6, 7], c7, 200)
    code7 = c7[:, 0].astype(np.int64)*65536 + c7[:, 1].astype(np.int64)*256 + c7[:, 2]
    look = dict(zip(code7.tolist(), range(len(code7))))
    full7 = np.concatenate([np.repeat(truth[None, :5], len(c7), 0), c7], 1)
    tk7 = tie_key(full7, seed)
    # baseline final step: children of keep6
    bc = np.concatenate([np.repeat(keep6, 256, 0), np.tile(np.arange(256), 256)[:, None]], 1)
    bi = np.array([look[int(a)*65536 + int(b)*256 + int(c)] for a, b, c in bc])
    ob = order_desc(s200[bi], tk7[bi])
    base_sorted = s200[bi][ob]
    rb = rank_of(c7[bi], ob, truth[5:8])
    out['base'] = dict(truth_rank=rb, truth_rank_tie_inclusive=tie_inclusive(base_sorted, rb),
                       top_tie_group=int((base_sorted == base_sorted[0]).sum()),
                       truth_in_top_tie=bool(rb is not None and base_sorted[rb - 1] == base_sorted[0]))
    # deferred: children of top-B6 by S176
    tset = set((int(a)*256 + int(b)) for a, b in top6)
    di = np.flatnonzero(np.array([((int(a)*256 + int(b)) in tset) for a, b in c7[:, :2]]))
    od = order_desc(s200[di], tk7[di])
    d_sorted = s200[di][od]
    rd = rank_of(c7[di], od, truth[5:8])
    out['defer'] = dict(n=int(len(di)), truth_rank=rd, truth_rank_tie_inclusive=tie_inclusive(d_sorted, rd),
                        top_tie_group=int((d_sorted == d_sorted[0]).sum()))
    # truth's own S200 and best sibling stats
    ti = look.get(int(truth[5])*65536 + int(truth[6])*256 + int(truth[7]))
    out['truth_S200'] = None if ti is None else float(s200[ti])
    out['best_S200'] = float(d_sorted[0])
    # ---------- self re-rank and d224 on defer's top-M
    topM = c7[di][od[:M]]
    sM = s200[di][od[:M]]
    tkM = tk7[di][od[:M]]
    inM = rank_of(topM, np.arange(len(topM)), truth[5:8])
    out['defer_topM_contains_truth'] = inM is not None
    selfM = self_det(r, tp_pool, topM, 200)
    out['self'] = {}
    for lam in LAMS:
        comb = sM + lam*np.nan_to_num(selfM, nan=0.0)
        o = order_desc(comb, tkM)
        rk = rank_of(topM, o, truth[5:8])
        out['self']['lam%.2f' % lam] = dict(truth_rank=rk, truth_rank_tie_inclusive=tie_inclusive(comb[o], rk))
    # d224: max over j8 of the H=224 score, for defer's top-256 only (cost)
    M2 = 256
    t8 = np.concatenate([np.repeat(topM[:M2], 256, 0), np.tile(np.arange(256), M2)[:, None]], 1).astype(np.uint8)
    s224, _ = mean_score(pool, r, [5, 6, 7, 8], t8, 224)
    mx = s224.reshape(M2, 256).max(1)
    o = order_desc(mx, tkM[:M2])
    rk = rank_of(topM[:M2], o, truth[5:8])
    out['d224_top256'] = dict(truth_rank=rk, truth_rank_tie_inclusive=tie_inclusive(mx[o], rk),
                              truth_rank_before=rank_of(topM[:M2], np.arange(M2), truth[5:8]))
    out['seconds'] = round(time.time() - t0, 1)
    np.savez_compressed(RESULTS/'stage2'/('case%d.npz' % cid), s152=s152.astype(np.float32), s176=s176.astype(np.float32),
                        topM=topM, selfM=selfM, s224=s224, defer_order=di[od[:M]], base_idx=bi[ob])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['tuning', 'evaluation'], required=True)
    ap.add_argument('--n', type=int, default=14)
    ap.add_argument('--ids', default='')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    (RESULTS/'stage2').mkdir(exist_ok=True, parents=True)
    ids = [int(x) for x in a.ids.split(',')] if a.ids else role1_ids(a.split)[:a.n]
    for i in ids:
        assert split_of(__import__('common').ROWS[i]) == a.split
    jl = open(RESULTS/('stage2_%s%s.jsonl' % (a.split, a.tag)), 'a')
    with EnumPool(2) as pool, term_probe() as tp, term_pool(2) as tp_pool:
        for cid in ids:
            o = run_case(cid, pool, tp, tp_pool)
            jl.write(json.dumps(o) + '\n')
            jl.flush()
            print(cid, o['source'], 'lr', o['n_lr'], 'base', o['base']['truth_rank'], 'tie', o['base']['truth_rank_tie_inclusive'],
                  'defer', o['defer']['truth_rank'], o['defer']['truth_rank_tie_inclusive'],
                  'self', {k: v['truth_rank'] for k, v in o['self'].items()}, 'd224', o['d224_top256']['truth_rank'],
                  '%.0fs' % o['seconds'], flush=True)


if __name__ == '__main__':
    main()
