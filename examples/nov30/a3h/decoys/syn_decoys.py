"""Part (a): Stage 4 on wrong (decoy) prefixes, synthetic labelled cases.

    python3 work/a3h/decoys/syn_decoys.py [--per-role 18] [--decoys 5] [--j7-per-role 9] [--ids ...]

Cases: the Stage-3 cases of work/handoff-check/synthetic (stage3.pick_rows(rows, 40, seed 7) on
results/groups.json / groups.npz), first --per-role of each role (2, 3).

Per case (role r; clear group, random mask, true in-stream context from groups.npz):
 1. Stage 3 recomputed (stage3.build_candidates / metrics / zsum, unchanged functions): j0..j3 TRUE,
    (j4,j5,j6) from a pool of truth + 2000 distinct random triples (seed 1000 + case id), j7..j10
    (role 3: j7..j9) replaced by the handoff's 4 probe suffixes, scored frames = the case's scored cycles,
    reference = TRUE role r-1 pulses (ORACLE, as in the handoff where role r-1 had been recovered).
 2. Decoy prefixes = the --decoys top-ranked WRONG triples by z-sum.
 3. Enumerations of (j8, j9) (65,536 each) on every LR-MDCT frame of the role (LR set from the true decode),
    exact LIGHT with the TRUE in-stream context (ORACLE: exact because role r-1 is the true predecessor),
    gated with canonical termination on all LR frames (early exit, decoylib.enumerate_gate):
      truth   : true j0..j7 (and j10 for role 2) -> the correct-prefix baseline (local uniqueness)
      decoy k : j4..j6 = decoy triple, j7 TRUE (ORACLE), j10 TRUE for role 2 (ORACLE); role 3 j10 clear
      decoy+j7: same, j7 = uniform random != true (first --j7-per-role cases per role, top 2 decoys)
 4. Survivors scored by
      prev : mean smooth3 cosine to the TRUE same-cycle role r-1 frame (ORACLE reference) over pairs where both
             frames are stationary F8 (from the true decode),
      self : mean smooth3 cosine between the candidate's own role-r frames in consecutive cycles, both
             stationary F8 (no oracle beyond the true prefix bytes j0..j3 that fix the frame types).
    and compared with the truth's prev/self.
 5. Decision-rule simulation per case on the pooled survivors (truth-prefix enumeration + all decoy
    enumerations of the case; j7 variants pooled separately): select argmax prev; accept only if the same
    candidate is argmax self; else abstain.
Writes results/syn_decoys.json, results/syn_decoys_rows.jsonl, results/syn_decoys_scores.npz.
"""
import argparse
import json
import sys
import time

import numpy as np

from decoylib import (HC, RESULTS, term_pool, term_probe, pulse_matrix, KEYED, KIND_PULSES, base_frames,
                      enumerate_gate, pair_scores, summarize_vs_truth, json_dump, sha256)

sys.path.insert(0, str(HC/'synthetic'))
from stage3 import pick_rows, build_candidates, metrics, zsum  # noqa: E402
from common import smooth3, PROBE_SUFFIXES, suffix_fill  # noqa: E402

SYN = HC/'synthetic'/'results'
JS = (8, 9)


def stage3_pool(pool, clear, masked, mask, ctx, role, scored_cycles, rng, n_random):
    T = np.array([4*c + role for c in scored_cycles])
    R = T - 1
    rr = pool.light(clear[R], ctx=ctx[R])
    P_ref, okr = pulse_matrix(rr)
    assert okr.all()
    ref = smooth3(np.abs(P_ref.astype(np.float64)))
    true_t = mask[role, 4:7].astype(np.int64)
    tv = int(true_t[0]) << 16 | int(true_t[1]) << 8 | int(true_t[2])
    draws = rng.choice(1 << 24, size=n_random + 1, replace=False)
    draws = draws[draws != tv][:n_random]
    tv_all = np.concatenate([[tv], draws])
    triples = np.stack([(tv_all >> 16) & 255, (tv_all >> 8) & 255, tv_all & 255], 1).astype(np.uint8)
    C = len(triples)
    M = {k: np.zeros(C) for k in ('avg4', 'inv4', 'inv_both', 'hit')}
    for c0 in range(0, C, 250):
        cand = build_candidates(masked[T], mask[role], triples[c0:c0 + 250], role)
        Cc, S, K = cand.shape[:3]
        cctx = np.broadcast_to(ctx[T], (Cc, S, K, 5)).reshape(-1, 5)
        rec = pool.light(cand.reshape(-1, 33), ctx=cctx, stop_at_pulses=True).reshape(Cc, S, K)
        Q, valid = pulse_matrix(rec)
        m = metrics(Q, valid, ref)
        for k in M:
            M[k][c0:c0 + Cc] = m[k]
    z = zsum(M)
    return triples, z


