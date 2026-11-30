"""Which members of the claim's pulse-identical j10 classes (role 1 e0..e7, role 2 40..45) pass the exact
canonical TCQ termination on every LR frame of the role?  Also the full 256-value single-byte sweep of j10
(other bytes at the claim).  Writes j10_class_check.json."""
import json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE/'synthetic'))
from load import load_groups, claim_mask, TARGET
from evs_candidates import group_frames_from_du, unmask_group
from common import term_probe, canonical_termination, pulse_matrix, KEYED, KIND_PULSES
sys.path.insert(0, str(HERE/'probe'))
from pulse import ctx_from_stream
G, _ = load_groups(); fr = group_frames_from_du(G[TARGET]); M = claim_mask()
plain = unmask_group(fr, M, np.ones((4, 11), bool))
out = {}
with term_probe() as tp:
    rec = tp.light(plain, chain=True); ctx = ctx_from_stream(rec); lr = rec['kind'] == KIND_PULSES
    P, _ = pulse_matrix(rec)
    for r in (1, 2):
        L = np.array([f for f in range(r, 60, 4) if lr[f]])
        base = plain[L].copy(); base[:, 1 + KEYED[10]] ^= M[r, 10]
        cand = np.broadcast_to(base, (256,) + base.shape).copy()
        cand[:, :, 1 + KEYED[10]] ^= np.arange(256, dtype=np.uint8)[:, None]
        rr = tp.light(cand.reshape(-1, 33), ctx=np.broadcast_to(ctx[L], (256, len(L), 5)).reshape(-1, 5)).reshape(256, len(L))
        ok = canonical_termination(rr, cand)['ok'].all(1)
        Q, _ = pulse_matrix(rr); pid = (Q == P[L][None]).all(-1).all(1)
        out['role%d' % r] = dict(block_end=rec['bit_tcq_block_end'][L].tolist(), ar_end=rec['bit_ar_end'][L].tolist(),
                                 canonical_all=['%02x' % v for v in np.flatnonzero(ok)],
                                 pulse_identical=['%02x' % v for v in np.flatnonzero(pid)],
                                 canonical_and_pulse_identical=['%02x' % v for v in np.flatnonzero(ok & pid)])
        print(r, json.dumps(out['role%d' % r]))
(HERE/'j10_class_check.json').write_text(json.dumps(out, indent=1))
