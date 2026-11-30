"""Is simulate_beam an exact sub-simulation for condition B (P1 = 1, B' < 256)?

    python3 work/a3h/beam/verify/subsim_check.py   # -> verify/subsim_check.json

For each condition-B role and B' in (16, 32, 64, 128): run the B' beam on the stored step scores and count
j6 sub-beam members that the main B = 256 run did NOT keep at j6 (their j7 children were never scored,
so the sub-simulated j7 step sees an incomplete candidate set). Report whether the truth was still alive
in the sub-beam at j6 (only then can its sub-simulated j7 survival/rank be affected).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from recheck import tie_key, code_of, decode_codes, rows, R, Z, cases  # noqa: E402

out = {}
for r in rows('e2e_B_s2.jsonl') + rows('e2e_B.jsonl'):
    cid = r['id']
    if str(cid) in out:
        continue
    row = cases[cid]
    truth = Z['mask'][row['gid']][row['role']].astype(np.int64)
    z = np.load(R/'cases'/('B_case%d.npz' % cid))
    seed = 7919*cid
    steps = []
    for t in range(3):
        code = z['s2_step%d_code' % t]
        sc = z['s2_step%d_score' % t].astype(np.float64)
        steps.append((code, sc, tie_key(decode_codes(code, 6 + t), seed)))
    main_k1 = None
    code, sc, tie = steps[1]
    o = np.lexsort((tie, np.zeros(len(sc)), sc))
    main_k1 = code[o[:256]]
    res = {}
    for Bp in (16, 32, 64, 128):
        parents = None
        kept = []
        for t, (code, sc, tie) in enumerate(steps):
            idx = np.arange(len(code)) if parents is None else np.flatnonzero(np.isin(code >> np.uint64(8), parents))
            o = idx[np.lexsort((tie[idx], np.zeros(len(idx)), sc[idx]))]
            kept.append(code[o[:Bp]])
            parents = kept[-1]
        t6 = code_of(truth[None, :7])[0]
        t7 = code_of(truth[None, :8])[0]
        res['B%d' % Bp] = dict(j6_members_missing_from_main=int((~np.isin(kept[1], main_k1)).sum()),
                               truth_alive_j6=bool(t6 in set(kept[1].tolist())),
                               truth_alive_j7=bool(t7 in set(kept[2].tolist())),
                               jsonl_survival=r['stage2']['sim'].get('P1_B%d' % Bp, {}).get('survival'))
    out[str(cid)] = res
summ = {}
for Bp in (16, 32, 64, 128):
    k = 'B%d' % Bp
    summ[k] = dict(roles_inexact=sum(1 for v in out.values() if v[k]['j6_members_missing_from_main'] > 0),
                   roles_inexact_with_truth_alive_at_j6=sum(1 for v in out.values()
                                                            if v[k]['j6_members_missing_from_main'] > 0 and v[k]['truth_alive_j6']),
                   n=len(out))
res = dict(rows=out, summary=summ)
(HERE/'subsim_check.json').write_text(json.dumps(res, indent=1))
print(json.dumps(summ, indent=1))
for c, v in out.items():
    print(c, {k: (x['j6_members_missing_from_main'], x['truth_alive_j6'], x['truth_alive_j7'], x['jsonl_survival']) for k, x in v.items()})
