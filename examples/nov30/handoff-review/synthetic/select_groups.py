"""Select synthetic labelled groups (60 consecutive frames, stride 60) from the music encodes.

    python3 work/handoff-check/synthetic/select_groups.py

For target role r in {2, 3}: a 'scored' cycle c has frame f = 4c + r a stationary 0xF8 LR-MDCT frame
(kind 1, is_transient 0) and its same-cycle reference frame f - 1 (role r - 1, oracle-known as in the
handoff where the previous role had been recovered) an LR-MDCT non-transient frame.  Keep group/role
if >= 5 scored cycles.  Each kept group gets a random 43-byte mask (role 3 j10 = 0), seed fixed.
Exact in-stream LIGHT context (prev_hqswb_clas, prev peaks) of every frame is saved, so candidate
decodes of role-r frames use the true state left by the (known) role r-1 predecessor.
Writes results/groups.npz and results/groups.json.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import (MUSIC, load_source, term_probe, ctx_from_stream, KIND_PULSES, random_mask,  # noqa: E402
                    apply_mask, json_dump, sha256)

MIN_SCORED = 5


def main(seed=2026):
    rng = np.random.default_rng(seed)
    rows, G, M, CTX, REC_ok = [], [], [], [], []
    inputs = {}
    with term_probe() as tp:
        for pool, names in MUSIC.items():
            for name in names:
                fr, path = load_source(pool, name)
                inputs[pool + '/' + name] = sha256(path)
                rec = tp.light(fr, chain=True)                  # == STREAM pulses
                ctx = ctx_from_stream(rec)
                lr = rec['kind'] == KIND_PULSES
                stat = lr & (rec['is_transient'] == 0)
                f8s = stat & (fr[:, 0] == 0xF8)
                for g in range(len(fr)//60):
                    s = 60*g
                    for r in (2, 3):
                        cyc = [c for c in range(15) if f8s[s + 4*c + r] and stat[s + 4*c + r - 1]]
                        if len(cyc) < MIN_SCORED:
                            continue
                        role_modes = fr[s + r:s + 60:4, 0]
                        rows.append(dict(id=len(rows), source=pool + '/' + name, start=s, group=g, role=r,
                                         scored_cycles=cyc, n_scored=len(cyc),
                                         role_f8_stationary=int(f8s[s + r:s + 60:4].sum()),
                                         role_lr=int(lr[s + r:s + 60:4].sum()),
                                         role_modes=''.join('%02x' % m for m in role_modes)))
                        grp = fr[s:s + 60].copy()
                        G.append(grp)
                        CTX.append(ctx[s:s + 60])
                        M.append(random_mask(rng))
    G, M, CTX = np.array(G), np.array(M), np.array(CTX)
    masked = np.array([apply_mask(g, m) for g, m in zip(G, M)])
    np.savez_compressed(HERE/'results'/'groups.npz', clear=G, masked=masked, mask=M, ctx=CTX,
                        role=np.array([r['role'] for r in rows]))
    by = {}
    for r in rows:
        by.setdefault(r['role'], {}).setdefault(r['source'], 0)
        by[r['role']][r['source']] += 1
    summary = dict(seed=seed, min_scored=MIN_SCORED, inputs_sha256=inputs, n_rows=len(rows),
                   per_role={r: sum(v.values()) for r, v in by.items()}, per_role_source=by)
    json_dump(dict(summary=summary, rows=rows), HERE/'results'/'groups.json')
    print(summary)


if __name__ == '__main__':
    main()
