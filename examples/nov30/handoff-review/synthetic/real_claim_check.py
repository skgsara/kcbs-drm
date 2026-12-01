"""Side check (real data, one 60-frame decode): does the handoff's CLAIMED key for group 43752489 satisfy the
canonical TCQ termination constraint (common.canonical_termination) on every LR-MDCT frame?

    python3 work/handoff-check/synthetic/real_claim_check.py

Role 0 uses the CRC-supported ks[0..10] (= claim).  Control: the same frames with the claimed roles 1-3 late
bytes j8, j9 replaced by random values (200 draws per role) -> how often a wrong late-byte pair passes.
This checks consistency with an encoder-produced stream; it does NOT prove uniqueness of the claim.
Writes results/real_claim_check.json.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from common import term_probe, canonical_termination, KIND_PULSES, KEYED, json_dump  # noqa: E402
from load import load_groups, claim_mask, TARGET  # noqa: E402
from evs_candidates import group_frames_from_du, unmask_group  # noqa: E402


def main(seed=3):
    rng = np.random.default_rng(seed)
    G, KS = load_groups()
    fr = group_frames_from_du(G[TARGET])
    M = claim_mask()
    plain = unmask_group(fr, M, np.ones((4, 11), bool))
    out = {}
    with term_probe() as tp:
        rec = tp.light(plain, chain=True)
        lr = rec['kind'] == KIND_PULSES
        c = canonical_termination(rec, plain)
        for r in range(4):
            idx = [f for f in range(r, 60, 4) if lr[f]]
            out['role%d' % r] = dict(lr_frames=len(idx), modes=['%02x' % plain[f, 0] for f in idx],
                                     canonical_ok=int(c['ok'][idx].sum()),
                                     block_end=rec['bit_tcq_block_end'][idx].tolist(),
                                     ar_end=rec['bit_ar_end'][idx].tolist())
        # control: random (j8, j9) for roles 1-3, all of the role's LR frames jointly
        ctl = {}
        for r in (1, 2, 3):
            idx = np.array([f for f in range(r, 60, 4) if lr[f]])
            K = 200
            cand = np.repeat(plain[idx][None], K, 0)
            v = rng.integers(0, 256, (K, 2)).astype(np.uint8)
            cand[:, :, 1 + KEYED[8]] = plain[idx][None, :, 1 + KEYED[8]] ^ v[:, :1]
            cand[:, :, 1 + KEYED[9]] = plain[idx][None, :, 1 + KEYED[9]] ^ v[:, 1:]
            keep = (v != 0).any(1)
            rr = tp.light(cand.reshape(-1, 33)).reshape(K, len(idx))
            cc = canonical_termination(rr, cand)['ok'][keep]
            ctl['role%d' % r] = dict(draws=int(keep.sum()), per_frame_pass=[round(float(x), 3) for x in cc.mean(0)],
                                     all_frames_pass=int(cc.all(1).sum()))
        out['control_random_j8_j9'] = ctl
    json_dump(out, HERE/'results'/'real_claim_check.json')
    print(out)


if __name__ == '__main__':
    main()
