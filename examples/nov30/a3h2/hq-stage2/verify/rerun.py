"""Verifier rerun (adversarial check of work/a3h2/hq-stage2).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/rerun.py new  [--k 6]
    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/verify/rerun.py base --ids 83,106,...

mode 'new' : NEW evaluation-source role-1 cases that the study did not run (selected by a NEW seed, 9091,
             round-robin over sources), NEW tie-break seed (7919*id + 104729).  Per case:
               - S176 over all 65,536 (j5, j6)  (enum probe, score mode; the study's scoring code path)
               - baseline control: children of the top-256 (j5, j6) by S176, ranked by S200 (= study stage2.py 'base')
               - d2, re-implemented here from protocol.md (top-4096 by S176 -> max_j7 S200 -> top P=16 ->
                 max_j8 S224 -> top N=16)
               - Stage 4 with the study's stage4.stage4_prefix (enum probe) on the 16 d2 prefixes
               - decision re-implemented here: primary (self strictly first among all classes) with the
                 frozen floor 0.85152 and without; secondary top100; truth-prefix-removed pools.
mode 'base': baseline control (and S176 (j5,j6) rank) on given case ids with the study's tie seed 7919*id.
LABELS (true mask) only locate the truth and score outcomes.  Writes ONLY under verify/results/.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

assert os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'
HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY/'scripts'))
import numpy as np  # noqa: E402

from common import Role1, EnumPool, term_probe, tie_key, split_of, ROWS  # noqa: E402
import stage4  # noqa: E402

OUT = HERE/'results'
FLOOR = 0.85152            # study results/floor.json (calibrated on tuning, registered before evaluation)
B6, P, N = 4096, 16, 16
STUDY_EVAL_RUN = [83, 106, 80, 22, 63, 103, 109, 74, 15, 57, 97, 75, 12, 59]


def new_ids(k, seed=9091):
    rng = np.random.default_rng(seed)
    by = {}
    for r in ROWS:
        if r['role'] == 1 and split_of(r) == 'evaluation' and r['id'] not in STUDY_EVAL_RUN:
            by.setdefault(r['source'], []).append(r['id'])
    for s in sorted(by):
        rng.shuffle(by[s])
    out = []
    while any(by.values()) and len(out) < k:
        for s in sorted(by):
            if by[s] and len(out) < k:
                out.append(by[s].pop(0))
    return out


def S(r, pool, js, tuples, H):
    res = pool.map(r.frame_jobs(js, tuples, H))
    return np.stack([x[0] for x in res]).mean(0)


def order(score, keys, seed):
    return np.lexsort((tie_key(keys, seed), -np.asarray(score, np.float64)))


def rank_in(rows, truth):
    h = np.flatnonzero((rows == truth[None]).all(1))
    return int(h[0]) + 1 if len(h) else None


def stage2_all(r, pool, seed, do_d2=True):
    truth = r.case.truth
    xy = np.arange(65536)
    p56 = np.stack([xy >> 8, xy & 255], 1).astype(np.uint8)
    kn = np.repeat(r.known[None], 65536, 0)
    s176 = S(r, pool, [5, 6], p56, 176)
    o176 = order(s176, np.concatenate([kn, p56], 1), seed)
    out = dict(rank56_S176=rank_in(p56[o176], truth[5:7]))
    nb = 256 if not do_d2 else B6
    top = p56[o176[:nb]]
    c7 = np.concatenate([np.repeat(top, 256, 0), np.tile(np.arange(256), nb)[:, None]], 1).astype(np.uint8)
    s200 = S(r, pool, [5, 6, 7], c7, 200)
    # baseline control: children of the top-256 pairs (first 256*256 rows of c7), ranked by S200
    cb, sb = c7[:65536], s200[:65536]
    ob = order(sb, np.concatenate([np.repeat(r.known[None], 65536, 0), cb], 1), seed)
    out['base_rank'] = rank_in(cb[ob], truth[5:8])
    out['base_rank_tie_incl'] = None if out['base_rank'] is None else int((sb >= sb[ob][out['base_rank'] - 1]).sum())
    if not do_d2:
        return out, None
    mx7 = s200.reshape(B6, 256).max(1)
    o56 = order(mx7, np.concatenate([np.repeat(r.known[None], B6, 0), top], 1), seed)
    U = top[o56]
    out['rank56_maxS200'] = rank_in(U, truth[5:7])
    topP = U[:P]
    c78 = np.concatenate([np.repeat(topP, 65536, 0), np.tile(p56, (P, 1))], 1).astype(np.uint8)
    s224 = S(r, pool, [5, 6, 7, 8], c78, 224).reshape(P*256, 256)
    mx8 = s224.max(1)
    pref = c78[::256, :3]
    o = order(mx8, np.concatenate([np.repeat(r.known[None], len(pref), 0), pref], 1), seed)
    ranked = pref[o]
    out['d2_rank'] = rank_in(ranked, truth[5:8])
    out['d2_rank_tie_incl'] = None if out['d2_rank'] is None else int((mx8 >= mx8[o][out['d2_rank'] - 1]).sum())
    return out, ranked[:N]


def classes(parts, keep):
    M, Pv, Sv, K, PF = [], [], [], [], []
    for i, p in enumerate(parts):
        if keep[i] and len(p['masks']):
            M.append(p['masks']); Pv.append(p['prev']); Sv.append(p['self']); K.append(p['keys'])
            PF.append(np.full(len(p['masks']), i))
    if not M:
        return None
    M, Pv, Sv, K, PF = map(np.concatenate, (M, Pv, Sv, K, PF))
    uk, first, inv = np.unique(K, return_index=True, return_inverse=True)
    # consistency: every member of a class carries the same prev/self
    dev = float(max(np.abs(Pv - Pv[first][inv]).max(), np.nan_to_num(np.abs(Sv - Sv[first][inv])).max()))
    return dict(M=M, K=K, uk=uk, first=first, inv=inv, prev=Pv[first].astype(np.float64),
                self=Sv[first].astype(np.float64), member_dev=dev)


def decide(c, truth, jf, rule='all', floor=None):
    if c is None:
        return dict(outcome='abstain', reason='empty pool', n_classes=0)
    cmp = np.full(11, 255, np.int64)
    cmp[10] = (0xff << jf) & 0xff
    teq = ((c['M'] & cmp) == (truth & cmp)).all(1)
    tcls = int(c['inv'][np.flatnonzero(teq)[0]]) if teq.any() else None
    pv, sf = c['prev'], c['self']
    n = len(pv)
    sel = int(np.argmax(pv))
    top_tied = int((pv == pv[sel]).sum())
    d = dict(n_classes=n, selected_prev=float(pv[sel]), selected_self=None if np.isnan(sf[sel]) else float(sf[sel]),
             top_prev_tied=top_tied, truth_in_pool=tcls is not None,
             selected_self_rank_all=None if np.isnan(sf[sel]) else int((sf > sf[sel]).sum()) + 1)
    if tcls is not None:
        d['truth_prev_rank'] = int((pv > pv[tcls]).sum()) + 1
        d['truth_self_rank'] = None if np.isnan(sf[tcls]) else int((sf > sf[tcls]).sum()) + 1
        d['truth_prev'] = float(pv[tcls])
    if np.isnan(sf[sel]):
        d.update(outcome='abstain', reason='no self pair')
        return d
    if rule == 'all':
        comp = np.ones(n, bool)
    else:
        comp = np.zeros(n, bool)
        comp[np.argsort(-pv, kind='stable')[:int(rule[3:])]] = True
    comp[sel] = False
    if comp.any() and not (sf[sel] > np.nanmax(np.where(comp, sf, -np.inf))):
        d.update(outcome='abstain', reason='self not first')
        return d
    if floor is not None and pv[sel] < floor:
        d.update(outcome='abstain', reason='below floor')
        return d
    d['outcome'] = 'exact' if (tcls is not None and sel == tcls) else 'wrong_accept'
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['new', 'base'])
    ap.add_argument('--k', type=int, default=6)
    ap.add_argument('--ids', default='')
    ap.add_argument('--seed_off', type=int, default=104729)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/'rerun').mkdir(exist_ok=True)
    if a.mode == 'new':
        ids = [int(x) for x in a.ids.split(',')] if a.ids else new_ids(a.k)
        jl = open(OUT/'rerun_new.jsonl', 'a')
    else:
        ids = [int(x) for x in a.ids.split(',')]
        jl = open(OUT/'rerun_base.jsonl', 'a')
    print('ids', ids, flush=True)
    with EnumPool(2) as pool, term_probe() as tp0, term_probe() as tp1:
        for cid in ids:
            row = ROWS[cid]
            assert row['role'] == 1 and split_of(row) == 'evaluation'
            t0 = time.time()
            r = Role1(cid, tp0)
            truth = r.case.truth
            if a.mode == 'base':
                seed = 7919*cid
                s2, _ = stage2_all(r, pool, seed, do_d2=False)
                out = dict(id=cid, source=row['source'], n_lr=int(len(r.L)), n_scored=int(len(r.cyc)), seed=seed, **s2,
                           seconds=round(time.time() - t0, 1))
                jl.write(json.dumps(out) + '\n'); jl.flush()
                print(out, flush=True)
                continue
            seed = 7919*cid + a.seed_off
            s2, prefs8 = stage2_all(r, pool, seed)
            t2 = time.time() - t0
            prefixes = [np.concatenate([r.known, p]).astype(np.int64) for p in prefs8]
            parts = stage4.run_prefixes(r, prefixes, pool.probes, [tp0, tp1])
            jf = stage4.j10_free_bits(r, tp0)
            is_t = np.array([bool((p[5:8] == truth[5:8]).all()) for p in prefixes])
            call = classes(parts, np.ones(len(parts), bool))
            crem = classes(parts, ~is_t) if is_t.any() else None
            res = dict(main={}, removed={})
            for rule in ('all', 'top100'):
                for fl, fv in (('floor', FLOOR), ('nofloor', None)):
                    res['main'][rule + '_' + fl] = decide(call, truth, jf, rule, fv)
                    if crem is not None:
                        res['removed'][rule + '_' + fl] = decide(crem, truth, jf, rule, fv)
            out = dict(id=cid, gid=row['gid'], source=row['source'], n_lr=int(len(r.L)), n_scored=int(len(r.cyc)),
                       n_self_pairs=len(r.pairs), tie_seed=seed, stage2=s2, truth_prefix_handed_on=bool(is_t.any()),
                       j10_free_bits=jf, survivors=[p['info']['n_survivors'] for p in parts],
                       stage4_seconds=[p['info']['seconds'] for p in parts],
                       class_member_dev=None if call is None else call['member_dev'],
                       outcomes={k: {kk: vv['outcome'] for kk, vv in v.items()} for k, v in res.items()},
                       decisions=res, seconds_stage2=round(t2, 1), seconds=round(time.time() - t0, 1))
            sv = {}
            for i, p in enumerate(parts):
                if len(p['masks']):
                    sv['p%d_masks' % i] = p['masks'].astype(np.uint8)
                    sv['p%d_prev' % i] = p['prev'].astype(np.float32)
                    sv['p%d_self' % i] = p['self'].astype(np.float32)
            sv['is_truth_prefix'] = is_t
            np.savez_compressed(OUT/'rerun'/('new_case%d.npz' % cid), **sv)
            jl.write(json.dumps(out, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)) + '\n')
            jl.flush()
            print(cid, row['source'], 'lr', out['n_lr'], 'stage2', s2, 'outcomes', out['outcomes'],
                  'ncls', None if call is None else len(call['prev']), '%.0fs' % out['seconds'], flush=True)


if __name__ == '__main__':
    main()
