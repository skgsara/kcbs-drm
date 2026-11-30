"""Step 5b: adversarial control for selection bias ("double dipping").

Coordinate ascent with EXACT scoring over the TCQ-region bytes of one role (claimed j0..j3;
role 1 also text-known j4), with the first searched byte forced != claimed so that the
arithmetic path is wrong from there on.  Objectives: 'prev' (the handoff's statistic), 'self'
(same role c -> c+1), and 'joint' = (prev + self)/2.  Starts: the beam results of step 5a for
the same objective (if any) plus random starts.  Sweeps until no byte improves (max 12 sweeps).
Reports how high a deliberately optimised wrong key gets on each statistic, and what it does
to the statistics it was not optimised for, next to the claimed key's values.
   python3 work/handoff-check/mdct/step5b_adversarial.py
"""
import json
import time

import numpy as np
from common import Setup, ProbePool, PulseProbe, dump_json, RESULTS
from step5a_blind_beam import score

SEED = 777


def objective(st, obj):
    return (st['prev'] + st['self'])/2 if obj == 'joint' else st[obj]


def ascent(pool, S, r, positions, start, obj, max_sweeps=12):
    cur = start.copy()
    first = positions[0]
    best = None
    for sweep in range(max_sweeps):
        improved = False
        for j in positions:
            m = np.repeat(cur[None], 256, 0)
            m[:, j] = np.arange(256)
            st = score(pool, S, r, m, ['prev', 'self', 'next'])
            v = objective(st, obj)
            if j == first:
                v[S.M[r][first]] = -np.inf
            k = int(np.argmax(v))
            if best is None or v[k] > best + 1e-12:
                improved = improved or (k != cur[j])
                cur[j] = k
                best = float(v[k])
        if not improved:
            break
    st = score(pool, S, r, cur[None], ['prev', 'self', 'next'])
    return cur, {k: round(float(v[0]), 5) for k, v in st.items()}, sweep + 1


def main(n_random=3):
    rng = np.random.default_rng(SEED)
    beam = json.loads((RESULTS/'step5a_beam.json').read_text())
    out = {}
    t0 = time.time()
    with ProbePool(procs=2) as pool, PulseProbe() as pp:
        S = Setup(pp)
        for r in (1, 2, 3):
            positions = list(range(5, 11)) if r == 1 else (list(range(4, 11)) if r == 2 else list(range(4, 10)))
            claimed_st = score(pool, S, r, S.M[r][None], ['prev', 'self', 'next'])
            claimed_st = {k: round(float(v[0]), 5) for k, v in claimed_st.items()}
            out['role%d_claimed' % r] = claimed_st
            for obj in ('prev', 'self', 'joint'):
                starts = []
                for kind in ([obj] if obj != 'joint' else ['prev', 'self']):
                    b = beam.get('role%d_%s_adversarial' % (r, kind))
                    if b:
                        starts.append(np.frombuffer(bytes.fromhex(b['best_mask']), np.uint8).copy())
                for _ in range(n_random):
                    s = S.M[r].copy()
                    s[positions] = rng.integers(0, 256, len(positions))
                    if s[positions[0]] == S.M[r][positions[0]]:
                        s[positions[0]] ^= 1
                    starts.append(s)
                runs = []
                for s in starts:
                    cur, st, nsw = ascent(pool, S, r, positions, s, obj)
                    runs.append(dict(start=bytes(s).hex(), result=bytes(cur).hex(), stats=st, sweeps=nsw,
                                     bytes_equal_claimed=int((cur[positions] == S.M[r][positions]).sum())))
                bi = int(np.argmax([objective({k: np.array([v]) for k, v in x['stats'].items()}, obj)[0] for x in runs]))
                out['role%d_%s' % (r, obj)] = dict(runs=runs, best=runs[bi])
                print('role', r, obj, 'claimed', claimed_st, 'best wrong', runs[bi]['stats'], runs[bi]['result'],
                      '%.0fs' % (time.time() - t0), flush=True)
    dump_json('step5b_adversarial.json', out)


if __name__ == '__main__':
    main()