def stage3_near(pool, clear, masked, mask, ctx, role, scored_cycles, jn):
    """Byte-by-byte Stage-3 view: all 256 values of mask byte jn with j0..j(jn-1) TRUE (ORACLE) and the later
    unknown bytes (jn+1..10; role 3 ..9) replaced by the 4 probe suffixes; same four metrics against the TRUE
    role r-1 reference; z-sum within the 256-value pool.  Returns z (256,)."""
    T = np.array([4*c + role for c in scored_cycles])
    rr = pool.light(clear[T - 1], ctx=ctx[T - 1])
    P_ref, okr = pulse_matrix(rr)
    ref = smooth3(np.abs(P_ref.astype(np.float64)))
    unknown = [j for j in range(jn + 1, 11) if not (role == 3 and j == 10)]
    base = masked[T].copy()
    for j in range(jn):
        base[:, 1 + KEYED[j]] ^= mask[role, j]
    if role == 3:
        base[:, 1 + KEYED[10]] ^= mask[3, 10]
    K = len(T)
    cand = np.broadcast_to(base, (256, len(PROBE_SUFFIXES), K, 33)).copy()
    cand[:, :, :, 1 + KEYED[jn]] ^= np.arange(256, dtype=np.uint8)[:, None, None]
    for si, suf in enumerate(PROBE_SUFFIXES):
        fill = suffix_fill(suf, len(unknown))
        for t, j in enumerate(unknown):
            cand[:, si, :, 1 + KEYED[j]] = fill[t]
    cctx = np.broadcast_to(ctx[T], cand.shape[:3] + (5,)).reshape(-1, 5)
    rec = pool.light(cand.reshape(-1, 33), ctx=cctx, stop_at_pulses=True).reshape(cand.shape[:3])
    Q, valid = pulse_matrix(rec)
    return zsum(metrics(Q, valid, ref))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-role', type=int, default=16)
    ap.add_argument('--decoys', type=int, default=5)
    ap.add_argument('--j7-per-role', type=int, default=8)
    ap.add_argument('--random', type=int, default=2000)
    ap.add_argument('--ids', default='')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    Z = np.load(SYN/'groups.npz')
    rows = json.loads((SYN/'groups.json').read_text())['rows']
    s3rows = {r['id']: r for r in json.loads((SYN/'stage3.json').read_text())['rows']}
    picked_all = pick_rows(rows, 40, 7)
    picked = [r for role in (2, 3) for r in [x for x in picked_all if x['role'] == role][:a.per_role]]
    j7_ids = {r['id'] for role in (2, 3) for r in [x for x in picked if x['role'] == role][:a.j7_per_role]}
    if a.ids:
        keep = {int(x) for x in a.ids.split(',')}
        picked = [r for r in picked if r['id'] in keep]
    name = 'syn_decoys' + a.tag
    jl = open(RESULTS/(name + '_rows.jsonl'), 'w')
    out_rows, save = [], {}
    t_all = time.time()
    n_enum = 0
    with term_pool(2) as pool, term_probe() as tp:
        for n, row in enumerate(picked):
            t0 = time.time()
            gid, role = row['id'], row['role']
            clear, masked, mask, ctx = Z['clear'][gid], Z['masked'][gid], Z['mask'][gid], Z['ctx'][gid]
            rng = np.random.default_rng(1000 + gid)
            rf = np.arange(role, 60, 4)
            tr = tp.light(clear[rf], ctx=ctx[rf])
            L = rf[tr['kind'] == KIND_PULSES]
            tL = tr[tr['kind'] == KIND_PULSES]
            nL = len(L)
            P_true, _ = pulse_matrix(tL)
            stat = (clear[L, 0] == 0xF8) & (tL['is_transient'] == 0)
            rp = tp.light(clear[L - 1], ctx=ctx[L - 1])
            P_prev, okp = pulse_matrix(rp)
            stat_prev = okp & (clear[L - 1, 0] == 0xF8) & (rp['is_transient'] == 0)
            prev_pairs = [(i, P_prev[i]) for i in range(nL) if stat[i] and stat_prev[i]]
            self_pairs = [(i, i2) for i in range(nL) for i2 in range(nL) if L[i2] == L[i] + 4 and stat[i] and stat[i2]]
            t_prev, t_self = [float(x[0]) for x in pair_scores(P_true[None], prev_pairs, self_pairs)]
            # ---- Stage 3 ----
            triples, z = stage3_pool(pool, clear, masked, mask, ctx, role, row['scored_cycles'], rng, a.random)
            truth_rank = int((z >= z[0]).sum())
            order = np.argsort(-z[1:], kind='stable') + 1
            decoy_idx = order[:a.decoys]
            res = dict(id=gid, source=row['source'], start=row['start'], role=role, n_lr=int(nL),
                       n_stationary_f8=int(stat.sum()), n_prev_pairs=len(prev_pairs), n_self_pairs=len(self_pairs),
                       lr_modes=''.join('%02x' % m for m in clear[L, 0]),
                       block_end=tL['bit_tcq_block_end'].tolist(),
                       truth_prev=round(t_prev, 4), truth_self=round(t_self, 4) if np.isfinite(t_self) else None,
                       stage3_truth_rank=truth_rank, stage3_pool=int(len(z)), stage3_truth_z=round(float(z[0]), 3),
                       stage3_rank_in_handoff_check_run=s3rows[gid]['rank_a'] if gid in s3rows else None,
                       enums=[])
            jobs = [('truth', None, mask[role].copy(), None)]
            for k, di in enumerate(decoy_idx):
                cm = mask[role].copy()
                cm[4:7] = triples[di]
                jobs.append(('decoy', k, cm, di))
            if gid in j7_ids:
                for k, di in enumerate(decoy_idx[:2]):
                    cm = mask[role].copy()
                    cm[4:7] = triples[di]
                    j7 = int(rng.integers(0, 255))
                    cm[7] = j7 if j7 < mask[role, 7] else j7 + 1           # uniform over the 255 wrong values
                    jobs.append(('decoy_j7', k, cm, di))
            for jn in (6, 7):
                zn = stage3_near(pool, clear, masked, mask, ctx, role, row['scored_cycles'], jn)
                tv = int(mask[role, jn])
                res['near_j%d_truth_rank' % jn] = int((zn >= zn[tv]).sum())
                wrong = np.array([v for v in np.argsort(-zn, kind='stable') if v != tv])
                cm = mask[role].copy()
                cm[jn] = wrong[0]
                jobs.append(('near_j%d' % jn, 0, cm, None))
                res['near_j%d_decoy' % jn] = dict(value=int(wrong[0]), stage3_rank_of_256=int((zn >= zn[wrong[0]]).sum()),
                                                  z=round(float(zn[wrong[0]]), 3), truth_z=round(float(zn[tv]), 3))
            truth_cidx = int(mask[role, 8]) * 256 + int(mask[role, 9])
            pooled = {'main': [], 'j7': [], 'near': []}
            for kind, k, cm, di in jobs:
                base = base_frames(masked[L], cm, JS)
                e = enumerate_gate(pool, base, ctx[L], JS)
                n_enum += 1
                prev, selfv = pair_scores(e['Q'], prev_pairs, self_pairs)
                pid = (e['Q'] == P_true[None]).all((1, 2)) if len(e['Q']) else np.zeros(0, bool)
                is_truth = (e['idx'] == truth_cidx) if kind == 'truth' else np.zeros(len(e['idx']), bool)
                ent = dict(kind=kind, k=k, prefix_mask='%02x%02x%02x%02x' % tuple(cm[4:8]),
                           n_true_bytes_j4_j7=int((cm[4:8] == mask[role, 4:8]).sum()),
                           alive_after_frame=e['alive_after'], decoded_frames=e['decoded'],
                           survivors=int(len(e['idx'])), survivors_wrong=int((~is_truth).sum()),
                           pulse_identical_to_truth_wrong=int((pid & ~is_truth).sum()))
                if kind == 'truth':
                    ent['truth_passes_gate'] = bool(is_truth.any())
                if di is not None:
                    ent.update(stage3_rank=int((z >= z[di]).sum()), stage3_z=round(float(z[di]), 3))
                ent.update(summarize_vs_truth(prev, selfv, t_prev, t_self, exclude=is_truth | pid))
                res['enums'].append(ent)
                tag = 'c%d_%s%s' % (gid, kind, '' if k is None else k)
                save[tag + '_idx'] = e['idx'].astype(np.int32)
                save[tag + '_prev'] = prev.astype(np.float32)
                save[tag + '_self'] = selfv.astype(np.float32)
                w = ~(is_truth | pid)
                grp = {'decoy_j7': 'j7', 'near_j6': 'near', 'near_j7': 'near'}.get(kind, 'main')
                lab = 'tp' if kind == 'truth' else 'wp'
                pooled[grp] += [(lab, float(p), float(s)) for p, s in zip(prev[w], selfv[w])]
            # ---- decision-rule simulation ----
            for grp in ('main', 'j7', 'near', 'all'):
                cand = pooled['main'] + (pooled[grp] if grp in ('j7', 'near') else [])
                if grp == 'all':
                    cand = pooled['main'] + pooled['j7'] + pooled['near']
                if grp == 'j7' and not pooled['j7']:
                    continue
                labs = ['truth'] + [c[0] for c in cand]
                pv = np.array([t_prev] + [c[1] for c in cand])
                sv = np.array([t_self] + [c[2] for c in cand])
                sel = int(np.argmax(pv))                              # ties -> truth (index 0) first
                d = dict(pool=len(labs), selected=labs[sel])
                if np.isfinite(sv).all():
                    acc = int(np.argmax(sv)) == sel
                    d['accepted'] = bool(acc)
                    d['outcome'] = ('correct_accept' if sel == 0 else 'FALSE_ACCEPT') if acc else 'abstain'
                    jsel = int(np.argmax(0.5*(pv + sv)))
                    d['joint_selected'] = labs[jsel]
                    d['truth_rank_prev'] = int((pv[1:] >= pv[0]).sum()) + 1
                    d['truth_rank_self'] = int((sv[1:] >= sv[0]).sum()) + 1
                    d['wrong_prefix_beating_truth_on_both'] = int(sum(1 for c in cand if c[0] == 'wp' and c[1] >= t_prev and c[2] >= t_self))
                else:
                    d['outcome'] = 'no_self_pairs'
                res['rule_' + grp] = d
            res['seconds'] = round(time.time() - t0, 1)
            out_rows.append(res)
            jl.write(json.dumps(res) + '\n')
            jl.flush()
            ds = [e for e in res['enums'] if e['kind'] == 'decoy']
            print(n, gid, role, row['source'], 'nLR', nL, 'pairs', len(prev_pairs), len(self_pairs),
                  'truth %.3f/%.3f' % (t_prev, t_self), 's3rank', truth_rank,
                  'tp_surv', res['enums'][0]['survivors_wrong'],
                  'decoy_surv', [e['survivors'] for e in ds],
                  'decoy_mprev', [e.get('margin_prev') for e in ds], 'decoy_mself', [e.get('margin_self') for e in ds],
                  'near', [(e['kind'], e['survivors'], e.get('margin_prev'), e.get('margin_self')) for e in res['enums'] if e['kind'].startswith('near')],
                  'rule', res['rule_main'].get('outcome'), res['rule_all'].get('outcome'), '%.0fs' % res['seconds'], flush=True)
    meta = dict(args=vars(a), seconds=round(time.time() - t_all, 1), n_enumerations=n_enum,
                inputs_sha256={'groups.npz': sha256(SYN/'groups.npz'), 'groups.json': sha256(SYN/'groups.json'),
                               'stage3.py': sha256(HC/'synthetic'/'stage3.py'), 'common.py': sha256(HC/'synthetic'/'common.py'),
                               'hq_pulse_probe_term': sha256(HC/'synthetic'/'probe_term'/'hq_pulse_probe_term')},
                oracle_conditions=['true j0..j3 in Stage 3 and in every enumeration',
                                   'true j7 in decoy enumerations (except decoy_j7), true j10 for role 2',
                                   'near decoys: true j0..j5 (near_j6) or j0..j6 (near_j7); one byte wrong',
                                   'true in-stream LIGHT context for every candidate frame',
                                   'prev reference = true role r-1 pulses (same cycle)',
                                   'LR frame set and stationary-F8 pairs from the true decode (fixed by j0 / mode byte)'])
    json_dump(dict(meta=meta, rows=out_rows), RESULTS/(name + '.json'))
    np.savez_compressed(RESULTS/(name + '_scores.npz'), **save)


if __name__ == '__main__':
    main()
