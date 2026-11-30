"""Extension: more one-byte-off ('near') decoy prefixes, the family that came closest in the main runs.

    python3 work/a3h/decoys/near_ext.py --syn      # synthetic cases whose truth-prefix enumeration had survivors
    python3 work/a3h/decoys/near_ext.py --real     # group 43752489 (TEST capture, allowed; development evidence)

Near decoy at position jn in {6, 7}: every earlier byte TRUE (synthetic, ORACLE) / at the CLAIM (real), byte jn = the
k-th best WRONG value by the byte-by-byte Stage-3 score (syn_decoys.stage3_near / real_decoys.stage3_scores), later
bytes as in the main runs (j7 true/claim when jn = 6; j10 true/claim for roles 1-2), (j8, j9) enumerated under the
canonical-termination gate.  The main runs used k = 1; here k = 2..4 for synthetic cases with <= 6 LR frames,
k = 2..3 for 7..11 LR frames, and k = 2..4 for every real role.
The decision rule (argmax prev, accept only if also argmax self) is recomputed on the case's full pool: truth,
truth-prefix survivors, all main-run decoy survivors and these new survivors.
Writes results/near_ext_syn.json / results/near_ext_real.json (+ _scores.npz).
"""
import argparse
import json
import sys
import time

import numpy as np

from decoylib import (HC, RESULTS, term_pool, term_probe, pulse_matrix, KEYED, KIND_PULSES, base_frames,
                      enumerate_gate, pair_scores, summarize_vs_truth, json_dump)

JS = (8, 9)


def rule(t_prev, t_self, cand):
    """Pool = truth (unless t_prev is None: truth's prefix absent) + cand [(label, prev, self)]."""
    if t_prev is None:
        if not cand:
            return dict(pool=0, outcome='empty_pool')
        pv = np.array([c[1] for c in cand])
        sv = np.array([c[2] for c in cand])
        sel = int(np.argmax(pv))
        acc = int(np.argmax(sv)) == sel
        return dict(pool=len(cand), outcome='FALSE_ACCEPT' if acc else 'abstain', selected_prev=round(float(pv[sel]), 4),
                    selected_self=round(float(sv[sel]), 4))
    labs = ['truth'] + [c[0] for c in cand]
    pv = np.array([t_prev] + [c[1] for c in cand])
    sv = np.array([t_self] + [c[2] for c in cand])
    sel = int(np.argmax(pv))
    if not np.isfinite(sv).all():
        return dict(pool=len(labs), selected=labs[sel], outcome='no_self_pairs')
    acc = int(np.argmax(sv)) == sel
    return dict(pool=len(labs), selected=labs[sel], accepted=bool(acc),
                outcome=('correct_accept' if sel == 0 else 'FALSE_ACCEPT') if acc else 'abstain',
                truth_rank_prev=int((pv[1:] >= pv[0]).sum()) + 1, truth_rank_self=int((sv[1:] >= sv[0]).sum()) + 1,
                joint_selected=labs[int(np.argmax(pv + sv))],
                wrong_prefix_beating_truth_on_both=int(sum(1 for c in cand if c[0] == 'wp' and c[1] >= t_prev and c[2] >= t_self)))


