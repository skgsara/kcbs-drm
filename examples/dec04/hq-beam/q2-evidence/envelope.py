#!/usr/bin/env python3
"""Q2 step B (PLAN.md 6.3): HQ envelope evidence for (j0, j1) candidates of the P2 roles, and for the truth of the tau_D
calibration roles. Development data only (DEV role 1 pseudo-hidden).

    H=examples/dec04/hq-beam
    python3 $H/heavy.py --label q2-envelope -- env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
        work/venv311/bin/python $H/q2-evidence/envelope.py

Score model: the PLAN 4.3 score of the Q1 runs. The model of a role in capture X is fit.fit() on the other capture,
exactly as beam.py builds it; before anything else the two models are checked against the sigma tables and header
tables recorded in work/hq-beam/q1-exact/runs/dev-main.meta.json, and for every role the Q1 main-arm best key is
re-scored with eb.score and must give the recorded S (relative 1e-9). The same is checked for the N2-arm best.

E(k0, k1) = eb.emax: the maximum over all 65,536 (j2, j3) of the role score S(k0, k1, j2, j3) over the role's searched
HQ frames (main anchors), with its argmax (j2, j3). For each evaluated (k0, k1) the argmax key's envelope is compared
with the truth's (env_exact: the final-parse signature equals the truth's on every frame) and its fit F (beam.py's
definition: mean |d| / sigma_L,b over anchored 22-band frames and final bands) is recorded.

P2 roles: E is evaluated for the union of
  the normal-run LSF pick and the truth-deleted-run pick (lsf-picks.json),
  the 32 table-ranked candidates of both runs (the LSF top-32 lists),
  the (j0, j1) of the Q1 main-arm best and of the Q1 N2-arm best (work/hq-beam/q1-exact/runs),
  the truth's (j0, j1) (descriptive only; never part of S* for a P2 role).
Calibration roles (Q1 DEV roles not in P2): E of the truth's (j0, j1) and of the Q1 main-arm best's (j0, j1).
Nothing is decided here; D, tau_D and the flags are computed by analyse.py.

Writes work/hq-beam/q2-evidence/envelope.json.
"""
import json
import resource
import sys
import time
from pathlib import Path
import hashlib
import pickle

import numpy as np

HERE = Path(__file__).resolve().parent
HB = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HB))
import eb  # noqa: E402
import fit  # noqa: E402

WORK = ROOT/'work/hq-beam'
OUT = WORK/'q2-evidence'
Q1 = WORK/'q1-exact'/'runs'
KM3 = eb.known_mask({0, 1, 2, 3})[0]
CAPS = ('dev0448', 'dev1246')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fit_quality(words, anchors, model):
    """beam.py fit_quality, statement for statement (copied so that the gate module is not imported)."""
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
    return (num/den if den else None)


def load_q1(arm):
    out = {}
    with open(Q1/f'dev-{arm}.jsonl') as fh:
        for line in fh:
            r = json.loads(line)
            c = r['cands'][0] if r['cands'] else None
            out[r['id']] = dict(best_key=c['key'] if c else None, best_S=c['S'] if c else None,
                                n_anchored=r['n_anchored'], truth_key=r['truth']['key'], truth_F=r['truth']['F'],
                                truth_kept3=r['truth']['kept'][2])
    return out


def key_bytes(h):
    return np.frombuffer(bytes.fromhex(h), np.uint8)


def finite(x):
    return x is not None and np.isfinite(x)


