"""Verifier stress test: low n_gate roles that MEET the study's frozen eligibility (base pool n_tcx >= 4, n_sc >= 2,
n_self >= 1, and n_gate >= 2).  The study's own low-n_gate stress waived n_tcx >= 4 (22 of 24 roles at m = 2 were
ineligible), so it does not test the rule the decision recommends.  Here evaluation-source base-pool roles with at
least 2 ctx-HM TCX20 frames and n_gate >= 4 are truncated to a contiguous block holding exactly m gate frames AND at
least 4 TCX20 frames in total (ctx-HM frames fill the rest).  Everything else is the frozen primary pipeline
(k = 5, z* = 2.0, no neighbours).  New masks (salt 'vstress').

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/verify/scripts/stress_eligible.py [--cases 30] [--ms 2,3]

Imports the study's pipeline read-only.  Writes ONLY verify/results/stress_eligible_records.jsonl.
"""
import argparse, json, sys, time, zlib
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
V = Path(__file__).resolve().parents[1]
STUDY = V.parent
sys.path.insert(0, str(STUDY/'scripts'))
from pipelib import TcxPool, SPLIT, CaseRun, build_cases, in_base, select  # noqa: E402

OUT = V/'results'


def truncate(c, hm_by_cyc, m, rng):
    tc = c['tcx_cyc']
    gate = set(int(x) for x in tc if not hm_by_cyc[x])
    blocks = []
    for a in range(15):
        for b in range(a, 15):
            inb = [int(x) for x in tc if a <= x <= b]
            if sum(1 for x in inb if x in gate) == m and len(inb) >= 4:
                blocks.append((a, b))
    rng.shuffle(blocks)
    for a, b in blocks:
        keep = np.array([x for x in tc if a <= x <= b], int)
        sc = np.array([x for x in c['sc'] if a <= x <= b], int)
        selfp = np.array([x for x in c['selfp'] if a <= x and x + 1 <= b], int)
        if len(sc) >= 2 and len(selfp) >= 1:
            pos = {x: i for i, x in enumerate(c['sc'])}
            d = dict(c)
            d.update(tcx_cyc=keep, sc=sc, selfp=selfp, ref=c['ref'][[pos[x] for x in sc]], n_tcx=len(keep),
                     n_sc=len(sc), n_self=len(selfp), block=(a, b))
            return d
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', type=int, default=30)
    ap.add_argument('--ms', default='2,3')
    a = ap.parse_args()
    ms = [int(x) for x in a.ms.split(',')]
    rng = np.random.default_rng(606)
    t0 = time.time()
    with TcxPool(2) as tp, open(OUT/'stress_eligible_records.jsonl', 'w') as f:
        cases, _ = build_cases(tp, SPLIT['eval'])
        pool = []
        for c in cases:
            if not in_base(c):
                continue
            hm = tp.light(c['grp'][1::4], compact=1)['vals'][:, 9] != 0
            n_hm = int(hm[c['tcx_cyc']].sum())
            if n_hm >= 2 and c['n_tcx'] - n_hm >= 4:
                pool.append((c, hm))
        pick = sorted(rng.choice(len(pool), min(a.cases, len(pool)), replace=False).tolist())
        print('pool', len(pool), 'picked', len(pick), flush=True)
        for n, i in enumerate(pick):
            c, hm = pool[i]
            for m in ms:
                d = truncate(c, hm, m, rng)
                if d is None:
                    f.write(json.dumps(dict(src=c['src'], g=c['g'], m=m, skipped=True)) + '\n')
                    continue
                cr = CaseRun(tp, d, zlib.crc32(('%s/%d/vstress%d' % (c['src'], c['g'], m)).encode()))
                tpre = cr.truth[:3]
                mu0, sd0, _ = cr.null(400)
                beams, _ = cr.beam(5)
                cands = cr.pool(beams)
                cls = cr.classes(cands)
                s = select(cls, mu0, sd0)
                r = dict(src=c['src'], g=c['g'], m=m, truth=list(cr.truth), block=list(d['block']), n_tcx=d['n_tcx'],
                         n_hm=cr.n_hm, n_gate=d['n_tcx'] - cr.n_hm, n_sc=d['n_sc'], n_self=d['n_self'],
                         pool_size=len(pool), truth_gate_pass=cr.truth_gate()[0], truth_in_beam=tpre in beams,
                         wrong_prefix_survivors=int(sum(len(cr.enumerate(p)) for p in beams if p != tpre)),
                         wrong_prefixes_with_survivors=int(sum(len(cr.enumerate(p)) > 0 for p in beams if p != tpre)),
                         main=s, skipped=False)
                if tpre in beams:
                    keep = (cands[:, :3] != np.array(tpre)).any(1)
                    r['noTP'] = select(cr.classes(cands[keep]), mu0, sd0)
                f.write(json.dumps(r, default=lambda o: o.tolist() if hasattr(o, 'tolist') else
                                   (int(o) if isinstance(o, np.integer) else float(o))) + '\n')
                f.flush()
                print(n, c['src'], c['g'], 'm', m, 'ntcx', d['n_tcx'], 'ngate', r['n_gate'], 'wsurv',
                      r['wrong_prefix_survivors'], 'tib', r['truth_in_beam'], s['status'], s.get('correct'),
                      s.get('agree'), round(s['z'], 2) if 'z' in s else None, round(time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
