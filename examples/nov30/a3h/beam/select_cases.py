"""Select labelled synthetic role cases for the blind pure-HQ A3.H pipeline (roles 1, 2, 3).

    python3 work/a3h/beam/select_cases.py            # -> results/cases.npz, results/cases.json

Sources: the 10 syn-dev music encodes (work/phase1/streams/{eval,prior}, built by
examples/nov30/common/prepare_streams.py with stock EVS_cod at 13.2 kbps SWB).  Each stream is tiled
into 60-frame groups (stride 60) and decoded once with LIGHT chain (== STREAM pulses).

A case is (group, target role r in {1,2,3}) with >= 5 *scored* cycles: frame 4c+r is a stationary
0xF8 LR-MDCT frame (kind 1, not transient) and its same-cycle predecessor 4c+r-1 (role r-1, the
reference role) is LR-MDCT and not transient.  No GSC requirement.  Same rule as
work/handoff-check/synthetic/select_groups.py, extended to role 1 (reference = role 0).
Each group gets one random 43-byte mask (mask[3,10] = 0), seed fixed.

Saved per group: clear frames, masked frames, mask, in-stream (true) pulses and kinds of every frame
(used only as labels and as the ORACLE reference of condition A), and the source/start.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from a3hlib import (MUSIC, STREAMS, RESULTS, term_probe, ctx_from_stream, KIND_PULSES, json_dump,  # noqa: E402
                    sha256, pulse_matrix, syn)

MIN_SCORED = 5


def main(seed=3301):
    rng = np.random.default_rng(seed)
    rows, groups = [], {}
    G, M, P, KIND, TRANS, CTX, SRC = [], [], [], [], [], [], []
    inputs = {}
    with term_probe() as tp:
        for pool, names in MUSIC.items():
            for name in names:
                path = STREAMS/pool/(name + '.npz')
                fr = np.load(path)['frames'].astype(np.uint8)
                inputs[pool + '/' + name] = sha256(path)
                rec = tp.light(fr, chain=True)
                ctx = ctx_from_stream(rec)
                Pall, _ = pulse_matrix(rec)
                lr = rec['kind'] == KIND_PULSES
                stat = lr & (rec['is_transient'] == 0)
                f8s = stat & (fr[:, 0] == 0xF8)
                for g in range(len(fr)//60):
                    s = 60*g
                    for r in (1, 2, 3):
                        cyc = [c for c in range(15) if f8s[s + 4*c + r] and stat[s + 4*c + r - 1]]
                        if len(cyc) < MIN_SCORED:
                            continue
                        key = (pool + '/' + name, s)
                        if key not in groups:
                            groups[key] = len(G)
                            G.append(fr[s:s + 60].copy())
                            M.append(syn.random_mask(rng))
                            P.append(Pall[s:s + 60].copy())
                            KIND.append(rec['kind'][s:s + 60].copy())
                            TRANS.append(rec['is_transient'][s:s + 60].copy())
                            CTX.append(ctx[s:s + 60].copy())
                            SRC.append(key)
                        gi = groups[key]
                        selfp = sum(1 for c in cyc if c + 1 in cyc)
                        role_lr = int(lr[s + r:s + 60:4].sum())
                        rows.append(dict(id=len(rows), gid=gi, source=key[0], start=s, role=r, scored_cycles=cyc,
                                         n_scored=len(cyc), n_self_pairs=selfp, role_lr=role_lr,
                                         role_f8_stationary=int(f8s[s + r:s + 60:4].sum()),
                                         role_modes=''.join('%02x' % m for m in fr[s + r:s + 60:4, 0])))
    G, M = np.array(G), np.array(M)
    masked = np.array([syn.apply_mask(g, m) for g, m in zip(G, M)])
    np.savez_compressed(RESULTS/'cases.npz', clear=G, masked=masked, mask=M, P_true=np.array(P),
                        kind_true=np.array(KIND), trans_true=np.array(TRANS), ctx_true=np.array(CTX),
                        src=np.array(['%s@%d' % k for k in SRC]))
    by = {}
    for r in rows:
        by.setdefault(r['role'], {}).setdefault(r['source'], 0)
        by[r['role']][r['source']] += 1
    summary = dict(seed=seed, min_scored=MIN_SCORED, inputs_sha256=inputs, n_groups=len(G), n_cases=len(rows),
                   per_role={r: sum(v.values()) for r, v in by.items()}, per_role_source=by)
    json_dump(dict(summary=summary, rows=rows), RESULTS/'cases.json')
    print(summary)


if __name__ == '__main__':
    main()
