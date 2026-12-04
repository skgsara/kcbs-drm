#!/usr/bin/env python3
"""Q1 arms of the hq-beam study (PLAN.md 4.3-4.7, 5.2): the j0..j3 beam on hidden-role HQ frames, the pointer-at-264
gate on the final candidates, and per-role records for the analysis. Nothing is decided here: commit / abstain,
thresholds and labels belong to the analysis (PLAN 4.7, 7).

    H=examples/dec04/hq-beam; PY=work/venv311/bin/python
    python3 $H/heavy.py --label q1-syn-main -- $PY $H/beam.py --set syn --arm main
    (arms: main, n1 wrong anchors, n2 truth-deleted, n3 random mask; --subsample N for a seeded subsample of N roles
     stratified by fold; --pilot N for N seeded roles in total; --B1/--B2/--Bf beam widths, default 1024/1024/64)

Folds: DEV by capture (dev0448 <-> dev1246), SYN fold A = {seashore, vibeace, brahms, fishin} <-> fold B (the five
Wangjaesan tracks). The score model of a fold is fitted on the other fold (fit.py), so every record is out of fold.

Per role (one JSON line in work/hq-beam/runs/<set>-<arm>[-<tag>].jsonl):
  id, set, fold, unit, group, role, n_frames, n_anchored (n_a), modes, n_acelp (DEV)
  truth: key (hex, j0..j3), stage scores tS[3], ranks after stages 1..3 (PLAN 4.4 truth survival; -1 = prefix cut,
         -4 = deleted by design in n2), kept flags, G264 pass, fit F, frames whose envelope is final by bit 104,
         identifiable key bits (read by at least one frame's truth parse), n2 deletions
  cands: the final Bf candidates in score order: key, S, F, g264 (every frame reason ok and ptr_end 264), env_exact
         (true class and final band energies on every frame = the final-parse signature equals the truth's on every
         frame), key_exact, near_exact (same class and every band final in both within one index step), err_db
         (mean |dE| over bands final in both, in dB), sig (role-level hash of the frame signatures; candidates with
         equal sig have identical envelopes on every frame), fs (frame scores)
  cpu_s: CPU seconds of the beam call; per-stage candidate counts.
n3: each frame's j0..j3 ciphertext gets its own seeded XOR (data.py), so no key fits the role; env_exact is measured
against each frame's own truth (truth key XOR that frame's mask); truth ranks are not defined (no single truth).
--check: for every role, the final candidates' S is recomputed by one-shot scoring (eb.score with j0..j3 known) and
must agree to 1e-9; with the truth kept, its candidate must be env_exact with S = tS[2].
"""
import argparse
import json
import pickle
import resource
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import eb  # noqa: E402
import fit  # noqa: E402
import gate  # noqa: E402

WORK = ROOT/'work/hq-beam'
SEED = 20261204
FOLDS = dict(dev=('dev0448', 'dev1246'), syn=('A', 'B'))
KM3 = eb.known_mask({0, 1, 2, 3})[0]
DB = 10*np.log10(2.0)
ARMS = ('main', 'n1', 'n2', 'n3')


def role_id(ro):
    return f"{ro['set']}:{ro['unit']}:{ro['group']}:r{ro['role']}"


def role_inputs(ro, arm):
    frames = ro['frames']
    cw = np.array([fr['cw'] for fr in frames], np.uint8)
    tk = np.repeat(ro['truth'][None, :], len(frames), 0)
    if arm == 'n3':
        m = np.array([fr['n3_mask'] for fr in frames], np.uint8)
        cw = eb.apply_key(cw, m)
        tk = tk ^ m
    anchors = [dict(anchors=(fr['anchors_n1'] if arm == 'n1' else fr['anchors'])) for fr in frames]
    return cw, tk, anchors


def fit_quality(words, anchors, model):
    """F terms of one candidate: |d| / sigma_L,b over anchored frames and final bands of 22-band parses."""
    p = eb.parse(words, KM3)
    num, den = 0.0, 0
    for i, fa in enumerate(anchors):
        if not fa['anchors'] or p['clas'][i] not in (0, 2):
            continue
        nf = min(int(p['n_fin'][i]), eb.NB)
        for L, A in fa['anchors']:
            d = np.abs(p['E'][i, :nf].astype(np.float64) - A[:nf])
            num += float((d/model.sigL[abs(L) - 1, :nf]).sum())
            den += nf
    return (num/den if den else None), p


