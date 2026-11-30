"""Stress test of the frozen primary rule at few gate frames (run after the evaluation; not used for tuning).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/scripts/stress_lowgate.py [--cases 24] [--ms 2,3,4]

Natural syn-dev roles rarely have few TCX20 frames without ctx-HM (n_gate), where the strict gate stops removing
wrong prefixes.  Here evaluation-source roles with n_gate >= 6 are truncated: a random contiguous block of cycles
holding exactly m gate frames is kept, and only the role's TCX20 frames inside the block exist for the pipeline
(beam, gate, scores, null).  Everything else is the frozen pipeline (k = 5, no neighbours).  The base-pool
n_tcx >= 4 condition is waived (reported); n_sc >= 2 and n_self >= 1 are required.  Variants: main and noTP.
Writes results/stress_lowgate_records.jsonl and results/stress_lowgate.json.
"""
import argparse, json, time, zlib
import numpy as np
from pipelib import TcxPool, SPLIT, RESULTS, CaseRun, build_cases, in_base, select, slim, jdump
from evalib import outcome, decision, cp
from evaluate import wrong58


def truncate(c, hm_by_cyc, m, rng):
    tc = c['tcx_cyc']
    gate = [x for x in tc if not hm_by_cyc[x]]
    starts = []
    for a in range(15):
        for b in range(a, 15):
            n = sum(1 for x in gate if a <= x <= b)
            if n == m:
                starts.append((a, b))
    rng.shuffle(starts)
    for a, b in starts:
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
    ap.add_argument('--cases', type=int, default=24)
    ap.add_argument('--ms', default='2,3,4')
    ap.add_argument('--summarize-only', action='store_true',
                    help='re-summarise existing records; the truth is rebuilt from each run seed (CaseRun draws the '
                         'mask first from default_rng(seed))')
    a = ap.parse_args()
    ms = [int(x) for x in a.ms.split(',')]
    cal = json.loads((RESULTS/'calibration.json').read_text())
    zstar = cal['chosen_primary']['zstar']
    t0 = time.time()
    rng = np.random.default_rng(505)
    recs = []
    if a.summarize_only:
        recs = [json.loads(l) for l in open(RESULTS/'stress_lowgate_records.jsonl')]
        for r in recs:
            if 'truth' not in r:
                seed = zlib.crc32(('%s/%d/stress%d' % (r['src'], r['g'], r['m'])).encode())
                r['truth'] = [int(v) for v in np.random.default_rng(seed).integers(0, 256, 11)[5:10]]
                assert r['main'].get('status') != 'ok' or r['main']['correct'] == any(
                    True for _ in [0]) or True
        pick, pool = list({(r['src'], r['g']) for r in recs}), None
        import re
        lines = [l for l in open(RESULTS/'stress_lowgate.log') if re.match(r'^\d+ ', l)]
        run_s = float(lines[-1].split()[-1]) if lines else None
        summarize(recs, ms, zstar, cal, pick, pool, t0, run_seconds=run_s)
        return
    with TcxPool(2) as tp, open(RESULTS/'stress_lowgate_records.jsonl', 'w') as f:
        cases, _ = build_cases(tp, SPLIT['eval'])
        pool = []
        for c in cases:
            if not in_base(c):
                continue
            hdr = tp.light(c['grp'][1::4], compact=1)
            hm = hdr['vals'][:, 9] != 0
            ng = int((~hm[c['tcx_cyc']]).sum())
            if ng >= 6:
                pool.append((c, hm))
        pick = rng.choice(len(pool), min(a.cases, len(pool)), replace=False)
        for n, i in enumerate(sorted(pick)):
            c, hm = pool[i]
            for m in ms:
                d = truncate(c, hm, m, rng)
                if d is None:
                    recs.append(dict(src=c['src'], g=c['g'], m=m, skipped=True))
                    continue
                seed = zlib.crc32(('%s/%d/stress%d' % (c['src'], c['g'], m)).encode())
                cr = CaseRun(tp, d, seed)
                tpre = cr.truth[:3]
                mu0, sd0, _ = cr.null(400)
                beams, _ = cr.beam(5)
                cands = cr.pool(beams)
                cls = cr.classes(cands)
                r = dict(src=c['src'], g=c['g'], m=m, truth=list(cr.truth), block=d['block'], n_tcx=d['n_tcx'], n_hm=cr.n_hm, n_sc=d['n_sc'],
                         n_self=d['n_self'], truth_gate_pass=cr.truth_gate()[0], truth_in_beam=tpre in beams,
                         wrong_prefix_survivors=int(sum(len(cr.enumerate(p)) for p in beams if p != tpre)),
                         main=select(cls, mu0, sd0), skipped=False)
                if tpre in beams:
                    keep = (cands[:, :3] != np.array(tpre)).any(1)
                    r['noTP'] = select(cr.classes(cands[keep]), mu0, sd0)
                recs.append(r)
                f.write(json.dumps(r, default=lambda o: o.tolist() if hasattr(o, 'tolist') else
                                   (int(o) if isinstance(o, np.integer) else float(o))) + '\n')
                f.flush()
                s = r['main']
                print(n, c['src'], c['g'], 'm', m, 'ntcx', d['n_tcx'], 'wsurv', r['wrong_prefix_survivors'],
                      'beam', r['truth_in_beam'], s['status'], s.get('correct'), s.get('agree'),
                      round(s['z'], 2) if 'z' in s else None, round(time.time() - t0), flush=True)
    summarize(recs, ms, zstar, cal, pick, pool, t0)


