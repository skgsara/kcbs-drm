"""Step 5a: blind byte-by-byte beam search over the TCQ-region bytes of one role, scored by a
continuity statistic, starting from the claimed j0..j3 (role 1: the text-known j0..j4).

This asks: does a statistic that the handoff did NOT select on ('self' = same role, cycle c vs
c+1, 80 ms apart; uses only that role's own frames, so it does not depend on the claimed keys of
the other roles) single out the claimed bytes when searched from scratch?  The same search with
the handoff's 'prev' statistic is run for comparison, and an adversarial run with j4 (role 1: j5)
forced != claimed shows how high a search can push each statistic with a wrong arithmetic path.

Search: positions in decode order; at each position every beam state x 256 values is scored by
the mean statistic over T common random fills of the remaining positions; the best B survive.
The last position is scored exactly.  Seeded; B = 16, T = 4 by default.
   python3 work/handoff-check/mdct/step5a_blind_beam.py
"""
import sys
import time

import numpy as np
from common import (Setup, ProbePool, PulseProbe, dump_json, decode_role, pair_stat, KEYED)

SEED = 4242


def score(pool, S, r, masks, kinds):
    """masks (K, 11) role-r mask rows -> {kind: (K,) statistic} on the 9 HQ frames."""
    idx = S.hq_frames(r)
    K = len(masks)
    fr = np.repeat(S.fr[idx][None], K, 0).copy()
    for j in range(11):
        fr[:, :, 1 + KEYED[j]] ^= masks[:, j][:, None]
    P, ok, _ = decode_role(pool, S, idx, fr)
    Pbf = {int(f): P[:, i] for i, f in enumerate(idx)}
    return {k: pair_stat(S, S.pairs(k, r), Pbf) for k in kinds}


def beam(pool, S, r, positions, kind, B=16, T=4, forbid_first_claimed=False, rng=None):
    claimed = S.M[r]
    states = [()]
    log = []
    for t, j in enumerate(positions):
        rest = positions[t + 1:]
        fills = rng.integers(0, 256, (T, len(rest))).astype(np.uint8) if rest else np.zeros((1, 0), np.uint8)
        nT = len(fills)
        rows = []
        for s in states:
            base = claimed.copy()
            base[list(positions[:t])] = s
            m = np.repeat(base[None], 256, 0)
            m[:, j] = np.arange(256)
            rows.append(m)
        cand = np.concatenate(rows)                                      # (len(states)*256, 11)
        full = np.repeat(cand[:, None], nT, 1).copy()                    # (C, nT, 11)
        if rest:
            full[:, :, rest] = fills[None]
        sc = score(pool, S, r, full.reshape(-1, 11), [kind])[kind].reshape(len(cand), nT).mean(1)
        if forbid_first_claimed and t == 0:
            sc[cand[:, j] == claimed[j]] = -np.inf
        order = np.argsort(-sc, kind='stable')
        keep = order[:B]
        new_states = [tuple(int(x) for x in cand[i, positions[:t + 1]]) for i in keep]
        ctuple = tuple(int(x) for x in claimed[positions[:t + 1]])
        cpos = [i for i, c in enumerate(cand) if tuple(int(x) for x in c[positions[:t + 1]]) == ctuple]
        crank = int((sc > sc[cpos[0]]).sum()) + 1 if cpos and np.isfinite(sc[cpos[0]]) else None
        log.append(dict(j=j, n_scored=int(len(cand)), claimed_prefix_rank=crank,
                        claimed_prefix_in_beam=ctuple in new_states,
                        top=[('%s' % bytes(new_states[i]).hex(), round(float(sc[keep[i]]), 5)) for i in range(min(4, len(keep)))]))
        states = new_states
    return states, log


def main(B=16, T=4):
    rng = np.random.default_rng(SEED)
    out = dict(seed=SEED, B=B, T=T)
    t0 = time.time()
    with ProbePool(procs=2) as pool, PulseProbe() as pp:
        S = Setup(pp)
        for r in (1, 2, 3):
            positions = list(range(5, 11)) if r == 1 else (list(range(4, 11)) if r == 2 else list(range(4, 10)))
            for kind in ('self', 'prev'):
                for adv in (False, True):
                    states, log = beam(pool, S, r, positions, kind, B, T, forbid_first_claimed=adv, rng=rng)
                    # final: exact stats of the surviving beam
                    masks = np.repeat(S.M[r][None], len(states), 0)
                    masks[:, positions] = np.array(states)
                    allst = score(pool, S, r, np.concatenate([S.M[r][None], masks]), ['prev', 'next', 'self'])
                    best = masks[0]
                    nmatch = int((best[positions] == S.M[r][positions]).sum())
                    key = 'role%d_%s%s' % (r, kind, '_adversarial' if adv else '')
                    out[key] = dict(positions=positions, log=log,
                                    best_mask=bytes(best).hex(), claimed_mask=bytes(S.M[r]).hex(),
                                    best_bytes_equal_claimed=nmatch, n_positions=len(positions),
                                    best_equals_claimed_except_last=bool(np.array_equal(best[positions[:-1]], S.M[r][positions[:-1]])),
                                    claimed_stats={k: round(float(v[0]), 5) for k, v in allst.items()},
                                    best_stats={k: round(float(v[1]), 5) for k, v in allst.items()})
                    print(key, 'best', bytes(best[positions]).hex(), 'claimed', bytes(S.M[r][positions]).hex(),
                          'match %d/%d' % (nmatch, len(positions)), 'claimed rank per step',
                          [x['claimed_prefix_rank'] for x in log], 'best stats', out[key]['best_stats'],
                          '%.0fs' % (time.time() - t0), flush=True)
    dump_json('step5a_beam.json', out)


if __name__ == '__main__':
    main(*[int(x) for x in sys.argv[1:]])