def compare_env(pc, pt):
    """near_exact per frame and mean |dE| (dB) over bands final in both"""
    ne = True
    errs = []
    for i in range(len(pc['clas'])):
        if pc['clas'][i] != pt['clas'][i] or pc['status'][i] == 3 or pt['status'][i] == 3:
            ne = False
            continue
        nf = min(int(pc['n_fin'][i]), int(pt['n_fin'][i]))
        if nf and np.any(np.abs(pc['bq1'][i, :nf] - pt['bq1'][i, :nf]) > 1):
            ne = False
        if nf:
            errs.append(np.abs(pc['E'][i, :nf].astype(np.float64) - pt['E'][i, :nf]).mean()*DB)
    return ne, (float(np.mean(errs)) if errs else None)


def role_sig(sigs):
    h = np.uint64(1469598103934665603)
    out = 1469598103934665603
    for s in sigs:
        out = ((out ^ int(s)) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    del h
    return f'{out:016x}'


def run_role(ro, arm, model, B, check):
    cw, tk, anchors = role_inputs(ro, arm)
    nF = len(cw)
    truth = None if arm == 'n3' else ro['truth'].astype(np.int32)
    r0 = resource.getrusage(resource.RUSAGE_SELF)
    res = eb.beam(cw, anchors, model, B1=B[0], B2=B[1], Bf=B[2], seed=SEED, truth=truth, n2=(arm == 'n2'))
    r1 = resource.getrusage(resource.RUSAGE_SELF)
    cpu = (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)
    tw = eb.apply_key(cw, tk)                         # per-frame truth words (j4.. ciphertext)
    tsig = eb.sig(tw, KM3)
    tF, pt = fit_quality(tw, anchors, model)
    pr = eb.parse(tw, KM3, readmap=True)
    rm = np.bitwise_or.reduce(pr['readmap'], axis=0)
    ident = int(sum(bin(int(rm[o])).count('1') for o in eb.KEY_OCT[:4]))
    cands = []
    for b in range(len(res['S'])):
        k = res['keys'][b]
        cwk = eb.apply_key(cw, np.repeat(k[None, :], nF, 0))
        F, pc = fit_quality(cwk, anchors, model)
        ne, err = compare_env(pc, pt)
        cands.append(dict(key=bytes(k).hex(), S=float(res['S'][b]), F=F,
                          env_exact=bool(np.all(res['sig'][b] == tsig)),
                          key_exact=bool(arm != 'n3' and np.array_equal(k, ro['truth'])),
                          near_exact=ne, err_db=err, sig=role_sig(res['sig'][b]),
                          fs=[float(x) for x in res['fs'][b]], words=cwk))
    if check:
        for c in cands:
            s1 = float(eb.score(c['words'], KM3, anchors, model).sum())
            assert (abs(s1 - c['S']) <= 1e-9*max(1.0, abs(s1))) or (np.isneginf(s1) and np.isneginf(c['S'])), \
                (role_id(ro), s1, c['S'])
        if truth is not None and arm != 'n2' and res['info'][5]:
            tc = [c for c in cands if c['key_exact']]
            assert len(tc) == 1 and tc[0]['env_exact'] and abs(tc[0]['S'] - res['tS'][2]) <= 1e-9*max(1, abs(tc[0]['S']))
    info = res['info']
    rec = dict(id=role_id(ro), set=ro['set'], fold=ro['fold'], unit=ro['unit'], group=int(ro['group']),
               role=int(ro['role']), arm=arm, n_frames=nF, n_anchored=int(sum(bool(a['anchors']) for a in anchors)),
               modes=[int(x) for x in cw[:, 0]], n_acelp=ro.get('n_acelp'),
               truth=dict(key=bytes(ro['truth']).hex(), tS=[None if not np.isfinite(x) else float(x) for x in res['tS']],
                          rank=[int(x) for x in info[0:3]], kept=[int(x) for x in info[3:6]], F=tF,
                          final_by_104=int((pt['n_fin'] == pt['bands']).sum()), ident_bits=ident,
                          n2_deleted=int(info[6]), classes=[int(x) for x in pt['clas']]),
               counts=dict(kept1=int(info[7]), kept2=int(info[11]), finite=[int(x) for x in info[8:11]]),
               cpu_s=round(cpu, 4), cands=cands, truth_words=tw)
    return rec


def gate_records(recs):
    """G264 on the final candidates of a list of role records (one decoder run), and on the truth words."""
    words, owner = [], []
    for ri, r in enumerate(recs):
        for ci, c in enumerate(r['cands']):
            words.append(c['words'])
            owner.append((ri, ci, len(c['words'])))
        words.append(r['truth_words'])
        owner.append((ri, -1, len(r['truth_words'])))
    if not words:
        return
    W = np.concatenate(words)
    g = gate.run_gate(W, tag='beam')
    ok = gate.passes(g)
    o = 0
    for ri, ci, n in owner:
        p = bool(ok[o:o + n].all())
        reasons = sorted({gate.REASONS[int(x)] for x in g['reason'][o:o + n][~ok[o:o + n]]}) if not p else []
        if ci < 0:
            recs[ri]['truth']['g264'] = p
            recs[ri]['truth']['g264_fail_reasons'] = reasons
        else:
            recs[ri]['cands'][ci]['g264'] = p
            if not p:
                recs[ri]['cands'][ci]['g264_fail'] = reasons
        o += n


def select(roles, args):
    idx = np.arange(len(roles))
    if args.pilot:
        rng = np.random.default_rng([SEED, 7, args.pilot, 1 if args.set == 'dev' else 2])
        idx = np.sort(rng.choice(idx, size=min(args.pilot, len(idx)), replace=False))
    elif args.subsample:
        rng = np.random.default_rng([SEED, 8, args.subsample, 1 if args.set == 'dev' else 2])
        folds = FOLDS[args.set]
        per = {f: np.flatnonzero([roles[i]['fold'] == f for i in idx]) for f in folds}
        tot = len(idx)
        keep = []
        for f in folds:
            m = int(round(args.subsample*len(per[f])/tot))
            keep += rng.choice(per[f], size=min(m, len(per[f])), replace=False).tolist()
        idx = np.sort(np.array(keep, int))
    if args.limit:
        idx = idx[:args.limit]
    return [roles[i] for i in idx]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--set', choices=('dev', 'syn'), required=True)
    ap.add_argument('--arm', choices=ARMS, required=True)
    ap.add_argument('--B1', type=int, default=1024)
    ap.add_argument('--B2', type=int, default=1024)
    ap.add_argument('--Bf', type=int, default=64)
    ap.add_argument('--pilot', type=int, default=0)
    ap.add_argument('--subsample', type=int, default=0)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--min-frames', type=int, default=1, help='n3: 2 (PLAN 5.2)')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--tag', default='')
    ap.add_argument('--gate-every', type=int, default=50, help='roles per gate decoder run')
    args = ap.parse_args()
    data = pickle.load(open(WORK/f'data-{args.set}.pkl', 'rb'))
    roles = data['roles']
    if args.arm == 'n3' and args.min_frames < 2:
        args.min_frames = 2
    roles = [r for r in roles if len(r['frames']) >= args.min_frames]
    roles = select(roles, args)
    out_dir = WORK/'runs'
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f'{args.set}-{args.arm}' + (f'-{args.tag}' if args.tag else '')
    out = out_dir/f'{name}.jsonl'
    meta = dict(set=args.set, arm=args.arm, B=[args.B1, args.B2, args.Bf], seed=SEED, roles=len(roles),
                pilot=args.pilot, subsample=args.subsample, limit=args.limit, min_frames=args.min_frames,
                check=args.check, lib_sha256=gate.sha(eb.LIB), gate=json.loads((WORK/'build-gate.json').read_text())[
                    'binary_sha256'], models={})
    t0 = time.time()
    B = (args.B1, args.B2, args.Bf)
    with open(out, 'w') as fo:
        for fold in FOLDS[args.set]:
            cal = [f for f in FOLDS[args.set] if f != fold][0]
            cal_roles = [r for r in data['roles'] if r['fold'] == cal]
            cal_words = [c for c in data['calib'] if c['fold'] == cal]
            model = fit.fit(cal_roles, cal_words, cal, dev=(args.set == 'dev'))
            meta['models'][fold] = model.info
            todo = [r for r in roles if r['fold'] == fold]
            buf = []
            for i, ro in enumerate(todo):
                buf.append(run_role(ro, args.arm, model, B, args.check))
                if len(buf) >= args.gate_every or i == len(todo) - 1:
                    gate_records(buf)
                    for r in buf:
                        r.pop('truth_words')
                        for c in r['cands']:
                            c.pop('words')
                        fo.write(json.dumps(r) + '\n')
                    fo.flush()
                    buf = []
    meta['wall_s'] = round(time.time() - t0, 1)
    ru = resource.getrusage(resource.RUSAGE_SELF)
    rc = resource.getrusage(resource.RUSAGE_CHILDREN)
    meta['cpu_self_s'] = round(ru.ru_utime + ru.ru_stime, 1)
    meta['cpu_children_s'] = round(rc.ru_utime + rc.ru_stime, 1)
    (out_dir/f'{name}.meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print(json.dumps({k: v for k, v in meta.items() if k != 'models'}, indent=1))


if __name__ == '__main__':
    main()
