"""Run the blind TCX20 role-1 pipeline on sampled syn-dev cases of one split; write per-case records.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/scripts/run_cases.py --split cal
    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-pipeline/scripts/run_cases.py --split eval --ks 5,10 --nullref 50

Per case (no thresholds are applied here; protocol.md's frozen rule is applied by calibrate.py / evaluate.py):
  1. beam over j5 -> j6 -> j7 (width k), det score (prefix-determined lines vs role 0), later bytes at mask 0;
  2. every final prefix: all 65,536 (j8, j9) under the strict TCX20 gate on every TCX20 frame of role 1;
  3. survivors -> evidence classes (identical |x| on level-10-determined lines of the used frames);
     cross-role X and same-role S per class; selection = argmax X; agreement = S also ranks it first;
  4. per-case random-key null of X (400 random v5..v9) -> z of the selected class.
Pool variants: main; noTP (truth prefix's survivors removed, when it was in the beam); noT (truth's class
removed); ext (k=5 main plus 2 one-byte-off neighbours of the selected prefix at j6 and 2 at j7, chosen as
the highest-det values not already in the final beam).  --nullref N: on N cases, the whole k=5 pipeline is
rerun with role-0 reference frames taken from another source of the same split (null control).
Writes results/<split>_records.jsonl (one JSON per case) and results/<split>_run.json (run summary).
"""
import argparse, json, time, zlib
import numpy as np
from pipelib import (TcxPool, SPLIT, RESULTS, CaseRun, build_cases, in_base, select, slim, sha256, jdump, PROBE_DIR,
                     NC)

SAMPLE = {'cal': dict(per_source=10, seed=101), 'eval': dict(total=100, seed=202)}


def case_seed(c, salt=0):
    return zlib.crc32(('%s/%d/%d' % (c['src'], c['g'], salt)).encode())


def neighbours(cr, sel_prefix, beams, m=2):
    v5, v6, v7 = sel_prefix
    out = []
    s6 = cr.expand((v5,), 6)
    got = 0
    for w in np.argsort(-s6, kind='stable'):
        w = int(w)
        if w == v6 or (v5, w, v7) in beams:
            continue
        out.append(('j6', (v5, w, v7), float(s6[w])))
        got += 1
        if got == m:
            break
    s7 = cr.expand((v5, v6), 7)
    got = 0
    for w in np.argsort(-s7, kind='stable'):
        w = int(w)
        if w == v7 or (v5, v6, w) in beams:
            continue
        out.append(('j7', (v5, v6, w), float(s7[w])))
        got += 1
        if got == m:
            break
    return out


