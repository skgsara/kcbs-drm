"""Step 5d: is the claimed key's per-byte optimality on the 'self' statistic (step 4) a by-product
of selecting on cross-role continuity?  Control: the same L0 oracle run on WRONG keys that were
deliberately optimised on 'prev' (step 5b coordinate ascent; every searched byte is then the
argmax of 'prev' given the others, i.e. exactly what a prev-driven selection would deliver), on
keys optimised on 'self', and on random keys.  For each key and each searched byte we rank the
key's own value among all 256 by prev / next / self.
   python3 work/handoff-check/mdct/step5d_l0_control.py
"""
import json

import numpy as np
from common import Setup, ProbePool, PulseProbe, dump_json, RESULTS
from step5a_blind_beam import score

SEED = 31337


def l0_ranks(pool, S, r, key, positions):
    out = {k: [] for k in ('prev', 'next', 'self')}
    for j in positions:
        m = np.repeat(key[None], 256, 0)
        m[:, j] = np.arange(256)
        st = score(pool, S, r, m, ['prev', 'next', 'self'])
        for k, v in st.items():
            c = v[key[j]]
            out[k].append(int((np.delete(v, key[j]) > c).sum()) + 1)
    return out


def main(n_random=2):
    rng = np.random.default_rng(SEED)
    adv = json.loads((RESULTS/'step5b_adversarial.json').read_text())
    res = {}
    with ProbePool(procs=2) as pool, PulseProbe() as pp:
        S = Setup(pp)
        for r in (1, 2, 3):
            positions = list(range(5, 11)) if r == 1 else (list(range(4, 11)) if r == 2 else list(range(4, 10)))
            keys = {'claimed': S.M[r].copy()}
            for obj in ('prev', 'self', 'joint'):
                for i, run in enumerate(adv['role%d_%s' % (r, obj)]['runs']):
                    keys['opt_%s_%d' % (obj, i)] = np.frombuffer(bytes.fromhex(run['result']), np.uint8).copy()
            for i in range(n_random):
                k = S.M[r].copy()
                k[positions] = rng.integers(0, 256, len(positions))
                keys['random_%d' % i] = k
            ent = {}
            for name, k in keys.items():
                rk = l0_ranks(pool, S, r, k, positions)
                st = score(pool, S, r, k[None], ['prev', 'next', 'self'])
                ent[name] = dict(key=bytes(k).hex(), stats={a: round(float(b[0]), 5) for a, b in st.items()},
                                 ranks=rk, rank1={a: int(np.sum(np.array(b) == 1)) for a, b in rk.items()},
                                 n_bytes=len(positions))
                print('role', r, '%-12s' % name, ent[name]['stats'], 'rank1 of %d:' % len(positions), ent[name]['rank1'],
                      'self ranks', rk['self'], flush=True)
            res['role%d' % r] = ent
    dump_json('step5d_l0_control.json', res)


if __name__ == '__main__':
    main()
