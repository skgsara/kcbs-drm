#!/usr/bin/env python3
"""Q2 step A (PLAN.md 6.2): the v3 LSF picks, out-of-fold confidences and v1 accept flags of the P2 roles, in the normal
and the truth-deleted (td) run. Development data only (DEV role 1 pseudo-hidden).

    H=examples/dec04/hq-beam
    python3 $H/heavy.py --label q2-lsf-solve -- python3 $H/q2-evidence/lsf_picks.py solve
    python3 $H/heavy.py --label q2-lsf-conf  -- python3 $H/q2-evidence/lsf_picks.py conf

Run with the system python3 (the interpreter the v4-k64 runs and folds were made with), so that the regression checks
can ask for exact equality.

solve   The 54 P2 roles of the saved v4-k64 runs (work/v4-k64/dev32 and devtd32, K=32) are reused. The other 47 P2 roles
        (groups with an ACELP share < 0.5, outside those runs) are solved here by calling
        examples/dec03/v4-k64/lsf_joint_k.solve_role unchanged, exactly as its main() calls it for `dev SRC OUT
        --roles 1 --exclude-gids LO:HI --chain-k 32 --save-cands C.pkl [--truth-deleted]`: role 1 pseudo-hidden, the
        LSF scales fitted on devvals without the capture's own groups, two rounds, no re-ranker inside the search, K=32,
        candidates saved. Only the group selection differs (these gids instead of --min-acelp 0.5).
        Regression first: 5 seeded saved P2 roles (population.json) are solved the same way in both modes, and every
        field of their records (k0, k1, top_keys, top_S, top_chain, smax, flips, ...) and their saved candidates
        (top, real, tab, ber, inv) must equal the saved dev32 / devtd32 files exactly. Any difference stops the run.
        Writes work/hq-beam/q2-evidence/lsf/solve.pkl.
conf    Variant A of v4-k64 (the v3 recipe at K=32, cross-capture): for each test capture, the re-ranker densities and
        j0/j1 prior are fitted on the other capture (rerank_k.fit_densities, train_prior) and the conditional-logit
        weights on the other capture's saved roles (v4-k64 analyse.fit_w on the K=32 rows of cvfold-<test>.pkl). The
        pick is the re-ranker argmax among the 32 table-ranked candidates, the confidence its softmax probability.
        Saved roles: from cvfold-<test>.pkl rows ('dev', test) and ('devtd', test), exactly as v4-k64 analyse.py.
        New roles: rerank_k.features() on the candidates solved here, with the refitted fold densities.
        Regression checks before anything else is written:
          * the refitted fold densities give the regression roles' features equal to cvfold's (first 32 rows);
          * saved roles' out-of-fold confidences reproduce work/v4-k64/analyse/cv-k32-v3recipe.json per_role to 1e-12
            (and its hits);
          * truth-deleted acceptance at 0.7 over all 490 saved roles reproduces 286/490 = 0.584.
        Writes work/hq-beam/q2-evidence/lsf-picks.json: for every P2 role and both runs, the pick (j0, j1), the
        confidence, hit, v1 accept rule, the 32 table-ranked candidates (the "LSF top-32 list"), whether the truth is
        listed, and (normal run) whether a wrong pick is LSF-equivalent to the truth (its decoded LSF chain over the
        whole group equals the truth's, as v4-k64 analyse.equiv_check).
"""
import hashlib
import importlib.util
import json
import pickle
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V4 = ROOT/'examples/dec03/v4-k64'
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(V4))
OUT = ROOT/'work/hq-beam/q2-evidence'
V4W = ROOT/'work/v4-k64'
CAPS = {'dev1246': ('work/devsets/dev1246.npz', (0, 622)), 'dev0448': ('work/devsets/dev0448.npz', (622, 1805))}
K = 32


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def v4_analyse():
    spec = importlib.util.spec_from_file_location('v4k64_analyse', V4/'analyse.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def population():
    P = json.loads((OUT/'population.json').read_text())
    return P['p2'], P['regression_roles']


def all_groups(cap):
    from lsf_solve import load_groups
    A = SimpleNamespace(skip=0, groups=10**9, min_acelp=0.0)
    return {G['gid']: G for G in load_groups('dev', str(ROOT/CAPS[cap][0]), A)}


def same(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind == 'f' or b.dtype.kind == 'f':
        return bool(np.all((a == b) | (np.isnan(a) & np.isnan(b))))
    return bool(np.all(a == b))


# ---------------------------------------------------------------------------------------------------------- solve
def cmd_solve():
    import lsf_joint_k as LJ
    from lsf_solve import fit_scales
    p2, reg_ids = population()
    t0 = time.time()
    res = dict(new={}, regression={}, info={})
    for cap, (src, (lo, hi)) in CAPS.items():
        scales = fit_scales(str(ROOT/'work/devsets/devvals.npz'), list(range(lo, hi)))
        groups = all_groups(cap)
        todo = [r for r in p2 if r['cap'] == cap and (not r['in_saved'] or r['id'] in reg_ids)]
        saved = {}
        for mode, d in (('normal', 'dev32'), ('td', 'devtd32')):
            J = np.load(V4W/d/f'joint-{cap}-r1.npz')
            with open(V4W/d/f'cands-{cap}-r1.pkl', 'rb') as fh:
                Cs = pickle.load(fh)
            saved[mode] = (J, {int(C['gid']): C for C in Cs})
        for ro in sorted(todo, key=lambda r: (r['id'] not in reg_ids, r['gid'])):
            G = groups[ro['gid']]
            for mode in ('normal', 'td'):
                a = SimpleNamespace(rounds=2, null_reps=100, combine_w=0.0, save_cands='yes', no_extra=False,
                                    truth_deleted=(mode == 'td'), random_mask_null=None)
                fr = G['frames'].copy()
                good = np.zeros(60, bool)
                good[0::4] = True
                good[1::4] = True
                t1 = time.time()
                R = LJ.solve_role(G, fr, good, 1, a, K, scales, None, 0, 'td' if mode == 'td' else None)
                assert R is not None, ro['id']
                rec, cand = R['rec'], R['cand']
                ent = dict(rec=rec, cand=cand, wall_s=time.time() - t1)
                if ro['id'] in reg_ids:
                    J, Cd = saved[mode]
                    i = int(np.flatnonzero((J['gid'] == ro['gid']) & (J['role'] == 1))[0])
                    bad = [k for k in J.files if not same(J[k][i], rec[k])]
                    Cs_ = Cd[ro['gid']]
                    bad += [f'cand.{k}' for k in ('top', 'real', 'tab', 'ber', 'inv', 'slots', 'modes', 'good', 'truth')
                            if not same(Cs_[k], cand[k])]
                    ent['regression'] = dict(fields_compared=list(J.files), mismatched=bad)
                    print('regression', mode, ro['id'], 'mismatched:', bad, flush=True)
                    if bad:
                        raise SystemExit(f'regression failed for {ro["id"]} {mode}: {bad}')
                    res['regression'].setdefault(ro['id'], {})[mode] = ent
                else:
                    res['new'].setdefault(ro['id'], {})[mode] = ent
                print(mode, ro['id'], f"k=({rec['k0']},{rec['k1']}) truth=({rec['t0']},{rec['t1']}) "
                      f"{ent['wall_s']:.1f}s", flush=True)
    res['info'] = dict(wall_s=time.time() - t0, lsf_joint_k_sha256=sha(V4/'lsf_joint_k.py'),
                       n_new=len(res['new']), n_regression=len(res['regression']))
    (OUT/'lsf').mkdir(parents=True, exist_ok=True)
    with open(OUT/'lsf'/'solve.pkl', 'wb') as fh:
        pickle.dump(res, fh, protocol=4)
    print(json.dumps(res['info'], indent=1))


# ---------------------------------------------------------------------------------------------------------- conf
def equiv(C, pick):
    """(truth listed, wrong pick LSF-equivalent to the truth) as v4-k64 analyse.equiv_check."""
    top = np.asarray(C['top'])
    ti = np.flatnonzero(top == C['truth'])
    if not len(ti):
        return False, False
    if pick == C['truth']:
        return True, False
    pj = np.flatnonzero(top == pick)
    return True, bool(len(pj) and same(C['real'][pj[0]], C['real'][ti[0]]))


def cmd_conf():
    import rerank_k as RK
    from lsf_joint_k import train_prior
    A4 = v4_analyse()
    p2, reg_ids = population()
    S = pickle.load(open(OUT/'lsf'/'solve.pkl', 'rb'))
    cvref = json.loads((V4W/'analyse'/'cv-k32-v3recipe.json').read_text())
    out = dict(roles={}, regression={}, fold={})
    td_all = []
    for test in CAPS:
        train = [c for c in CAPS if c != test][0]
        f = pickle.load(open(V4W/'analyse'/f'cvfold-{test}.pkl', 'rb'))
        assert f['train'] == train
        # fold weights (v3 recipe at K=32), exactly as v4-k64 analyse.dev_analysis
        w, sd = A4.fit_w(A4.cv_rows(f['rows'][('dev', train)], K))
        rows_n = A4.cv_rows(f['rows'][('dev', test)], K)
        rows_t = A4.cv_rows(f['rows'][('devtd', test)], K)
        cn, hn, pn = A4.apply_w(rows_n, w, sd)
        ct, ht, pt = A4.apply_w(rows_t, w, sd)
        ref = np.array(cvref[test]['per_role']['conf'])
        refh = np.array(cvref[test]['per_role']['hit'])
        out['regression'][f'conf_{test}'] = dict(n=len(cn), max_abs_diff=float(np.max(np.abs(cn - ref))),
                                                 hits_equal=bool(np.array_equal(hn.astype(int), refh)))
        assert np.max(np.abs(cn - ref)) <= 1e-12 and np.array_equal(hn.astype(int), refh), out['regression']
        assert not ht.any()
        td_all.append(ct)
        out['fold'][test] = dict(train=train, w=(w/sd).tolist())
        # refitted fold densities and prior (for the new roles)
        t0 = time.time()
        static, pair = RK.fit_densities(np.arange(*RK.CAPS[train]))
        prior = train_prior([str(ROOT/f'work/devsets/{train}.npz')])
        out['fold'][test]['t_fit_s'] = time.time() - t0
        frames = {g: G['frames'] for g, G in all_groups(test).items()}
        cvrow = {(tag, r['gid']): r for tag in ('dev', 'devtd') for r in f['rows'][(tag, test)]}
        rown = {r['gid']: (i, r) for i, r in enumerate(f['rows'][('dev', test)])}
        rowt = {r['gid']: (i, r) for i, r in enumerate(f['rows'][('devtd', test)])}
        cand_saved = {}
        for mode, d in (('normal', 'dev32'), ('td', 'devtd32')):
            with open(V4W/d/f'cands-{test}-r1.pkl', 'rb') as fh:
                cand_saved[mode] = {int(C['gid']): C for C in pickle.load(fh)}

        def new_rows(entries):
            """cv_rows-format rows (and v1 / accept) for roles solved here."""
            recs = [e['rec'] for e in entries]
            J = {k: np.array([r[k] for r in recs]) for k in recs[0] if not k.startswith('x_') or k == 'x_K'}
            rows = []
            for i, e in enumerate(entries):
                C = e['cand']
                F = RK.features(C, J, frames[int(C['gid'])], static, pair, prior, K)
                v1, acc = RK.v1_at_k(J, i, C, K)
                rows.append(dict(gid=int(C['gid']), F=F, top=RK.topk(C, K), truth=int(C['truth']),
                                 v1_32=v1, acc_32=acc))
            return rows
        # regression: the new-role path (solve.pkl candidates + refitted fold densities) on the regression roles
        # against the saved path (cvfold features). The densities are refitted with one BLAS thread (PLAN 8); the
        # cvfold features were made with OpenBLAS's default threads, which changes the pair-GMM fits in the last bits
        # (diagnosed in examples/dec04/v4-k256-prep/dev-k256/NOTES.md), so features are compared with a relative
        # tolerance and the end-to-end pick / confidence are compared too.
        for rid, ent in S['regression'].items():
            ro = next(r for r in p2 if r['id'] == rid)
            if ro['cap'] != test:
                continue
            for mode, tag in (('normal', 'dev'), ('td', 'devtd')):
                nr = new_rows([ent[mode]])[0]
                cr = cvrow[(tag, ro['gid'])]
                F0 = cr['F'][:K]
                fin = np.isfinite(F0) & np.isfinite(nr['F'])
                diff = float(np.max(np.abs(nr['F'] - F0)[fin])) if fin.any() else 0.0
                rel = float(np.max((np.abs(nr['F'] - F0)/np.maximum(1.0, np.abs(F0)))[fin])) if fin.any() else 0.0
                eqfin = bool(np.array_equal(np.isfinite(nr['F']), np.isfinite(F0)))
                c1, _, p1 = A4.apply_w(A4.cv_rows([nr], K), w, sd)
                i0, _ = (rown if mode == 'normal' else rowt)[ro['gid']]
                c0, p0 = (cn[i0], pn[i0]) if mode == 'normal' else (ct[i0], pt[i0])
                out['regression'].setdefault('features', {})[f'{rid}:{mode}'] = dict(
                    max_abs_diff=diff, max_rel_diff=rel, finite_pattern_equal=eqfin,
                    bit_equal=bool(same(nr['F'], F0)), v1_equal=bool(nr['v1_32'] == cr['v1_32']),
                    acc_equal=bool(nr['acc_32'] == cr['acc_32']), pick_equal=bool(p1[0] == p0),
                    conf_abs_diff=float(abs(c1[0] - c0)))
                assert rel <= 1e-9 and eqfin and nr['v1_32'] == cr['v1_32'] and nr['acc_32'] == cr['acc_32'] \
                    and p1[0] == p0 and abs(c1[0] - c0) <= 1e-9, out['regression']['features']
        # every P2 role of this capture
        for ro in [r for r in p2 if r['cap'] == test]:
            ent = {}
            for mode in ('normal', 'td'):
                if ro['in_saved']:
                    i, r = (rown if mode == 'normal' else rowt)[ro['gid']]
                    conf, pick = (cn[i], pn[i]) if mode == 'normal' else (ct[i], pt[i])
                    C = cand_saved[mode][ro['gid']]
                    v1, acc = r['v1_32'], r['acc_32']
                    src = 'saved'
                else:
                    e = S['new'][ro['id']][mode]
                    nr = A4.cv_rows(new_rows([e]), K)
                    c_, h_, p_ = A4.apply_w(nr, w, sd)
                    conf, pick = c_[0], p_[0]
                    C = e['cand']
                    v1, acc = nr[0]['v1'], nr[0]['acc']
                    src = 'solved'
                truth = int(C['truth'])
                listed, eqv = equiv(C, int(pick))
                ent[mode] = dict(pick=[int(pick) >> 8, int(pick) & 255], conf=float(conf), hit=bool(int(pick) == truth),
                                 truth=[truth >> 8, truth & 255], v1=[int(v1) >> 8, int(v1) & 255], v1_acc=bool(acc),
                                 top32=[[int(k) >> 8, int(k) & 255] for k in np.asarray(C['top'])[:K]],
                                 truth_listed=listed, lsf_equiv=eqv, src=src)
                if mode == 'td':
                    assert not ent[mode]['hit'] and not listed
            out['roles'][ro['id']] = ent
    tda = np.concatenate(td_all)
    out['regression']['td_accept_0p7_490'] = dict(k=int((tda >= 0.7).sum()), n=int(len(tda)),
                                                  p=float((tda >= 0.7).mean()))
    assert (tda >= 0.7).sum() == 286 and len(tda) == 490, out['regression']['td_accept_0p7_490']
    out['inputs_sha256'] = {str(p.relative_to(ROOT)): sha(p) for p in (
        V4W/'analyse'/'cvfold-dev1246.pkl', V4W/'analyse'/'cvfold-dev0448.pkl', V4W/'analyse'/'cv-k32-v3recipe.json',
        OUT/'lsf'/'solve.pkl', V4/'lsf_joint_k.py', V4/'rerank_k.py', V4/'analyse.py')}
    (OUT/'lsf-picks.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out['regression'], indent=1))


if __name__ == '__main__':
    {'solve': cmd_solve, 'conf': cmd_conf}[sys.argv[1]]()
