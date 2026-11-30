"""Verifier rerun slice: synthetic case 69 (role 3, 5 LR frames), the one reported double-beat.

Independent of decoylib.enumerate_gate: decodes ALL 65,536 (j8, j9) candidates on ALL LR frames with the FULL
LIGHT decode (no stop_at_pulses, no early exit), ANDs canonical_termination over frames, scores survivors with
pulse.mdct_cos, and compares the survivor sets and scores with the study's npz receipts.
Enumerations: truth prefix, and the near_j7 decoy (j7 = study's value).  Oracles as in the study (true context,
true role r-1 reference, true LR set / stationary pairs, true j0..j6, j10 clear for role 3).
At most 2 probe workers.  Writes verify/rerun_case69.json.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

V = Path(__file__).resolve().parent
ROOT = V.parents[3]
HC = ROOT/'work/handoff-check'
sys.path.insert(0, str(HC/'synthetic'))
sys.path.insert(0, str(HC/'probe'))
from common import term_pool, term_probe, canonical_termination  # noqa: E402
from pulse import pulse_matrix, mdct_cos, KIND_PULSES  # noqa: E402

GID = 69
Z = np.load(HC/'synthetic'/'results'/'groups.npz')
d = json.loads((V.parent/'results'/'syn_decoys.json').read_text())
row = [r for r in d['rows'] if r['id'] == GID][0]
S0 = np.load(V.parent/'results'/'syn_decoys_scores.npz')
clear, masked, mask, ctx = Z['clear'][GID], Z['masked'][GID], Z['mask'][GID], Z['ctx'][GID]
role = row['role']
POS = [1 + 3*j for j in range(11)]

out = dict(case=GID, role=role)
t0 = time.time()
with term_probe() as tp, term_pool(2) as pool:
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
    prev_i = [i for i in range(nL) if stat[i] and stat_prev[i]]
    self_ii = [(i, i2) for i in range(nL) for i2 in range(nL) if L[i2] == L[i] + 4 and stat[i] and stat[i2]]
    # sanity: masked ^ mask == clear on keyed positions of the role's frames
    chk = masked[L].copy()
    for j in range(11):
        chk[:, POS[j]] ^= mask[role, j]
    out['unmask_matches_clear'] = bool((chk == clear[L]).all())

    def score(Q):
        prev = np.mean([mdct_cos(Q[:, i], P_prev[i][None]) for i in prev_i], 0)
        selfv = np.mean([mdct_cos(Q[:, i], Q[:, i2]) for i, i2 in self_ii], 0)
        return prev, selfv

    t_prev, t_self = [float(v[0]) for v in score(P_true[None])]
    out.update(n_lr=int(nL), prev_pairs=len(prev_i), self_pairs=len(self_ii), truth_prev=t_prev, truth_self=t_self,
               study_truth_prev=row['truth_prev'], study_truth_self=row['truth_self'])
    j7_decoy = row['near_j7_decoy']['value']
    for name, j7, tag in (('truth_prefix', int(mask[role, 7]), 'c69_truth'), ('near_j7', j7_decoy, 'c69_near_j70')):
        cm = mask[role].copy()
        cm[7] = j7
        base = masked[L].copy()
        for j in range(11):
            if j not in (8, 9):
                base[:, POS[j]] ^= cm[j]
        cand = np.arange(65536)
        ok_all = np.ones(65536, bool)
        Qs = []
        for k in range(nL):
            fr = np.broadcast_to(base[k], (65536, 33)).copy()
            fr[:, POS[8]] ^= (cand >> 8).astype(np.uint8)
            fr[:, POS[9]] ^= (cand & 255).astype(np.uint8)
            rec = pool.light(fr, ctx=np.broadcast_to(ctx[L[k]], (65536, 5)))          # full decode
            ok_all &= canonical_termination(rec, fr)['ok']
            Q, _ = pulse_matrix(rec)
            Qs.append(Q)
        surv = np.flatnonzero(ok_all)
        Qsv = np.stack([q[surv] for q in Qs], 1)
        prev, selfv = score(Qsv)
        idx_s = S0[tag + '_idx']
        res = dict(survivors=int(len(surv)), study_survivors=int(len(idx_s)),
                   identical_survivor_set=bool(np.array_equal(np.sort(idx_s), surv)))
        if name == 'truth_prefix':
            tc = int(mask[role, 8])*256 + int(mask[role, 9])
            res['truth_survives'] = bool(tc in set(surv.tolist()))
            w = surv != tc
        else:
            w = np.ones(len(surv), bool)
        # compare scores with the study's npz (same order after sorting by idx)
        o = np.argsort(idx_s)
        sp, ss = S0[tag + '_prev'][o], S0[tag + '_self'][o]
        if res['identical_survivor_set']:
            res['max_abs_prev_diff_vs_study'] = float(np.abs(sp - prev).max())
            res['max_abs_self_diff_vs_study'] = float(np.abs(ss - selfv).max())
        pw, sw = prev[w], selfv[w]
        b = int(np.argmax(pw))
        both = (pw >= t_prev) & (sw >= t_self)
        res.update(best_prev=float(pw[b]), self_of_best_prev=float(sw[b]), best_self=float(sw.max()),
                   prev_of_best_self=float(pw[int(np.argmax(sw))]), n_beat_prev=int((pw >= t_prev).sum()),
                   n_beat_self=int((sw >= t_self).sum()), n_beat_both=int(both.sum()),
                   double_beat_values=[(float(a), float(c)) for a, c in zip(pw[both], sw[both])])
        out[name] = res
        print(name, json.dumps(res), flush=True)
out['seconds'] = round(time.time() - t0, 1)
(V/'rerun_case69.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