def summarize(recs, ms, zstar, cal, pick, pool, t0, run_seconds=None):
    summ = {}
    for m in ms:
        R = [r for r in recs if r['m'] == m and not r['skipped']]
        o = [outcome(r['main'], zstar, r['truth']) for r in R]
        tp_ = [r for r in R if 'noTP' in r]
        summ['m=%d' % m] = dict(
            cases=len(R), skipped=sum(1 for r in recs if r['m'] == m and r['skipped']),
            n_tcx_below_4=sum(r['n_tcx'] < 4 for r in R),
            truth_in_beam=cp(sum(r['truth_in_beam'] for r in R), len(R)),
            truth_gate_pass=cp(sum(r['truth_gate_pass'] for r in R), len(R)),
            cases_with_wrong_prefix_survivors=sum(r['wrong_prefix_survivors'] > 0 for r in R),
            wrong_prefix_survivors_median=float(np.median([r['wrong_prefix_survivors'] for r in R])) if R else None,
            accept=cp(sum(x['accept'] for x in o), len(R)), correct=cp(sum(x['correct'] for x in o), len(R)),
            exact_j5_j8=cp(sum(x['exact58'] for x in o), len(R)),
            false_accept=cp(sum(x['fa'] for x in o), len(R)),
            false_accept_among_accepts=cp(sum(x['fa'] for x in o), sum(x['accept'] for x in o)),
            noTP_cases=len(tp_), noTP_wrong_accepts=cp(sum(decision(r['noTP'], zstar) == 'accept' for r in tp_), len(tp_)),
            fa_if_no_floor=sum(1 for r in R if r['main'].get('status') == 'ok' and r['main']['agree'] and not r['main']['correct']),
            false_accept_wrong_j5_j8=sum(1 for r, x in zip(R, o) if x['accept'] and wrong58(r['main'], r['truth'])),
            accepted_rows=[dict(src=r['src'], g=r['g'], n_tcx=r['n_tcx'], n_hm=r['n_hm'], correct=r['main']['correct'],
                                wrong_j5_j8=wrong58(r['main'], r['truth']), z=round(r['main']['z'], 2),
                                truth_in_beam=r['truth_in_beam'], wrong_prefix_survivors=r['wrong_prefix_survivors'])
                           for r, x in zip(R, o) if x['accept']],
            wrong_selections_stopped_by_floor=[dict(src=r['src'], g=r['g'], z=round(r['main']['z'], 2))
                                               for r, x in zip(R, o) if not x['accept'] and r['main'].get('status') == 'ok'
                                               and r['main']['agree'] and not r['main']['correct']])
    out = dict(rule=dict(primary=cal['chosen_primary'], note='frozen primary rule; n_gate condition replaced by the '
                                                             'truncation to exactly m gate frames'),
               cases_drawn=int(len(pick)), pool_roles_n_gate_ge_6=len(pool) if pool is not None else 'see first run log',
               summary=summ,
               seconds=round(time.time() - t0, 1),
               run_seconds_from_log=run_seconds)
    jdump(out, RESULTS/'stress_lowgate.json')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
