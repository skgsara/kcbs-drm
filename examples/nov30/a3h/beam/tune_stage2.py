"""Choose the Stage-2 score on TUNING cases (disjoint from the end-to-end cases).

    python3 work/a3h/beam/tune_stage2.py [--n 10]     # -> results/tune_stage2.json

For each tuning case and each byte step j = 4..9, the 256 siblings of the TRUE parent (true j0..j(j-1),
candidate jj) are decoded on the case's scored frames and scored at first_unknown_bit = 8 + 24 (j+1).
Reference = the true role r-1 (oracle for roles 2/3; role 0 for role 1).  Metrics (det = exact
prefix-determined bins, S = smooth3(|pulses_raw| * det) * det, R = smooth3(|P_ref|)):
  masked   cos(S, R * det)                (support-restricted cosine; the first pilot's score)
  fullref  cos(S, R) = masked * |R det| / |R|   (penalises candidates whose decode determines less)
Reports the rank of the true byte among its 256 siblings (1 = best; ties count against the truth).
The end-to-end cases are the first 20 picks per role in results/picked.json; tuning uses picks 30..39.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from a3hlib import RESULTS, term_pool, term_probe, det_bins, smooth3f, set_bytes, fub, KIND_PULSES, json_dump  # noqa: E402
from pipeline import Case  # noqa: E402


def metrics(rec, R, fb):
    C, F = rec.shape
    det = det_bins(rec.reshape(-1), fb).reshape(C, F, 640) & (rec['kind'] == KIND_PULSES)[..., None]
    S = smooth3f(np.abs(rec['pulses_raw']).astype(np.float32) * det) * det
    Rm = R[None] * det
    num = (S*Rm).sum(-1)
    nS = np.sqrt((S*S).sum(-1))
    masked = np.where(nS*np.sqrt((Rm*Rm).sum(-1)) > 0, num/np.maximum(nS*np.sqrt((Rm*Rm).sum(-1)), 1e-12), 0)
    fullref = np.where(nS > 0, num/np.maximum(nS*np.sqrt((R*R).sum(-1))[None], 1e-12), 0)
    return dict(masked=masked.mean(1), fullref=fullref.mean(1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=10)
    a = ap.parse_args()
    Z = np.load(RESULTS/'cases.npz')
    rows = json.loads((RESULTS/'cases.json').read_text())['rows']
    picked = json.loads((RESULTS/'picked.json').read_text())
    out = []
    t0 = time.time()
    with term_pool(2) as pool, term_probe() as tp:
        for role in (1, 2, 3):
            for i in picked['role%d' % role][30:30 + a.n]:
                row = rows[i]
                case = Case(Z, row, 'A' if role > 1 else 'B', None, tp)
                cyc = case.truth_scored
                res = dict(id=i, role=role, source=row['source'], n_scored=len(cyc), steps={})
                for j in range(4, 10):
                    pref = np.concatenate([np.repeat(case.truth[None, :j], 256, 0), np.arange(256)[:, None]], 1)
                    fr = set_bytes(case.cipher[cyc], list(range(j + 1)), pref)
                    rec = pool.light(fr.reshape(-1, 33), ctx=np.broadcast_to(case.ctx[cyc], (256, len(cyc), 5)).reshape(-1, 5),
                                     stop_at_pulses=True).reshape(256, len(cyc))
                    ms = metrics(rec, case.R[cyc], fub(j + 1))
                    ti = int(case.truth[j])
                    st = {}
                    for k, v in ms.items():
                        st[k] = int((v >= v[ti]).sum())          # ties count against the truth
                    comb = ms['masked'] + ms['fullref']
                    st['sum'] = int((comb >= comb[ti]).sum())
                    res['steps']['j%d' % j] = st
                out.append(res)
                print(i, role, row['source'], res['steps'], '%.0fs' % (time.time() - t0), flush=True)
    summ = {}
    for role in ('all', 1, 2, 3):
        rr = [r for r in out if role == 'all' or r['role'] == role]
        summ[str(role)] = {j: {m: dict(top1=sum(r['steps'][j][m] == 1 for r in rr), top4=sum(r['steps'][j][m] <= 4 for r in rr),
                                     top16=sum(r['steps'][j][m] <= 16 for r in rr),
                                     median=float(np.median([r['steps'][j][m] for r in rr])), n=len(rr))
                               for m in ('masked', 'fullref', 'sum')} for j in ['j%d' % x for x in range(4, 10)]}
    json_dump(dict(rows=out, summary=summ, seconds=round(time.time() - t0, 1)), RESULTS/'tune_stage2.json')
    for j in ['j%d' % x for x in range(4, 10)]:
        print(j, {m: (v['top1'], v['top4'], v['median']) for m, v in summ['all'][j].items()})


if __name__ == '__main__':
    main()
