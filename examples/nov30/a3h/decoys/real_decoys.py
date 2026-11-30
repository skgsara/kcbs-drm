"""Part (b): Stage 4 on decoy prefixes around the handoff's claimed key, real group 43752489.

    python3 work/a3h/decoys/real_decoys.py [--n-random 10000] [--decoys 10]

TEST-capture read (explicitly allowed for this test; development evidence only): load.py parses the DataUnit dump
contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin and its key file; only group 43752489 is used.
The claimed key (load.CLAIM) is a HYPOTHESIS, not ground truth; it plays the role of 'truth' below.

Decode model (as work/handoff-check/real_stage4.py): the group under the claimed key, LIGHT chain from reset ->
per-frame context; candidate frames of one role are decoded with LIGHT + that context (exact, since a role-r frame's
context is left by the unchanged claimed role r-1 frame).  'prev' and 'self' pairs: both frames stationary F8 under
the claim.  The LR frame set of the role comes from the claimed decode (role 3 includes the FA frame 23).

Per role r = 1, 2, 3:
 1. Stage-3-like score: triple positions tj = (j5, j6, j7) for role 1 (j0..j4 text-known), (j4, j5, j6) for roles 2-3.
    Earlier bytes at the claim, later unknown bytes (role 1: j8..j10; role 2: j7..j10; role 3: j7..j9) replaced by the
    handoff's 4 probe suffixes; metrics avg4/inv4/inv_both/hit (synthetic/stage3.metrics) against the CLAIMED role
    r-1 pulses (role 0 is exact: text-keyed) on the role's prev-pair frames; z-sum within a pool of the claim + N
    random distinct triples.  Decoys = top --decoys WRONG triples.
 2. Near decoys (byte-by-byte view): all 256 values of j6, then of j7, with every earlier byte at the claim and later
    bytes probed; the top wrong value of each becomes a one-byte-off prefix.
 3. Enumerations of (j8, j9) (65,536) under the canonical-termination gate on all the role's LR frames (early exit):
    claim prefix (control; reproduces real_stage4.json mode A), each decoy (remaining prefix byte and j10 at the claim),
    near_j6, near_j7, and for roles 2-3 the top-2 decoys with j7 also wrong (random).
 4. Survivors scored by prev / self and compared with the claim; decision-rule simulation as in part (a).
Writes results/real_decoys.json (+ _scores.npz).
"""
import argparse
import sys
import time

import numpy as np

from decoylib import (HC, RESULTS, term_pool, term_probe, pulse_matrix, KEYED, KIND_PULSES, base_frames,
                      enumerate_gate, pair_scores, summarize_vs_truth, json_dump, sha256)

sys.path.insert(0, str(HC))
sys.path.insert(0, str(HC/'synthetic'))
from load import load_groups, claim_mask, TARGET, DUMP, KEYS  # noqa: E402
from evs_candidates import group_frames_from_du, unmask_group  # noqa: E402
from stage3 import metrics, zsum  # noqa: E402
from common import smooth3, PROBE_SUFFIXES, suffix_fill  # noqa: E402
from pulse import ctx_from_stream  # noqa: E402

JS = (8, 9)
SEED = 20261130


def probe_candidates(fr_T, M_r, var_js, values, unknown):
    """(C, 4, K, 33) plaintext: bytes not in var_js/unknown at the claim M_r, var_js from values (C, len(var_js)),
    unknown positions set to the 4 probe suffixes."""
    base = fr_T.copy()
    for j in range(11):
        if j not in var_js and j not in unknown:
            base[:, 1 + KEYED[j]] ^= M_r[j]
    C, K = len(values), len(fr_T)
    out = np.broadcast_to(base, (C, len(PROBE_SUFFIXES), K, 33)).copy()
    for t, j in enumerate(var_js):
        out[:, :, :, 1 + KEYED[j]] ^= values[:, t].astype(np.uint8)[:, None, None]
    for si, suf in enumerate(PROBE_SUFFIXES):
        fill = suffix_fill(suf, len(unknown))
        for t, j in enumerate(unknown):
            out[:, si, :, 1 + KEYED[j]] = fill[t]
    return out


