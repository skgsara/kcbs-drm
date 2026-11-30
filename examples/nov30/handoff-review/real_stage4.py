"""Real-group Stage-4 uniqueness check for the handoff's claimed key on 43752489.

    python3 work/handoff-check/real_stage4.py

For roles 1-3 enumerate (j8, j9) = (p24, p27) jointly (65,536 pairs) with every other byte at the claim
(mode A); for roles 1-2 also (j9, j10) = (p27, p30) (mode B).  Each candidate decodes every LR-MDCT frame of
the role (exact LIGHT, claimed-stream context) and is tested with the decoder-side canonical TCQ termination
(synthetic/common.canonical_termination, positive control 11,158/11,158 genuine frames).  Survivors that are
not pulse-identical to the claim are ranked by two continuity statistics:
  prev  mean smooth3 cosine to the same-cycle role r-1 frame (the handoff's gate-6 statistic)
  self  mean smooth3 cosine to the same role, next cycle (not used by the handoff)
over pairs where both frames are stationary F8.  Writes real_stage4.json.  Claimed key = a hypothesis.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE/'synthetic'))
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, unmask_group  # noqa: E402
from common import term_probe, term_pool, canonical_termination, pulse_matrix, mdct_cos, KEYED, KIND_PULSES  # noqa: E402
sys.path.insert(0, str(HERE/'probe'))
from pulse import ctx_from_stream  # noqa: E402


def main():
    G, _ = load_groups()
    fr = group_frames_from_du(G[TARGET])
    M = claim_mask()
    plain = unmask_group(fr, M, np.ones((4, 11), bool))
    out = {}
    with term_probe() as tp, term_pool(2) as pool:
        rec = tp.light(plain, chain=True)
        ctx = ctx_from_stream(rec)
        lr = rec['kind'] == KIND_PULSES
        stat = lr & (plain[:, 0] == 0xF8) & (rec['is_transient'] == 0)
        P, _ = pulse_matrix(rec)
        for mode, js, roles in (('A', (8, 9), (1, 2, 3)), ('B', (9, 10), (1, 2))):
            for r in roles:
                L = np.array([f for f in range(r, 60, 4) if lr[f]])
                nL = len(L)
                prev_pairs = [(i, f - 1) for i, f in enumerate(L) if stat[f] and stat[f - 1]]
                self_pairs = [(i, i2) for i, f in enumerate(L) for i2, f2 in enumerate(L)
                              if f2 == f + 4 and stat[f] and stat[f2]]
                base = plain[L].copy()
                for j in js:   # remove the claimed mask byte -> ciphertext at these positions
                    base[:, 1 + KEYED[j]] ^= M[r, j]
                xy = np.arange(65536)
                cand = np.broadcast_to(base, (65536, nL, 33)).copy()
                cand[:, :, 1 + KEYED[js[0]]] ^= (xy >> 8).astype(np.uint8)[:, None]
                cand[:, :, 1 + KEYED[js[1]]] ^= (xy & 255).astype(np.uint8)[:, None]
                claim = int(M[r, js[0]]) * 256 + int(M[r, js[1]])
                canon = np.zeros((65536, nL), bool)
                pid = np.zeros((65536, nL), bool)
                sprev = np.zeros(65536, np.float32)
                sself = np.zeros(65536, np.float32)
                for c0 in range(0, 65536, 2048):
                    cc = cand[c0:c0 + 2048]
                    C = len(cc)
                    rr = pool.light(cc.reshape(-1, 33), ctx=np.broadcast_to(ctx[L], (C, nL, 5)).reshape(-1, 5))
                    rr = rr.reshape(C, nL)
                    canon[c0:c0 + C] = canonical_termination(rr, cc)['ok']
                    Q, _ = pulse_matrix(rr)
                    pid[c0:c0 + C] = (Q == P[L][None]).all(-1)
                    if prev_pairs:
                        sprev[c0:c0 + C] = np.mean([mdct_cos(Q[:, i], P[pf][None]) for i, pf in prev_pairs], 0)
                    if self_pairs:
                        sself[c0:c0 + C] = np.mean([mdct_cos(Q[:, i], Q[:, i2]) for i, i2 in self_pairs], 0)
                equiv = pid.all(1)                      # pulse-identical to the claim (incl. claim itself)
                S = canon.all(1)
                distinct = np.flatnonzero(S & ~equiv)
                res = dict(role=r, mode=mode, enumerated=['j%d' % j for j in js], lr_frames=int(nL),
                           prev_pairs=len(prev_pairs), self_pairs=len(self_pairs),
                           claim_canonical=bool(S[claim]), claim_equiv_class_size=int(equiv.sum()),
                           claim_equiv_class=['%02x%02x' % (x >> 8, x & 255) for x in np.flatnonzero(equiv)][:16],
                           per_frame_pass_rate_wrong=[round(float(x), 3) for x in canon[~equiv].mean(0)],
                           survivors_distinct=int(len(distinct)),
                           claim_prev=round(float(sprev[claim]), 4), claim_self=round(float(sself[claim]), 4))
                if len(distinct):
                    bp, bs = sprev[distinct], sself[distinct]
                    res.update(best_survivor_prev=round(float(bp.max()), 4), best_survivor_self=round(float(bs.max()), 4),
                               claim_rank_prev=int((bp >= sprev[claim]).sum()) + 1,
                               claim_rank_self=int((bs >= sself[claim]).sum()) + 1,
                               claim_rank_joint=int(((bp + bs) >= sprev[claim] + sself[claim]).sum()) + 1,
                               survivors_beating_claim_on_both=int(((bp >= sprev[claim]) & (bs >= sself[claim])).sum()),
                               margin_prev=round(float(sprev[claim] - bp.max()), 4),
                               margin_self=round(float(sself[claim] - bs.max()), 4))
                key = '%s_role%d' % (mode, r)
                out[key] = res
                print(key, json.dumps(res), flush=True)
    (HERE/'real_stage4.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
