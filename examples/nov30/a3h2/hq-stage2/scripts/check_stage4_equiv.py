"""Stage-4 equivalence: enum-probe Stage 4 vs the beam study's stored Stage-4 survivors (full-decode probe).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/hq-stage2/scripts/check_stage4_equiv.py

Reads work/a3h/beam/results/cases/B_case{147,267}*_s4.npz (survivor masks, prev, self) and the matching
e2e_B*.jsonl rows (prefixes); recomputes each prefix's survivors with stage4.stage4_prefix and compares the
survivor sets (all 11 bytes), prev and self.  -> results/stage4_equiv.json
"""
import json
import time

import numpy as np

from common import Role1, EnumProbe, term_probe, RESULTS, BEAM
import stage4

JOBS = [(147, 'e2e_B.jsonl', 'B_case147_s4.npz'), (267, 'e2e_B_k2.jsonl', 'B_case267_k2_s4.npz')]


def main():
    out = []
    ep = EnumProbe()
    with term_probe() as tp:
        for cid, jl, npz in JOBS:
            row = [json.loads(l) for l in open(BEAM/'results'/jl) if json.loads(l)['id'] == cid][0]
            pref = [p['prefix'] for p in row['stage4']['prefixes']]
            if 'truth_prefix_diag' in row['stage4']:
                pref.append(row['stage4']['truth_prefix_diag']['prefix'])
            z = np.load(BEAM/'results/cases'/npz)
            r = Role1(cid, tp)
            for i, ph in enumerate(pref):
                p8 = np.frombuffer(bytes.fromhex(ph), np.uint8).astype(np.int64)
                t0 = time.time()
                p = stage4.stage4_prefix(r, ep, tp, p8)
                sec = time.time() - t0
                old = z['p%d_masks' % i].astype(np.int64)
                new = p['masks']
                so = {tuple(m) for m in old}
                sn = {tuple(m) for m in new}
                rec = dict(case=cid, prefix=ph, old_survivors=len(so), new_survivors=len(sn), identical_sets=so == sn,
                           seconds_enum=round(sec, 1), old_seconds_2proc=None)
                if so == sn and len(sn):
                    io = {tuple(m): k for k, m in enumerate(old)}
                    idx = np.array([io[tuple(m)] for m in new])
                    rec['max_abs_prev_diff'] = float(np.abs(z['p%d_prev' % i][idx] - p['prev']).max())
                    rec['max_abs_self_diff'] = float(np.nanmax(np.abs(z['p%d_self' % i][idx] - p['self'])))
                for q in row['stage4']['prefixes'] + [row['stage4'].get('truth_prefix_diag', {})]:
                    if q.get('prefix') == ph:
                        rec['old_seconds_2proc'] = q.get('seconds')
                out.append(rec)
                print(rec, flush=True)
    ep.close()
    res = dict(rows=out, all_identical=all(r['identical_sets'] for r in out))
    (RESULTS/'stage4_equiv.json').write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
