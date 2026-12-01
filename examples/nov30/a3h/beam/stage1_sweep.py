"""Stage-1 sensitivity to the fill-validity penalty (condition A cases, role 2/3).

    python3 work/a3h/beam/stage1_sweep.py          # -> results/stage1_sweep.json

Same Stage-1 beam as pipeline.py (B1 = 256, exact envdec, four fill patterns, MAD to the true role r-1
envelope = ORACLE reference), with the penalty LAM per unit fraction of BER-invalid frames set to
'hard' (the pipeline's value LAM = 1 is read from the pipeline runs' JSON) (any invalid frame -> prefix invalid, as in role0-labelled).
Single process (envdec is ~1 us/frame).  Reports the truth's final rank (top-P1 = 32 goes to Stage 2).
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline as P  # noqa: E402
from a3hlib import (RESULTS, term_probe, envdec, energies, energy_ber, BQ0, KEYED, PROBE_SUFFIXES, suffix_fill,  # noqa: E402
                    set_bytes, json_dump)


def make_score(lam):
    def stage1_score(case, cand, t):
        C = len(cand)
        f8c = np.flatnonzero(case.f8)
        paired = np.flatnonzero(case.f8 & case.ref_envok)
        prow = np.searchsorted(f8c, paired)
        need = (len(paired) + 1)//2
        unknown = list(range(t + 1, case.jmax + 1))
        base = set_bytes(case.cipher[f8c], list(range(t + 1)), cand)
        best = np.full(C, np.inf)
        for pat in PROBE_SUFFIXES:
            fr = base.copy()
            fill = suffix_fill(pat, len(unknown))
            for q, j in enumerate(unknown):
                fr[:, :, 1 + KEYED[j]] = fill[q]
            d = envdec(fr)
            E = energies(d, BQ0)
            normal = d['status'] == 0
            bad = (energy_ber(E).any(-1) | (d['ber'] == 1)) & normal
            npn = normal[:, prow]
            diff = (np.abs(E[:, prow] - case.Eref[paired][None]) * npn[..., None]).sum((1, 2))
            mad = np.where(npn.sum(1) > 0, diff / np.maximum(npn.sum(1)*22, 1), np.inf)
            frac = bad.sum(1) / np.maximum(normal.sum(1), 1)
            sc = np.where(frac > 0, np.inf, mad) if lam == 'hard' else mad + lam*frac
            sc = np.where(npn.sum(1) >= need, sc, np.inf)
            best = np.minimum(best, sc)
        return best
    return stage1_score


def main():
    Z = np.load(RESULTS/'cases.npz')
    rows = json.loads((RESULTS/'cases.json').read_text())['rows']
    ids = []
    for name in ('e2e_A.jsonl', 'e2e_A_s2.jsonl', 'e2e_A_s1.jsonl'):
        p = RESULTS/name
        if p.exists():
            ids += [json.loads(x)['id'] for x in p.read_text().splitlines() if x.strip()]
    ids = list(dict.fromkeys(ids))
    out = []
    t0 = time.time()
    with term_probe() as tp:
        for i in ids:
            case = P.Case(Z, rows[i], 'A', None, tp)
            res = dict(id=i, role=rows[i]['role'], source=rows[i]['source'], n_f8=int(case.f8.sum()),
                       n_paired=int((case.f8 & case.ref_envok).sum()))
            for lam in ('hard',):
                P.stage1_score = make_score(lam)
                s1, final, sc, store = P.stage1(case, 256, 7919*i)
                tr = np.flatnonzero((final == case.truth[:4][None]).all(1))
                res['lam_%s' % lam] = dict(final_rank=int(tr[0]) + 1 if len(tr) else None,
                                           steps=[s['truth_rank'] for s in s1['steps']])
            out.append(res)
            print(res, '%.0fs' % (time.time() - t0), flush=True)
    summ = {}
    soft = {}
    for name in ('e2e_A.jsonl', 'e2e_A_s2.jsonl', 'e2e_A_s1.jsonl'):
        p = RESULTS/name
        if p.exists():
            for x in p.read_text().splitlines():
                if x.strip():
                    r = json.loads(x)
                    soft[r['id']] = r['stage1']['truth_final_rank']
    for r in out:
        r['lam_1.0'] = dict(final_rank=soft.get(r['id']), source='pipeline run (LAM = 1)')
    for lam in ('1.0', 'hard'):
        fr = [r['lam_%s' % lam]['final_rank'] for r in out]
        summ[lam] = dict(n=len(fr), top1=sum(1 for x in fr if x == 1), top4=sum(1 for x in fr if x and x <= 4),
                         top32=sum(1 for x in fr if x and x <= 32), in_beam256=sum(1 for x in fr if x),
                         median=float(np.median([x if x else 10**6 for x in fr])))
    json_dump(dict(rows=out, summary=summ, seconds=round(time.time() - t0, 1)), RESULTS/'stage1_sweep.json')
    print(summ)


if __name__ == '__main__':
    main()