def run_syn(pool, tp):
    from syn_decoys import stage3_near, SYN
    Z = np.load(SYN/'groups.npz')
    d = json.loads((RESULTS/'syn_decoys.json').read_text())
    S0 = np.load(RESULTS/'syn_decoys_scores.npz')
    SCORED = {r['id']: r['scored_cycles'] for r in json.loads((SYN/'groups.json').read_text())['rows']}
    rows, save = [], {}
    for x in d['rows']:
        tp_e = [e for e in x['enums'] if e['kind'] == 'truth'][0]
        if tp_e['n'] == 0 or x['n_self_pairs'] == 0:
            continue
        t0 = time.time()
        gid, role = x['id'], x['role']
        clear, masked, mask, ctx = Z['clear'][gid], Z['masked'][gid], Z['mask'][gid], Z['ctx'][gid]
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
        t_prev, t_self = x['truth_prev'], x['truth_self']
        ks = (1, 2, 3) if nL <= 6 else (1, 2)              # 0-based index into the wrong-value order (k = 2..4 / 2..3)
        res = dict(id=gid, role=role, n_lr=int(nL), truth_prev=t_prev, truth_self=t_self, enums=[])
        cand = []
        for e in x['enums']:                               # pool from the main run
            tag = 'c%d_%s%s' % (gid, e['kind'], '' if e['k'] is None else e['k'])
            p, s, idx = S0[tag + '_prev'], S0[tag + '_self'], S0[tag + '_idx']
            if e['kind'] == 'truth':
                keep = idx != int(mask[role, 8])*256 + int(mask[role, 9])
                cand += [('tp', float(a), float(b)) for a, b in zip(p[keep], s[keep])]
            else:
                cand += [('wp', float(a), float(b)) for a, b in zip(p, s)]
        for jn in (6, 7):
            zn = stage3_near(pool, clear, masked, mask, ctx, role, SCORED[gid], jn)
            tv = int(mask[role, jn])
            wrong = [int(v) for v in np.argsort(-zn, kind='stable') if v != tv]
            assert wrong[0] == x['near_j%d_decoy' % jn]['value'], 'stage-3 near order differs from the main run'
            for k in ks:
                cm = mask[role].copy()
                cm[jn] = wrong[k]
                e = enumerate_gate(pool, base_frames(masked[L], cm, JS), ctx[L], JS)
                prev, selfv = pair_scores(e['Q'], prev_pairs, self_pairs)
                pid = (e['Q'] == P_true[None]).all((1, 2)) if len(e['Q']) else np.zeros(0, bool)
                ent = dict(kind='near_j%d' % jn, k=k + 1, value=wrong[k], stage3_rank_of_256=int((zn >= zn[wrong[k]]).sum()),
                           survivors=int(len(e['idx'])), alive_after_frame=e['alive_after'],
                           pulse_identical_to_truth=int(pid.sum()))
                ent.update(summarize_vs_truth(prev, selfv, t_prev, t_self, exclude=pid))
                res['enums'].append(ent)
                tag = 'c%d_near_j%d_k%d' % (gid, jn, k + 1)
                save[tag + '_prev'] = prev.astype(np.float32)
                save[tag + '_self'] = selfv.astype(np.float32)
                save[tag + '_idx'] = e['idx'].astype(np.int32)
                cand += [('wp', float(a), float(b)) for a, b in zip(prev[~pid], selfv[~pid])]
        res['rule_all_with_ext'] = rule(t_prev, t_self, cand)
        res['rule_truth_prefix_absent'] = rule(None, None, [c for c in cand if c[0] == 'wp'])
        res['seconds'] = round(time.time() - t0, 1)
        rows.append(res)
        print(gid, role, nL, [(e['kind'], e['k'], e['survivors'], e.get('margin_prev'), e.get('margin_self'), e.get('n_beat_both'))
                              for e in res['enums']], res['rule_all_with_ext']['outcome'], res['rule_all_with_ext']['selected'],
              'absent:', res['rule_truth_prefix_absent']['outcome'], '%.0fs' % res['seconds'], flush=True)
    return rows, save