def main():
    t0 = time.time()
    data = pickle.load(open(WORK/'data-dev.pkl', 'rb'))
    P = json.loads((OUT/'population.json').read_text())
    L = json.loads((OUT/'lsf-picks.json').read_text())
    q1m, q1n2 = load_q1('main'), load_q1('n2')
    meta = json.loads((Q1/'dev-main.meta.json').read_text())
    roles = {f"dev:{r['unit']}:{int(r['group'])}:r1": r for r in data['roles']}
    models, checks = {}, dict(model_vs_q1_meta={}, rescore_main_maxrel=0.0, rescore_n2_maxrel=0.0,
                              emax_ge_beam_best=True)
    for cap in CAPS:
        cal = [c for c in CAPS if c != cap][0]
        m = fit.fit([r for r in data['roles'] if r['fold'] == cal], [c for c in data['calib'] if c['fold'] == cal],
                    cal, dev=True)
        ref = meta['models'][cap]
        eq = {k: m.info[k] == ref[k] for k in ('sigL', 'sigB', 'hdr_f8', 'hdr_f9', 'pair_counts', 'bg_counts')}
        checks['model_vs_q1_meta'][cap] = eq
        assert all(eq.values()), (cap, eq)
        models[cap] = m
    p2ids = {r['id'] for r in P['p2']}
    out = dict(p2={}, calib={}, checks=checks)
    n_emax = 0
    cpu_emax = 0.0

    def role_eval(rid, pairs):
        nonlocal n_emax, cpu_emax
        ro = roles[rid]
        model = models[ro['fold']]
        frames = ro['frames']
        cw = np.array([fr['cw'] for fr in frames], np.uint8)
        anchors = [dict(anchors=fr['anchors']) for fr in frames]
        truth = ro['truth'].astype(np.uint8)
        tsig = eb.sig(eb.apply_key(cw, truth), KM3)
        # model identity: re-score the Q1 main-arm and N2-arm best keys
        for arm, q in (('main', q1m), ('n2', q1n2)):
            b = q[rid]
            if b['best_key'] is not None and finite(b['best_S']):
                s1 = float(eb.score(eb.apply_key(cw, key_bytes(b['best_key'])), KM3, anchors, model).sum())
                rel = abs(s1 - b['best_S'])/max(1.0, abs(s1))
                checks[f'rescore_{arm}_maxrel'] = max(checks[f'rescore_{arm}_maxrel'], rel)
                assert rel <= 1e-9, (rid, arm, s1, b['best_S'])
        res = {}
        for k0, k1 in sorted(set(pairs)):
            r0 = resource.getrusage(resource.RUSAGE_SELF)
            E, (j2, j3) = eb.emax(cw, anchors, model, k0, k1)
            r1 = resource.getrusage(resource.RUSAGE_SELF)
            cpu_emax += (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)
            n_emax += 1
            ent = dict(E=E, j23=[j2, j3], is_truth01=bool(k0 == truth[0] and k1 == truth[1]))
            if np.isfinite(E):
                key = np.array([k0, k1, j2, j3], np.uint8)
                w = eb.apply_key(cw, key)
                ent['env_exact'] = bool(np.all(eb.sig(w, KM3) == tsig))
                ent['key_exact'] = bool(np.array_equal(key, truth))
                ent['F'] = fit_quality(w, anchors, model)
            res[f'{k0},{k1}'] = ent
        bb = q1m[rid]
        if bb['best_key'] is not None and finite(bb['best_S']):
            kb = key_bytes(bb['best_key'])
            e = res[f'{kb[0]},{kb[1]}']['E']
            if not e >= bb['best_S'] - 1e-9*max(1.0, abs(bb['best_S'])):
                checks['emax_ge_beam_best'] = False
        return res, ro, truth

    for rp in P['p2']:
        rid = rp['id']
        lp = L['roles'][rid]
        pairs = [tuple(lp['normal']['pick']), tuple(lp['td']['pick'])]
        pairs += [tuple(x) for x in lp['normal']['top32']] + [tuple(x) for x in lp['td']['top32']]
        for q in (q1m, q1n2):
            if q[rid]['best_key'] is not None:
                kb = key_bytes(q[rid]['best_key'])
                pairs.append((int(kb[0]), int(kb[1])))
        tr = roles[rid]['truth']
        pairs.append((int(tr[0]), int(tr[1])))                 # descriptive only (not part of S* for a P2 role)
        res, ro, truth = role_eval(rid, pairs)
        out['p2'][rid] = dict(cap=rp['cap'], n_frames=len(ro['frames']), n_a=rp['n_anchored'], E=res,
                              truth01=[int(truth[0]), int(truth[1])],
                              q1_main=dict(key=q1m[rid]['best_key'], S=q1m[rid]['best_S']),
                              q1_n2=dict(key=q1n2[rid]['best_key'], S=q1n2[rid]['best_S']),
                              truth_F=q1m[rid]['truth_F'])
        print('p2', rid, len(res), 'pairs', f'{time.time() - t0:.0f}s', flush=True)
    for rc in P['calib']:
        rid = rc['id']
        assert rid not in p2ids
        if rc['n_anchored'] < 1:
            continue
        tr = roles[rid]['truth']
        pairs = [(int(tr[0]), int(tr[1]))]
        if q1m[rid]['best_key'] is not None:
            kb = key_bytes(q1m[rid]['best_key'])
            pairs.append((int(kb[0]), int(kb[1])))
        res, ro, truth = role_eval(rid, pairs)
        out['calib'][rid] = dict(cap=rc['cap'], n_frames=len(ro['frames']), n_a=rc['n_anchored'], E=res,
                                 truth01=[int(truth[0]), int(truth[1])],
                                 q1_main=dict(key=q1m[rid]['best_key'], S=q1m[rid]['best_S']),
                                 truth_F=q1m[rid]['truth_F'])
    # tau_F of Q1 (95th percentile of the truth's F over the calibration capture's main-arm roles), for the
    # descriptive double-deleted view
    tauF = {}
    for cap in CAPS:
        cal = [c for c in CAPS if c != cap][0]
        fs = [v['truth_F'] for k, v in q1m.items() if k.split(':')[1] == cal and v['truth_F'] is not None]
        tauF[cap] = float(np.percentile(fs, 95))
    out['tau_F_q1'] = tauF
    ru = resource.getrusage(resource.RUSAGE_SELF)
    out['info'] = dict(n_emax=n_emax, cpu_emax_s=round(cpu_emax, 2), wall_s=round(time.time() - t0, 1),
                       cpu_self_s=round(ru.ru_utime + ru.ru_stime, 1), lib_sha256=sha(eb.LIB),
                       inputs_sha256={str(p.relative_to(ROOT)): sha(p) for p in (
                           WORK/'data-dev.pkl', OUT/'population.json', OUT/'lsf-picks.json', Q1/'dev-main.jsonl',
                           Q1/'dev-n2.jsonl', Q1/'dev-main.meta.json', HB/'eb.py', HB/'fit.py', HB/'envbeam.c')})
    (OUT/'envelope.json').write_text(json.dumps(out) + '\n')
    print(json.dumps(dict(checks=checks, info=out['info'], tau_F_q1=tauF), indent=1))


if __name__ == '__main__':
    main()