def stage3_scores(pool, fr_T, ctx_T, ref, M_r, var_js, values, unknown, chunk=250):
    C = len(values)
    Mx = {k: np.zeros(C) for k in ('avg4', 'inv4', 'inv_both', 'hit')}
    for c0 in range(0, C, chunk):
        cand = probe_candidates(fr_T, M_r, var_js, values[c0:c0 + chunk], unknown)
        Cc, S, K = cand.shape[:3]
        rec = pool.light(cand.reshape(-1, 33), ctx=np.broadcast_to(ctx_T, (Cc, S, K, 5)).reshape(-1, 5),
                         stop_at_pulses=True).reshape(Cc, S, K)
        Q, valid = pulse_matrix(rec)
        m = metrics(Q, valid, ref)
        for k in Mx:
            Mx[k][c0:c0 + Cc] = m[k]
    return zsum(Mx), Mx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n-random', type=int, default=10000)
    ap.add_argument('--decoys', type=int, default=10)
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)
    G, _ = load_groups()
    fr = group_frames_from_du(G[TARGET])
    M = claim_mask()
    M[3, 10] = 0
    plain = unmask_group(fr, M, np.ones((4, 11), bool))
    out = dict(meta=dict(args=vars(a), seed=SEED, target=TARGET,
                         test_capture_reads=['%s (DataUnit dump; only group %d used)' % (DUMP, TARGET),
                                             '%s (key file, loaded by load.load_groups; not used)' % KEYS],
                         inputs_sha256={'dump': sha256(DUMP), 'keys': sha256(KEYS), 'load.py': sha256(HC/'load.py'),
                                        'hq_pulse_probe_term': sha256(HC/'synthetic'/'probe_term'/'hq_pulse_probe_term')},
                         claim={r: bytes(M[r]).hex() for r in range(4)},
                         oracle_conditions=['the claimed key stands in for truth (no ground truth exists)',
                                            'claimed role r-1 pulses as the prev reference (role 0: exact, text-keyed)',
                                            'claimed in-stream context for every candidate frame',
                                            'bytes outside the varied/enumerated set held at the claim']),
               roles={})
    save = {}
    t_all = time.time()
    n_enum = 0
    with term_probe() as tp, term_pool(2) as pool:
        rec = tp.light(plain, chain=True)
        ctx = ctx_from_stream(rec)
        lr = rec['kind'] == KIND_PULSES
        stat = lr & (plain[:, 0] == 0xF8) & (rec['is_transient'] == 0)
        P, _ = pulse_matrix(rec)
        for r in (1, 2, 3):
            t0 = time.time()
            L = np.array([f for f in range(r, 60, 4) if lr[f]])
            nL = len(L)
            prev_pairs = [(i, P[f - 1]) for i, f in enumerate(L) if stat[f] and stat[f - 1]]
            self_pairs = [(i, i2) for i, f in enumerate(L) for i2, f2 in enumerate(L) if f2 == f + 4 and stat[f] and stat[f2]]
            c_prev, c_self = [float(x[0]) for x in pair_scores(P[L][None], prev_pairs, self_pairs)]
            T = np.array([L[i] for i, _ in prev_pairs])
            ref = smooth3(np.abs(P[T - 1].astype(np.float64)))
            tj = (5, 6, 7) if r == 1 else (4, 5, 6)
            unknown = [j for j in range(tj[-1] + 1, 11) if not (r == 3 and j == 10)]
            claim_t = M[r, list(tj)]
            cv = int(claim_t[0]) << 16 | int(claim_t[1]) << 8 | int(claim_t[2])
            draws = rng.choice(1 << 24, size=a.n_random + 1, replace=False)
            draws = draws[draws != cv][:a.n_random]
            tv = np.concatenate([[cv], draws])
            vals = np.stack([(tv >> 16) & 255, (tv >> 8) & 255, tv & 255], 1).astype(np.uint8)
            z, Mx = stage3_scores(pool, fr[T], ctx[T], ref, M[r], tj, vals, unknown)
            order = np.argsort(-z[1:], kind='stable') + 1
            dec_idx = order[:a.decoys]
            res = dict(role=r, lr_frames=int(nL), lr_modes=''.join('%02x' % m for m in plain[L, 0]),
                       prev_pairs=len(prev_pairs), self_pairs=len(self_pairs),
                       claim_prev=round(c_prev, 4), claim_self=round(c_self, 4),
                       stage3=dict(varied=['j%d' % j for j in tj], probed=['j%d' % j for j in unknown], pool=int(len(z)),
                                   claim_rank=int((z >= z[0]).sum()), claim_z=round(float(z[0]), 3),
                                   claim_metrics={k: round(float(v[0]), 4) for k, v in Mx.items()},
                                   top_wrong=[dict(triple=bytes(vals[i]).hex(), z=round(float(z[i]), 3),
                                                   rank=int((z >= z[i]).sum()),
                                                   shared_with_claim=int((vals[i] == claim_t).sum())) for i in dec_idx]),
                       enums=[])
            jobs = [('claim', None, M[r].copy())]
            for k, i in enumerate(dec_idx):
                cm = M[r].copy()
                cm[list(tj)] = vals[i]
                jobs.append(('decoy', k, cm))
            if r != 1:
                for k, i in enumerate(dec_idx[:2]):
                    cm = M[r].copy()
                    cm[list(tj)] = vals[i]
                    j7 = int(rng.integers(0, 255))
                    cm[7] = j7 if j7 < M[r, 7] else j7 + 1
                    jobs.append(('decoy_j7', k, cm))
            for jn in (6, 7):
                unk = [j for j in range(jn + 1, 11) if not (r == 3 and j == 10)]
                v256 = np.arange(256, dtype=np.uint8)[:, None]
                zn, _ = stage3_scores(pool, fr[T], ctx[T], ref, M[r], (jn,), v256, unk)
                cvn = int(M[r, jn])
                wrong = [int(v) for v in np.argsort(-zn, kind='stable') if v != cvn]
                cm = M[r].copy()
                cm[jn] = wrong[0]
                jobs.append(('near_j%d' % jn, 0, cm))
                res['near_j%d' % jn] = dict(claim_rank_of_256=int((zn >= zn[cvn]).sum()), decoy_value='%02x' % wrong[0],
                                            decoy_rank=int((zn >= zn[wrong[0]]).sum()), decoy_z=round(float(zn[wrong[0]]), 3),
                                            claim_z=round(float(zn[cvn]), 3))
            claim_cidx = int(M[r, 8]) * 256 + int(M[r, 9])
            pooled = {'main': [], 'j7': [], 'near': []}
            for kind, k, cm in jobs:
                base = base_frames(fr[L], cm, JS)
                e = enumerate_gate(pool, base, ctx[L], JS)
                n_enum += 1
                prev, selfv = pair_scores(e['Q'], prev_pairs, self_pairs)
                pid = (e['Q'] == P[L][None]).all((1, 2)) if len(e['Q']) else np.zeros(0, bool)
                is_claim = (e['idx'] == claim_cidx) if kind == 'claim' else np.zeros(len(e['idx']), bool)
                ent = dict(kind=kind, k=k, prefix='%02x%02x%02x%02x' % tuple(cm[4:8]),
                           alive_after_frame=e['alive_after'], decoded_frames=e['decoded'],
                           survivors=int(len(e['idx'])), pulse_identical_to_claim=int(pid.sum()))
                if kind == 'claim':
                    ent['claim_passes_gate'] = bool(is_claim.any())
                ent.update(summarize_vs_truth(prev, selfv, c_prev, c_self, exclude=is_claim | pid))
                res['enums'].append(ent)
                tag = 'r%d_%s%s' % (r, kind, '' if k is None else k)
                save[tag + '_idx'] = e['idx'].astype(np.int32)
                save[tag + '_prev'] = prev.astype(np.float32)
                save[tag + '_self'] = selfv.astype(np.float32)
                w = ~(is_claim | pid)
                grp = {'decoy_j7': 'j7', 'near_j6': 'near', 'near_j7': 'near'}.get(kind, 'main')
                pooled[grp] += [('cp' if kind == 'claim' else 'wp', float(p), float(s)) for p, s in zip(prev[w], selfv[w])]
                print(r, kind, k, ent['prefix'], 'surv', ent['survivors'], 'margins', ent.get('margin_prev'), ent.get('margin_self'),
                      'beat_both', ent.get('n_beat_both'), flush=True)
            for grp in ('main', 'all'):
                cand = pooled['main'] if grp == 'main' else pooled['main'] + pooled['j7'] + pooled['near']
                labs = ['claim'] + [c[0] for c in cand]
                pv = np.array([c_prev] + [c[1] for c in cand])
                sv = np.array([c_self] + [c[2] for c in cand])
                sel = int(np.argmax(pv))
                acc = int(np.argmax(sv)) == sel
                res['rule_' + grp] = dict(pool=len(labs), selected=labs[sel], accepted=bool(acc),
                                          outcome=('accept_claim' if sel == 0 else 'ACCEPT_OTHER') if acc else 'abstain',
                                          claim_rank_prev=int((pv[1:] >= pv[0]).sum()) + 1,
                                          claim_rank_self=int((sv[1:] >= sv[0]).sum()) + 1,
                                          joint_selected=labs[int(np.argmax(pv + sv))])
            res['seconds'] = round(time.time() - t0, 1)
            out['roles'][r] = res
            print('role', r, 'claim %.4f/%.4f' % (c_prev, c_self), 'stage3 claim rank', res['stage3']['claim_rank'],
                  'rule', res['rule_main'], res['rule_all']['outcome'], '%.0fs' % res['seconds'], flush=True)
    out['meta']['seconds'] = round(time.time() - t_all, 1)
    out['meta']['n_enumerations'] = n_enum
    json_dump(out, RESULTS/'real_decoys.json')
    np.savez_compressed(RESULTS/'real_decoys_scores.npz', **save)


if __name__ == '__main__':
    main()