def run_real(pool, tp):
    from real_decoys import stage3_scores
    sys.path.insert(0, str(HC))
    from load import load_groups, claim_mask, TARGET
    from evs_candidates import group_frames_from_du, unmask_group
    from pulse import ctx_from_stream, smooth3
    d = json.loads((RESULTS/'real_decoys.json').read_text())
    S0 = np.load(RESULTS/'real_decoys_scores.npz')
    G, _ = load_groups()
    fr = group_frames_from_du(G[TARGET])
    M = claim_mask()
    M[3, 10] = 0
    plain = unmask_group(fr, M, np.ones((4, 11), bool))
    rec = tp.light(plain, chain=True)
    ctx = ctx_from_stream(rec)
    lr = rec['kind'] == KIND_PULSES
    stat = lr & (plain[:, 0] == 0xF8) & (rec['is_transient'] == 0)
    P, _ = pulse_matrix(rec)
    out, save = {}, {}
    for r in (1, 2, 3):
        t0 = time.time()
        base_res = d['roles'][str(r)]
        L = np.array([f for f in range(r, 60, 4) if lr[f]])
        prev_pairs = [(i, P[f - 1]) for i, f in enumerate(L) if stat[f] and stat[f - 1]]
        self_pairs = [(i, i2) for i, f in enumerate(L) for i2, f2 in enumerate(L) if f2 == f + 4 and stat[f] and stat[f2]]
        c_prev, c_self = base_res['claim_prev'], base_res['claim_self']
        T = np.array([L[i] for i, _ in prev_pairs])
        ref = smooth3(np.abs(P[T - 1].astype(np.float64)))
        cand = []
        claim_cidx = int(M[r, 8])*256 + int(M[r, 9])
        for e in base_res['enums']:
            tag = 'r%d_%s%s' % (r, e['kind'], '' if e['k'] is None else e['k'])
            p, s, idx = S0[tag + '_prev'], S0[tag + '_self'], S0[tag + '_idx']
            if e['kind'] == 'claim':
                keep = idx != claim_cidx
                cand += [('tp', float(a), float(b)) for a, b in zip(p[keep], s[keep])]
            else:
                cand += [('wp', float(a), float(b)) for a, b in zip(p, s)]
        res = dict(role=r, claim_prev=c_prev, claim_self=c_self, enums=[])
        for jn in (6, 7):
            unk = [j for j in range(jn + 1, 11) if not (r == 3 and j == 10)]
            zn, _ = stage3_scores(pool, fr[T], ctx[T], ref, M[r], (jn,), np.arange(256, dtype=np.uint8)[:, None], unk)
            cvn = int(M[r, jn])
            wrong = [int(v) for v in np.argsort(-zn, kind='stable') if v != cvn]
            assert '%02x' % wrong[0] == base_res['near_j%d' % jn]['decoy_value']
            for k in (1, 2, 3):
                cm = M[r].copy()
                cm[jn] = wrong[k]
                e = enumerate_gate(pool, base_frames(fr[L], cm, JS), ctx[L], JS)
                prev, selfv = pair_scores(e['Q'], prev_pairs, self_pairs)
                ent = dict(kind='near_j%d' % jn, k=k + 1, value='%02x' % wrong[k], stage3_rank_of_256=int((zn >= zn[wrong[k]]).sum()),
                           survivors=int(len(e['idx'])), alive_after_frame=e['alive_after'])
                ent.update(summarize_vs_truth(prev, selfv, c_prev, c_self))
                res['enums'].append(ent)
                tag = 'r%d_near_j%d_k%d' % (r, jn, k + 1)
                save[tag + '_prev'] = prev.astype(np.float32)
                save[tag + '_self'] = selfv.astype(np.float32)
                save[tag + '_idx'] = e['idx'].astype(np.int32)
                cand += [('wp', float(a), float(b)) for a, b in zip(prev, selfv)]
        res['rule_all_with_ext'] = rule(c_prev, c_self, cand)
        res['rule_claim_prefix_absent'] = rule(None, None, [c for c in cand if c[0] == 'wp'])
        b = [c for c in cand if c[0] == 'wp']
        bi = int(np.argmax([c[1] for c in b]))
        res['best_wrong_prefix_overall'] = dict(n=len(b), best_prev=round(b[bi][1], 4), its_self=round(b[bi][2], 4),
                                               best_self=round(max(c[2] for c in b), 4))
        res['seconds'] = round(time.time() - t0, 1)
        out[r] = res
        print(r, [(e['kind'], e['k'], e['value'], e['survivors'], e.get('margin_prev'), e.get('margin_self')) for e in res['enums']],
              res['rule_all_with_ext'], res['rule_claim_prefix_absent']['outcome'], '%.0fs' % res['seconds'], flush=True)
    return out, save


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--syn', action='store_true')
    ap.add_argument('--real', action='store_true')
    a = ap.parse_args()
    with term_pool(2) as pool, term_probe() as tp:
        if a.syn:
            t0 = time.time()
            rows, save = run_syn(pool, tp)
            json_dump(dict(seconds=round(time.time() - t0, 1), n_enumerations=sum(len(r['enums']) for r in rows), rows=rows),
                      RESULTS/'near_ext_syn.json')
            np.savez_compressed(RESULTS/'near_ext_syn_scores.npz', **save)
        if a.real:
            t0 = time.time()
            out, save = run_real(pool, tp)
            json_dump(dict(seconds=round(time.time() - t0, 1), n_enumerations=sum(len(r['enums']) for r in out.values()),
                           test_capture_reads=['contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin (group 43752489 only)',
                                               'contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz (loaded by load.py; not used)'],
                           roles=out), RESULTS/'near_ext_real.json')
            np.savez_compressed(RESULTS/'near_ext_real_scores.npz', **save)


if __name__ == '__main__':
    main()