def run_one(tp, c, ks, do_neigh, ref=None, salt=0):
    t0 = time.time()
    cr = CaseRun(tp, c, case_seed(c, salt), ref=ref)
    truth = cr.truth
    tpre = truth[:3]
    tg_ok, tg_fail = cr.truth_gate()
    mu0, sd0, _ = cr.null(400)
    rec = dict(src=c['src'], g=c['g'], n_tcx=c['n_tcx'], n_sc=c['n_sc'], n_self=c['n_self'], n_hm=cr.n_hm,
               mixed=c['mixed'], truth=list(truth), m10=int(cr.m[10]), truth_gate_pass=tg_ok,
               truth_gate_fail_frames=tg_fail, null_mu=mu0, null_sd=sd0, k={})
    for k in ks:
        beams, steps = cr.beam(k)
        r = dict(beams=[list(b) for b in beams], truth_in_beam=tpre in beams,
                 truth_in_step=[any(b == tpre[:i + 1] for b in st) for i, st in enumerate(steps)],
                 truth_beam_rank=(beams.index(tpre) + 1) if tpre in beams else None)
        cands = cr.pool(beams)
        r['survivors_per_prefix'] = [int(len(cr.enumerate(p))) for p in beams]
        cls = cr.classes(cands)
        sm = select(cls, mu0, sd0)
        r['main'] = sm
        r['classes'] = dict(main=slim(cls))
        if tpre in beams:
            keep = (cands[:, :3] != np.array(tpre)).any(1)
            c2 = cr.classes(cands[keep])
            r['noTP'] = select(c2, mu0, sd0)
            r['classes']['noTP'] = slim(c2)
        tcls = [d for d in cls if d['has_truth']]
        if tcls:
            tm = set(tuple(x) for x in tcls[0]['members'])
            if tcls[0]['n'] <= 64:
                keep = np.array([tuple(int(u) for u in row) not in tm for row in cands])
                c2 = cr.classes(cands[keep])
                r['noT'] = select(c2, mu0, sd0)
                r['classes']['noT'] = slim(c2)
        if k == 5 and do_neigh and sm['status'] != 'empty':
            nb = neighbours(cr, tuple(sm['sel_prefixes'][0]), beams)
            npre = [p for _, p, _ in nb]
            ext = cr.pool(list(beams) + npre)
            cle = cr.classes(ext)
            se = select(cle, mu0, sd0)
            r['neigh'] = [dict(at=a, prefix=list(p), det=s, survivors=int(len(cr.enumerate(p))),
                               is_truth_prefix=p == tpre) for a, p, s in nb]
            r['ext'] = se
            r['classes']['ext'] = slim(cle)
            if tpre in beams or tpre in npre:
                keep = (ext[:, :3] != np.array(tpre)).any(1)
                c2 = cr.classes(ext[keep])
                r['ext_noTP'] = select(c2, mu0, sd0)
                r['classes']['ext_noTP'] = slim(c2)
        rec['k'][str(k)] = r
    rec['decodes'] = cr.decodes
    rec['seconds'] = round(time.time() - t0, 2)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', required=True, choices=['cal', 'eval'])
    ap.add_argument('--ks', default='5')
    ap.add_argument('--no-neigh', action='store_true')
    ap.add_argument('--nullref', type=int, default=0)
    ap.add_argument('--limit', type=int, default=0, help='debug: only the first N sampled cases')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    ks = [int(x) for x in a.ks.split(',')]
    t0 = time.time()
    out_path = RESULTS/('%s%s_records.jsonl' % (a.split, a.tag))
    with TcxPool(2) as tp:
        cases, inputs = build_cases(tp, SPLIT[a.split])
        base = [c for c in cases if in_base(c)]
        sp = SAMPLE[a.split]
        rng = np.random.default_rng(sp['seed'])
        if a.split == 'cal':
            sel = []
            for s in SPLIT['cal']:
                idx = [i for i, c in enumerate(base) if c['src'] == s]
                sel += sorted(rng.choice(idx, min(sp['per_source'], len(idx)), replace=False).tolist())
        else:
            sel = sorted(rng.choice(len(base), min(sp['total'], len(base)), replace=False).tolist())
        if a.limit:
            sel = sel[:a.limit]
        nullsel = set()
        if a.nullref:
            nullsel = set(np.random.default_rng(303).choice(sel, min(a.nullref, len(sel)), replace=False).tolist())
        census = dict(all_cases=len(cases), base_pool=len(base),
                      by_source={s: dict(cases=sum(1 for c in cases if c['src'] == s),
                                         base=sum(1 for c in base if c['src'] == s),
                                         base_mixed=sum(1 for c in base if c['src'] == s and c['mixed']),
                                         n_tcx_hist=np.bincount([c['n_tcx'] for c in cases if c['src'] == s],
                                                                minlength=16).tolist())
                                     for s in SPLIT[a.split]})
        print(json.dumps(census), flush=True)
        nrng = np.random.default_rng(404)
        with open(out_path, 'w') as f:
            for n, i in enumerate(sel):
                c = base[i]
                rec = run_one(tp, c, ks, not a.no_neigh)
                rec['case_index'] = int(i)
                if i in nullsel:
                    others = [o for o in base if o['src'] != c['src']]
                    o = others[int(nrng.integers(len(others)))]
                    ref = o['ref'][np.arange(c['n_sc']) % len(o['ref'])]
                    nr = run_one(tp, c, [5], False, ref=ref, salt=1)
                    rec['nullref'] = dict(ref_src=o['src'], ref_g=o['g'], null_mu=nr['null_mu'], null_sd=nr['null_sd'],
                                          truth_gate_pass=nr['truth_gate_pass'], k5=nr['k']['5'], seconds=nr['seconds'])
                f.write(json.dumps(rec, default=lambda o: o.tolist() if hasattr(o, 'tolist') else
                                   (int(o) if isinstance(o, np.integer) else float(o))) + '\n')
                f.flush()
                m = rec['k']['5']['main']
                print(n, c['src'], c['g'], 'ntcx', c['n_tcx'], 'beam_truth', rec['k']['5']['truth_in_beam'],
                      'st', m['status'], 'corr', m.get('correct'), 'agree', m.get('agree'),
                      'z', round(m['z'], 2) if 'z' in m else None, 'sec', rec['seconds'],
                      'tot', round(time.time() - t0), flush=True)
    jdump(dict(split=a.split, ks=ks, neighbours=not a.no_neigh, nullref=a.nullref, sampled=len(sel),
               sample=SAMPLE[a.split], census=census, inputs_sha256=inputs,
               probe_sha256=sha256(PROBE_DIR/'tcx_probe'), nc=NC, seconds=round(time.time() - t0, 1)),
          RESULTS/('%s%s_run.json' % (a.split, a.tag)))


if __name__ == '__main__':
    main()
