#!/usr/bin/env python3
"""v4-k64 analyse phase (development data only): K=32 against K=64 for the hidden-role LSF search.

Subcommands (heavy ones are started by hand under `nice -n 19`, at most 2 at once and 1 while a registered
evaluation runs; `run` records them in work/v4-k64/analyse/jobs.jsonl):

  python3 analyse.py run NAME [--out PATH ...] -- CMD ...   run CMD under nice 19, append a jobs.jsonl line
  python3 analyse.py cvfold TEST                            DEV fold features (test capture TEST)
  python3 analyse.py synfeat RUN ...                        re-ranker features of saved synthetic candidates
  python3 analyse.py fixup-list                             groups whose refit role-2 pick differs from v3's (role 3
                                                            then needs a one-group integrated run; none were found)
  python3 analyse.py listen-prep                            joint.npz files for syn_listen.py
  work/venv311/bin/python analyse.py segstoi DIR SYN JOINT  per-segment eSTOI of a syn_listen.py output dir
  python3 analyse.py report                                 everything else; writes results.json

Order used (2026-12-04; job records in work/v4-k64/analyse/jobs.jsonl): cvfold dev1246 and cvfold dev0448 (in
parallel); rerank_k.py fit --k 64 on dev64 (the K=64 refit, work/v4-k64/analyse/model-k64-signed-nostatic.pkl) and
rerank_k.py fit on dev32 (must reproduce the v3 pickle, SHA-256 33327126...); synfeat for the normal and null runs;
fixup-list; listen-prep; analyse_listen.sh (frozen syn_listen.py, then segstoi); analyse_timing.sh; report.

Inputs (all made by the setup and measure phases, see measure.json): work/v4-k64/{vb05,am02}/ (normal runs, K=64
with the exact K=32 emulated, v3 re-ranker in the search, candidates saved), work/v4-k64/dev64 and dev32 (DEV proxy,
role 1 pseudo-hidden, no re-ranker), the null runs work/v4-k64/{vb05,am02}-td{2,3}, vb05-rm{2,3}, devtd64/devtd32.

DEV fold features (cvfold) use rerank_k.features() exactly as rerank_k.py's cross-capture folds do (densities and
prior learned on the training capture), for the 64 candidates of every role of both captures, plus the truth-deleted
DEV candidates of the test capture (scored with the fold model, so out of sample). The first 32 rows are bitwise the
K=32 features (each row is computed from its candidate alone), so the K=32 recipe, the K=32 weights on 64-candidate
lists and the K=64 refit all come from one feature pass. The K=32 recipe must reproduce
work/dec03-rerank/rerank-cv-v3.json; report stops if it does not.

Synthetic features (synfeat) use the densities and prior of the both-capture models (v3 and the K=64 refit share
them: same data, same seed, checked in report). Pair densities are scored in one batch per lag instead of one row at
a time, which changes utilities by at most ~1e-13; report checks F @ w_v3 against the in-run utilities x_top_util.
"""
import hashlib
import json
import os
from pathlib import Path
import pickle
import subprocess
import sys
import time

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
W = ROOT/'work/v4-k64'
AD = W/'analyse'
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(HERE))

V3 = ROOT/'work/dec03-rerank/model-v3-signed-nostatic.pkl'
CV_V3 = ROOT/'work/dec03-rerank/rerank-cv-v3.json'
REFIT = AD/'model-k64-signed-nostatic.pkl'
SYN = {'vb05': ROOT/'work/syn/vb05/syn.npz', 'am02': ROOT/'work/syn/am02/syn.npz'}
BUSY = 'run_capture_eval2|run_check.sh|recover_carousel_keys'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ----------------------------------------------------------------------------------------------- job runner
def cmd_run(argv):
    name = argv[0]
    i = argv.index('--')
    opts, cmd = argv[1:i], argv[i + 1:]
    outs = [opts[j + 1] for j in range(len(opts)) if opts[j] == '--out']
    AD.mkdir(parents=True, exist_ok=True)
    busy = subprocess.run(['pgrep', '-f', BUSY], capture_output=True, text=True).stdout.strip()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    t0 = time.time()
    start = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    rc = subprocess.call(['nice', '-n', '19'] + cmd, cwd=ROOT, env=env)
    rec = dict(name=name, cmd=' '.join(cmd), start=start, end=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               wall_s=round(time.time() - t0, 1), rc=rc, eval_busy_at_start=bool(busy),
               outputs={o: (sha(ROOT/o) if (ROOT/o).is_file() else None) for o in outs})
    with open(AD/'jobs.jsonl', 'a') as fh:
        fh.write(json.dumps(rec) + '\n')
    sys.exit(rc)


# ----------------------------------------------------------------------------------------------- DEV folds
def cmd_cvfold(test):
    import rerank_k as R
    from lsf_joint_k import train_prior
    train = [c for c in R.CAPS if c != test][0]
    t0 = time.time()
    static, pair = R.fit_densities(np.arange(*R.CAPS[train]))
    prior = train_prior([str(ROOT/f'work/devsets/{train}.npz')])
    t_fit = time.time() - t0
    out = dict(test=test, train=train, t_fit=t_fit, rows={})
    for tag, ddir, caps in (('dev', W/'dev64', tuple(R.CAPS)), ('devtd', W/'devtd64', (test,))):
        for cap in caps:
            J = np.load(ddir/f'joint-{cap}-r1.npz')
            with open(ddir/f'cands-{cap}-r1.pkl', 'rb') as fh:
                Cs = pickle.load(fh)
            frames = R.ciphers(cap)
            rows = []
            t1 = time.time()
            for C in Cs:
                i = int(np.flatnonzero((J['gid'] == C['gid']) & (J['role'] == C['role']))[0])
                F = R.features(C, J, frames[C['gid']], static, pair, prior, 64)
                v32, a32 = R.v1_at_k(J, i, C, 32)
                v64, a64 = R.v1_at_k(J, i, C, 64)
                rows.append(dict(gid=int(C['gid']), i=i, F=F, top=R.topk(C, 64), truth=int(C['truth']),
                                 v1_32=v32, acc_32=a32, v1_64=v64, acc_64=a64, ntop=len(C['top'])))
            out['rows'][(tag, cap)] = rows
            print(tag, cap, len(rows), f'{time.time() - t1:.0f}s', flush=True)
    with open(AD/f'cvfold-{test}.pkl', 'wb') as fh:
        pickle.dump(out, fh, protocol=4)
    print('done', f'{time.time() - t0:.0f}s')


# ----------------------------------------------------------------------------------------------- synthetic features
def fast_cand_features(top, top_S, top_chain, real, ber, inv, slots, modes, good, c0, c1, static, pair, prior):
    """rerank_k.cand_features() with the pair densities scored in one batch per lag (same terms, same summation
    order; utilities differ from the row-at-a-time path by ~1e-13)."""
    import rerank_k as R
    from lsf_joint_k import family
    K = len(top)
    F = np.full((K, len(R.FEATS)), np.nan)
    F[:, 0] = top_S[:K]
    F[:, 1] = top_chain[:K]
    fams = [family(modes[s]) for s in slots]
    pl = []
    for k, key in enumerate(top):
        idx = ((c0 ^ (int(key) >> 8)) << 8) | (c1 ^ (int(key) & 255))
        F[k, 2] = sum(prior[f][x] if f in prior else 0.0 for f, x in zip(fams, idx))
        Rr = real[k].astype(np.float64)/R.SC
        fr = [f for f in range(60) if good[f] and np.isfinite(Rr[f]).all()]
        pl.append((Rr, fr))
        F[k, 5] = ber[k].sum()
        F[k, 6] = inv[k].sum()
    sts = [static.score_samples(Rr[fr]) if fr else np.zeros(0) for Rr, fr in pl]
    req = {L: [] for L in pair}
    for k, (Rr, fr) in enumerate(pl):
        for a, (u, w) in enumerate(zip(fr[:-1], fr[1:])):
            if w - u in pair:
                req[w - u].append((k, a, np.concatenate([Rr[u], Rr[w]])))
    val = {}
    for L, rq in req.items():
        if rq:
            for (k, a, _), v in zip(rq, pair[L].score_samples(np.array([x[2] for x in rq]))):
                val[(k, a)] = v
    for k, (Rr, fr) in enumerate(pl):
        st = sts[k]
        F[k, 3] = st.sum()
        sp = 0.0
        for a, (u, w) in enumerate(zip(fr[:-1], fr[1:])):
            if w - u in pair:
                sp += val[(k, a)] - st[a]
        F[k, 4] = sp
    return F


SYN_RUNS = {'vb05': 'vb05', 'am02': 'am02', 'vb05-td3': 'vb05', 'vb05-td2': 'vb05', 'am02-td3': 'am02',
            'am02-td2': 'am02', 'vb05-rm3': 'vb05', 'vb05-rm2': 'vb05'}


def load_joint(d, k):
    z = np.load(W/d/f'joint{k}.npz')
    return {f: z[f] for f in z.files}


def cmd_synfeat(runs):
    from lsf_solve import load_groups
    with open(V3, 'rb') as fh:
        m = pickle.load(fh)

    class A:
        skip, groups, min_acelp = 0, 10**9, 0.5
    for run in runs:
        t0 = time.time()
        s = SYN_RUNS[run]
        frames = {G['gid']: G['frames'] for G in load_groups('syn', str(SYN[s]), A)}
        J = load_joint(run, 64)
        null = J.get('x_null', np.zeros(len(J['gid']), int))
        out = {}
        for half in 'ab':
            with open(W/run/f'cands64-{half}.pkl', 'rb') as fh:
                Cs = pickle.load(fh)
            for C in Cs:
                i = int(np.flatnonzero((J['gid'] == C['gid']) & (J['role'] == C['role']))[0])
                if run != s and null[i] == 0:
                    continue                  # normally solved role of a null run: identical to the normal run
                sl = C['slots']
                if 'c0' in C:                 # random-mask null: the masked ciphertext
                    c0, c1 = np.asarray(C['c0']).astype(int), np.asarray(C['c1']).astype(int)
                else:
                    c0, c1 = frames[C['gid']][sl, 1].astype(int), frames[C['gid']][sl, 4].astype(int)
                k = len(C['top'])
                F = fast_cand_features(C['top'][:k], J['top_S'][i][:k], J['top_chain'][i][:k], C['real'][:k],
                                       C['ber'][:k], C['inv'][:k], sl, C['modes'], C['good'], c0, c1,
                                       m['static'], m['pair'], m['prior'])
                out[(int(C['gid']), int(C['role']))] = dict(i=i, F=F, top=np.asarray(C['top'][:k]), truth=int(C['truth']))
        with open(AD/f'feat-{run}.pkl', 'wb') as fh:
            pickle.dump(out, fh, protocol=4)
        print(run, len(out), f'{time.time() - t0:.0f}s', flush=True)



# ----------------------------------------------------------------------------------------------- statistics
def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k/n
    d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z*np.sqrt(p*(1 - p)/n + z*z/(4*n*n))/d
    return (max(0.0, c - h), min(1.0, c + h))


def prop(m, sel=None):
    m = np.asarray(m, bool)
    sel = np.ones(len(m), bool) if sel is None else np.asarray(sel, bool)
    k, n = int((m & sel).sum()), int(sel.sum())
    lo, hi = wilson(k, n)
    return dict(k=k, n=n, p=(k/n if n else None), lo=lo if n else None, hi=hi if n else None)


def mcnemar(a, b):
    """Exact two-sided McNemar test of paired booleans a (K=32) and b (K=64): fixed (a=0, b=1), lost, p."""
    from scipy.stats import binomtest
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    fx, ls = int((~a & b).sum()), int((a & ~b).sum())
    return dict(fixed=fx, lost=ls, p=float(binomtest(fx, fx + ls, 0.5).pvalue) if fx + ls else 1.0)


def gboot(keys, cols, fn, B=10000, seed=20261204):
    """Group bootstrap (resample whole groups with replacement). cols: (n_records, q) per-record columns, summed per
    group; fn maps an (R, q) array of column sums to R statistics. Returns (point, lo, hi) of the 95% interval."""
    keys = np.asarray(keys)
    cols = np.asarray(cols, float)
    ug, inv = np.unique(keys, return_inverse=True, axis=0) if keys.ndim > 1 else np.unique(keys, return_inverse=True)
    inv = inv.ravel()
    G = np.zeros((len(ug), cols.shape[1]))
    np.add.at(G, inv, cols)
    rng = np.random.default_rng(seed)
    est = []
    with np.errstate(invalid='ignore', divide='ignore'):
        for b0 in range(0, B, 1000):
            Cn = rng.multinomial(len(ug), np.full(len(ug), 1/len(ug)), size=min(1000, B - b0))
            est.append(fn(Cn @ G))
        est = np.concatenate(est)
        point = float(fn(G.sum(0)[None])[0])
    lo, hi = np.nanquantile(est, [0.025, 0.975])
    return dict(d=point, lo=float(lo), hi=float(hi))


def diff_prop(keys, a, b, sel=None):
    """Paired difference mean(b) - mean(a) over the selected records, group bootstrap interval."""
    sel = np.ones(len(a), bool) if sel is None else np.asarray(sel, bool)
    c = np.stack([np.asarray(a, float)*sel, np.asarray(b, float)*sel, sel.astype(float)], 1)
    return gboot(keys, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])


def diff_ratio(keys, na, da, nb, db):
    """Difference of ratios sum(nb)/sum(db) - sum(na)/sum(da), group bootstrap interval."""
    c = np.stack([np.asarray(x, float) for x in (na, da, nb, db)], 1)
    return gboot(keys, c, lambda S: S[:, 2]/S[:, 3] - S[:, 0]/S[:, 1])


def softmax_pick(F, w, top):
    s = F @ w
    p = np.exp(s - s.max())
    p /= p.sum()
    b = int(np.argmax(p))
    return int(top[b]), float(p[b])


def fmt_p(d):
    if d is None or d.get('n', 1) == 0 or d.get('p') is None:
        return 'n/a'
    return f"{d['k']}/{d['n']} = {d['p']:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]"


def fmt_d(d):
    return f"{d['d']:+.4f} [{d['lo']:+.4f}, {d['hi']:+.4f}]"


# ----------------------------------------------------------------------------------------------- band rule
BANDS = ((0.9, None), (0.8, 0.9), (0.7, 0.8), (0.6, 0.7), (0.5, 0.6), (0.0, 0.5))


def band_table(conf, hit):
    conf, hit = np.asarray(conf), np.asarray(hit, bool)
    rows = []
    for lo, hi in BANDS:
        m = (conf >= lo) & ((conf < hi) if hi is not None else True)
        rows.append(dict(lo=lo, hi=hi, n=int(m.sum()), correct=float(hit[m].mean()) if m.any() else None))
    return rows


def band_threshold(rows, floor=0.40):
    """The frozen band rule (live-v2/protocol.md): the lowest band edge above which every band is at least 0.40
    correct. Bands are scanned from the top; an empty band gives no evidence either way."""
    thr = 1.0 + 1e-9
    for r in rows:
        if r['n'] and r['correct'] < floor:
            break
        thr = r['lo']
    return thr


def accept_stats(ok, conf, thr):
    acc = np.asarray(conf) >= thr
    ok = np.asarray(ok, bool)
    return dict(accepted=prop(acc), correct_among_accepted=prop(ok, acc), correct_among_rejected=prop(ok, ~acc))


# ----------------------------------------------------------------------------------------------- DEV re-ranker folds
def cv_rows(rows, K):
    """rerank_k.py's per-role rows at chain K, from the stored 64-row features (rows past K dropped)."""
    out = []
    for r in rows:
        F = r['F'][:K]
        ok = np.isfinite(F).all(1)
        top = r['top'][:K]
        y = np.flatnonzero(top == r['truth'])
        out.append(dict(F=F[ok], top=top[ok], y=int(y[0]) if len(y) and ok[y[0]] else -1, truth=r['truth'],
                        v1=r[f'v1_{K}'], acc=r[f'acc_{K}'], gid=r['gid']))
    return out


def fit_w(rows):
    """rerank_k.py's fold fit with --signed --drop static: weights on the standardised scale and the scale."""
    import rerank_k as R
    from scipy.optimize import minimize
    tr = [r for r in rows if r['y'] >= 0]
    sd = R.standardise([r['F'] for r in tr])
    w = minimize(R.nll, np.zeros(len(R.FEATS)), args=([r['F']/sd for r in tr], [r['y'] for r in tr]), jac=True,
                 method='L-BFGS-B', bounds=R.bounds(True, ('static',))).x
    return w, sd


def apply_w(rows, w, sd):
    conf, hit, pick = [], [], []
    for r in rows:
        s = r['F']/sd @ w
        p = np.exp(s - s.max())
        p /= p.sum()
        b = int(np.argmax(s))
        conf.append(p.max())
        hit.append(r['top'][b] == r['truth'])
        pick.append(int(r['top'][b]))
    return np.array(conf), np.array(hit, bool), np.array(pick)


def cv_json_fold(te, w, sd):
    """The dict rerank_k.py writes for one test capture (same statements, same order)."""
    import rerank_k as R

    def top1(pick):
        return float(np.mean([r['top'][pick(r)] == r['truth'] for r in te]))
    D = dict(n=len(te), truth_in_top=float(np.mean([r['y'] >= 0 for r in te])),
             v1=float(np.mean([r['v1'] == r['truth'] for r in te])),
             chain=top1(lambda r: int(np.argmax(r['F'][:, 1]))),
             table=top1(lambda r: int(np.argmax(r['F'][:, 0]))),
             chain_05table=top1(lambda r: int(np.argmax(r['F'][:, 1] + 0.5*r['F'][:, 0]))),
             weights=dict(zip(R.FEATS, (w/sd).tolist())))
    for j, f in enumerate(R.FEATS[2:5], 2):
        D[f'only_{f}'] = top1(lambda r, j=j: int(np.argmax(r['F'][:, j])))
    D['learned'] = top1(lambda r: int(np.argmax(r['F']/sd @ w)))
    conf, hit, _ = apply_w(te, w, sd)
    D['per_role'] = dict(conf=conf.tolist(), hit=hit.astype(int).tolist())
    D['learned_conf_curve'] = {f'{q:.2f}': [float(np.mean(conf >= q)), float(hit[conf >= q].mean()) if (conf >= q).any() else None]
                               for q in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)}
    a1 = np.array([r['acc'] for r in te])
    v1hit = np.array([r['v1'] == r['truth'] for r in te])
    D['v1_accept'] = [float(a1.mean()), float(v1hit[a1].mean()) if a1.any() else None]
    D['learned_on_v1_accepted'] = float(hit[a1].mean()) if a1.any() else None
    D['learned_on_v1_rejected'] = float(hit[~a1].mean()) if (~a1).any() else None
    return D


def cv_json_pooled(res):
    pooled = {'n': 0}
    for cap in ('dev1246', 'dev0448'):
        R_ = res[cap]
        for k in ('v1', 'chain', 'table', 'chain_05table', 'learned', 'truth_in_top', 'only_prior', 'only_static', 'only_pair'):
            pooled[k] = pooled.get(k, 0.0) + R_[k]*R_['n']
        pooled['n'] += R_['n']
    return {k: (v/pooled['n'] if k != 'n' else v) for k, v in pooled.items()}


def dev_analysis(out, lines):
    """Two-fold cross-capture re-ranker comparison on the DEV proxy (item 3) and the DEV parts of items 1, 2, 4."""
    folds = {}
    for test in ('dev1246', 'dev0448'):
        with open(AD/f'cvfold-{test}.pkl', 'rb') as fh:
            folds[test] = pickle.load(fh)
    caps = ('dev1246', 'dev0448')
    V = {}
    jsonA = {}
    td = {}
    for test in caps:
        f = folds[test]
        train = f['train']
        trn, tst = f['rows'][('dev', train)], f['rows'][('dev', test)]
        tdr = f['rows'][('devtd', test)]
        r32tr, r64tr = cv_rows(trn, 32), cv_rows(trn, 64)
        r32te, r64te = cv_rows(tst, 32), cv_rows(tst, 64)
        w32, sd32 = fit_w(r32tr)
        w64, sd64 = fit_w(r64tr)
        jsonA[test] = cv_json_fold(r32te, w32, sd32)
        jsonA[test]['_rows'] = r32te
        for name, rows, (w, sd), K in (('A', r32te, (w32, sd32), 32), ('B', r64te, (w32, sd32), 64),
                                       ('C', r64te, (w64, sd64), 64)):
            conf, hit, pick = apply_w(rows, w, sd)
            V.setdefault(name, {})[test] = dict(conf=conf, hit=hit, pick=pick, w=(w/sd).tolist(), K=K,
                                                inlist=np.array([r['y'] >= 0 for r in rows]),
                                                v1hit=np.array([r['v1'] == r['truth'] for r in rows]),
                                                v1acc=np.array([r['acc'] for r in rows], bool),
                                                gid=np.array([r['gid'] for r in rows]))
            tdrows = cv_rows(tdr, K)
            c_td, h_td, _ = apply_w(tdrows, w, sd)
            assert not h_td.any()
            td.setdefault(name, {})[test] = dict(conf=c_td, v1acc=np.array([r['acc'] for r in tdrows], bool))
        V['_t_fit_s'] = V.get('_t_fit_s', []) + [f['t_fit']]
    # ---- reproduction check of rerank-cv-v3.json (variant A is the v3 recipe at K=32)
    rows_keep = {c: jsonA[c].pop('_rows') for c in caps}
    resA = {c: jsonA[c] for c in caps}
    resA['pooled'] = cv_json_pooled(resA)
    mine = json.loads(json.dumps(resA))
    ref = json.loads(CV_V3.read_text())
    mism = []
    for k in ref:
        for kk in ref[k]:
            if mine[k].get(kk) != ref[k][kk]:
                mism.append(f'{k}.{kk}')
    out['dev_cv_reproduces_rerank_cv_v3'] = dict(ok=not mism, mismatched_fields=mism)
    (AD/'cv-k32-v3recipe.json').write_text(json.dumps(resA, indent=1))
    lines.append('== Item 3: re-ranker folds on the DEV proxy (role 1, cross-capture, 490 roles)')
    lines.append(f"K=32 v3 recipe reproduces work/dec03-rerank/rerank-cv-v3.json field for field: {not mism}"
                 + (f' (mismatches: {mism})' if mism else ''))
    if mism:
        return None
    # ---- per-variant summaries
    keys_all = np.array([[0, g] for g in V['A']['dev1246']['gid']] + [[1, g] for g in V['A']['dev0448']['gid']])
    def pooled(name, field):
        return np.concatenate([V[name][c][field] for c in caps])
    names = dict(A='v3 recipe fitted at K=32, applied to K=32 lists',
                 B='K=32-fitted weights applied to K=64 lists',
                 C='refit on K=64 lists (signed, static dropped)')
    D = {}
    for name in 'ABC':
        conf, hit = pooled(name, 'conf'), pooled(name, 'hit')
        bt = band_table(conf, hit)
        thr = band_threshold(bt)
        acc_rej = hit[conf < thr]
        D[name] = dict(desc=names[name], K=V[name]['dev1246']['K'],
                       top1={c: prop(V[name][c]['hit']) for c in caps} | {'pooled': prop(hit)},
                       weights={c: dict(zip(('table', 'chain', 'prior', 'static', 'pair', 'nber', 'ninv'), V[name][c]['w'])) for c in caps},
                       bands=bt, band_rule_threshold=thr,
                       at_0p7=accept_stats(hit, conf, 0.7), at_thr=accept_stats(hit, conf, thr),
                       primary_policy=('solver_all_p_g' if (len(acc_rej) and acc_rej.mean() >= 0.5) else 'solver_p_g'),
                       truth_in_list=prop(pooled(name, 'inlist')),
                       natural_misses_accepted_0p7=prop(conf >= 0.7, ~pooled(name, 'inlist')),
                       natural_misses_accepted_thr=prop(conf >= thr, ~pooled(name, 'inlist')),
                       td_accepted_0p7={c: prop(td[name][c]['conf'] >= 0.7) for c in caps}
                       | {'pooled': prop(np.concatenate([td[name][c]['conf'] for c in caps]) >= 0.7)},
                       td_accepted_thr={c: prop(td[name][c]['conf'] >= thr) for c in caps}
                       | {'pooled': prop(np.concatenate([td[name][c]['conf'] for c in caps]) >= thr)},
                       td_conf_quantiles=[float(x) for x in np.quantile(np.concatenate([td[name][c]['conf'] for c in caps]), [0.1, 0.5, 0.9])])
    hitA, hitB, hitC = pooled('A', 'hit'), pooled('B', 'hit'), pooled('C', 'hit')
    cmp_ = {}
    for a_, b_, ha, hb in (('A', 'B', hitA, hitB), ('A', 'C', hitA, hitC), ('B', 'C', hitB, hitC)):
        cmp_[f'{b_}-{a_}'] = dict(diff=diff_prop(keys_all, ha, hb), mcnemar=mcnemar(ha, hb),
                                  per_cap={c: float(V[b_][c]['hit'].mean() - V[a_][c]['hit'].mean()) for c in caps})
    chosen = 'C' if not (D['C']['top1']['pooled']['p'] < D['B']['top1']['pooled']['p']) else 'B'
    out['dev_reranker'] = dict(variants=D, paired=cmp_, chosen=chosen,
                               decision_rule='refit (C) by default; keep the v3-recipe K=32 weights (B) only if the refit is worse in pooled cross-capture top-1',
                               t_fit_densities_s=V['_t_fit_s'])
    # td v1 rule on DEV for reference
    out['dev_reranker']['td_v1_rule'] = {c: prop(td['A'][c]['v1acc']) for c in caps}
    for name in 'ABC':
        d = D[name]
        lines.append(f"{name}: {d['desc']}")
        lines.append(f"   top-1 dev1246 {fmt_p(d['top1']['dev1246'])}  dev0448 {fmt_p(d['top1']['dev0448'])}  pooled {fmt_p(d['top1']['pooled'])}")
        lines.append('   weights (raw scale, fold tested on dev1246 / dev0448): ' + '; '.join(
            f"{c}: " + ', '.join(f'{k} {v:.4g}' for k, v in d['weights'][c].items()) for c in caps))
        lines.append('   bands (pooled): ' + '; '.join(f"{b['lo']}-{b['hi'] if b['hi'] else ''}: {b['n']} @ {b['correct']:.2f}" if b['n'] else f"{b['lo']}-: 0" for b in d['bands']))
        lines.append(f"   band-rule threshold {d['band_rule_threshold']}; primary policy by v2's rule: {d['primary_policy']}")
        for lab, st in (('0.7', d['at_0p7']), (f"{d['band_rule_threshold']}", d['at_thr'])):
            lines.append(f"   conf >= {lab}: accepted {fmt_p(st['accepted'])}; correct|acc {fmt_p(st['correct_among_accepted'])}; correct|rej {fmt_p(st['correct_among_rejected'])}")
        lines.append(f"   truth in list {fmt_p(d['truth_in_list'])}; natural misses accepted at 0.7 {fmt_p(d['natural_misses_accepted_0p7'])}, at thr {fmt_p(d['natural_misses_accepted_thr'])}")
        lines.append(f"   truth-deleted DEV (fold model, out of sample): accepted at 0.7 {fmt_p(d['td_accepted_0p7']['pooled'])}, at thr {fmt_p(d['td_accepted_thr']['pooled'])}"
                     f" (dev1246 {fmt_p(d['td_accepted_0p7']['dev1246'])} / dev0448 {fmt_p(d['td_accepted_0p7']['dev0448'])} at 0.7)")
    for k, c in cmp_.items():
        lines.append(f"   paired top-1 {k}: {fmt_d(c['diff'])}  fixed {c['mcnemar']['fixed']} lost {c['mcnemar']['lost']}  McNemar p {c['mcnemar']['p']:.3g}  per capture {c['per_cap']}")
    lines.append(f"   decision (stated before looking): chosen variant {chosen} ({names[chosen]})")
    return dict(V=V, td=td, D=D, chosen=chosen, keys=keys_all, folds=folds)


# ----------------------------------------------------------------------------------------------- synthetic sets
def key16(J, a='k0', b='k1'):
    return (J[a].astype(int) << 8) | J[b].astype(int)


def load_pair(run):
    """(J32, J64) of a run, aligned record for record."""
    J32, J64 = load_joint(run, 32), load_joint(run, 64)
    assert (J32['gid'] == J64['gid']).all() and (J32['role'] == J64['role']).all()
    return J32, J64


RANK_BINS = ((32, 64), (64, 128), (128, 256), (256, 1024), (1024, 65536))


def rank_dist(tr):
    return {f'{lo}-{hi - 1}' if hi < 65536 else f'>={lo}': int(((tr >= lo) & (tr < hi)).sum()) for lo, hi in RANK_BINS}


def diag_block(tr, ngt, nge, inl32=None):
    """Truth-in-top-K for K = 32, 64, 128, 256 from x_truth_rank, the rank distribution of the K=32 misses, ties."""
    n = len(tr)
    d = dict(n=n, **{f'top{K}': prop(tr < K) for K in (32, 64, 128, 256)})
    d['k32_miss_ranks'] = rank_dist(tr[tr >= 32])
    d['k64_miss_ranks'] = rank_dist(tr[tr >= 64])
    tie = (nge - ngt) > 1
    d['ties'] = dict(roles_with_tie_at_truth_score=int(tie.sum()),
                     tie_sizes=sorted(int(x) for x in (nge - ngt)[tie]),
                     tie_straddles_k32=int(((ngt < 32) & (nge > 32)).sum()),
                     tie_straddles_k64=int(((ngt < 64) & (nge > 64)).sum()))
    d['median_rank_of_k32_misses'] = float(np.median(tr[tr >= 32])) if (tr >= 32).any() else None
    if inl32 is not None:
        d['check_rank_lt32_equals_truth_in_top'] = bool(np.array_equal(tr < 32, inl32))
    return d


def fmt_diag(name, d):
    t = f"{name}: n {d['n']}  " + '  '.join(f"top-{K} {d[f'top{K}']['p']:.3f} ({d[f'top{K}']['k']})" for K in (32, 64, 128, 256))
    t += f"\n      K=32 misses by truth rank {d['k32_miss_ranks']}  (median {d['median_rank_of_k32_misses']})"
    t += f"\n      ties at the truth's S: {d['ties']['roles_with_tie_at_truth_score']} roles (sizes {d['ties']['tie_sizes'][:12]}), straddling K=32: {d['ties']['tie_straddles_k32']}, K=64: {d['ties']['tie_straddles_k64']}"
    return t


def syn_diagnosis(s, out, lines):
    J32, J64 = load_pair(s)
    t = key16(J64, 't0', 't1')
    gid, role = J64['gid'], J64['role']
    r2 = {int(g): (int(k) == int(tt)) for g, k, tt, r in zip(gid, key16(J64), t, role) if r == 2}
    r2_32 = {int(g): (int(k) == int(tt)) for g, k, tt, r in zip(J32['gid'], key16(J32), key16(J32, 't0', 't1'), J32['role']) if r == 2}
    res = {}
    for r in (2, 3):
        m = role == r
        tr, ngt, nge = J64['x_truth_rank'][m], J64['x_truth_ngt'][m], J64['x_truth_nge'][m]
        res[f'role{r}'] = diag_block(tr, ngt, nge)
        res[f'role{r}']['check_rank_lt64_equals_truth_in_top64'] = bool(np.array_equal(tr < 64, J64['truth_in_top'][m]))
    m3 = role == 3
    g3 = gid[m3]
    tr3, ngt3, nge3 = J64['x_truth_rank'][m3], J64['x_truth_ngt'][m3], J64['x_truth_nge'][m3]
    r2ok = np.array([r2.get(int(g), None) for g in g3])
    has = np.array([x is not None for x in r2ok])
    r2ok = np.array([bool(x) for x in r2ok])
    split = {}
    for lab, sel in (('role2_right', has & r2ok), ('role2_wrong', has & ~r2ok), ('no_role2_record', ~has)):
        if sel.any():
            split[lab] = diag_block(tr3[sel], ngt3[sel], nge3[sel])
    res['role3_split_by_role2_K64run'] = split
    miss = tr3 >= 32
    res['role3_k32_misses_where_role2_wrong'] = dict(misses=int(miss.sum()), with_role2_wrong=int((miss & has & ~r2ok).sum()),
                                                     with_role2_right=int((miss & has & r2ok).sum()))
    miss64 = tr3 >= 64
    res['role3_k64_misses_where_role2_wrong'] = dict(misses=int(miss64.sum()), with_role2_wrong=int((miss64 & has & ~r2ok).sum()),
                                                     with_role2_right=int((miss64 & has & r2ok).sum()))
    # the K=32 track (exact K=32 run): role-3 truth in top-32 split by the K=32 run's own role-2 correctness
    m3e = J32['role'] == 3
    r2ok32 = np.array([r2_32.get(int(g), False) for g in J32['gid'][m3e]])
    has32 = np.array([int(g) in r2_32 for g in J32['gid'][m3e]])
    inl = J32['truth_in_top'][m3e].astype(bool)
    res['role3_K32track_truth_in_top32'] = {lab: prop(inl, sel) for lab, sel in
                                           (('role2_right', has32 & r2ok32), ('role2_wrong', has32 & ~r2ok32))}
    res['role3_K32track_misses'] = dict(misses=int((~inl).sum()), with_role2_wrong=int((~inl & has32 & ~r2ok32).sum()))
    out.setdefault('diagnosis', {})[s] = res
    lines.append(f'-- {s} (K=64 run; x_truth_rank is the position in argsort(-S) over all 65,536 keys)')
    lines.append('   ' + fmt_diag('role 2', res['role2']))
    lines.append('   ' + fmt_diag('role 3', res['role3']))
    for lab, d in split.items():
        lines.append('   ' + fmt_diag(f'role 3 | {lab} (K=64 run)', d))
    a_ = res['role3_k32_misses_where_role2_wrong']
    b_ = res['role3_k64_misses_where_role2_wrong']
    lines.append(f"   role-3 K=32 list misses: {a_['misses']}, of which role 2 wrong {a_['with_role2_wrong']}, right {a_['with_role2_right']};"
                 f" K=64 list misses: {b_['misses']}, role 2 wrong {b_['with_role2_wrong']}")
    k = res['role3_K32track_truth_in_top32']
    lines.append(f"   K=32 track: role-3 truth in top-32 | role 2 right {fmt_p(k['role2_right'])}; | role 2 wrong {fmt_p(k['role2_wrong'])}")
    return res


def syn_paired(s, out, lines, thrB, refit=None):
    """Item 2 for one synthetic set: K=32 (frozen v3) against K=64 (v3 weights; and the refit if given)."""
    J32, J64 = load_pair(s)
    t = key16(J64, 't0', 't1')
    ok32, ok64 = key16(J32) == t, key16(J64) == t
    v1_32, v1_64 = key16(J32, 'v1_k0', 'v1_k1') == t, key16(J64, 'v1_k0', 'v1_k1') == t
    in32, in64 = J32['truth_in_top'].astype(bool), J64['truth_in_top'].astype(bool)
    c32, c64 = J32['conf'], J64['conf']
    res = {}
    for r, lab in ((2, 'role2'), (3, 'role3'), (None, 'pooled23')):
        m = np.ones(len(t), bool) if r is None else (J64['role'] == r)
        keys = J64['gid'][m]
        d = dict(n=int(m.sum()))
        d['recall'] = dict(k32=prop(in32[m]), k64=prop(in64[m]), diff=diff_prop(keys, in32[m], in64[m]))
        d['top1_v1'] = dict(k32=prop(v1_32[m]), k64=prop(v1_64[m]), diff=diff_prop(keys, v1_32[m], v1_64[m]),
                            mcnemar=mcnemar(v1_32[m], v1_64[m]))
        d['top1_v3'] = dict(k32=prop(ok32[m]), k64=prop(ok64[m]), diff=diff_prop(keys, ok32[m], ok64[m]),
                            mcnemar=mcnemar(ok32[m], ok64[m]))
        for tlab, th64 in (('thr0p7', 0.7), ('thrB', thrB)):
            a32, a64 = c32[m] >= 0.7, c64[m] >= th64
            d[f'accept_{tlab}'] = dict(
                thr_k32=0.7, thr_k64=th64,
                accepted=dict(k32=prop(a32), k64=prop(a64), diff=diff_prop(keys, a32, a64)),
                correct_among_accepted=dict(k32=prop(ok32[m], a32), k64=prop(ok64[m], a64),
                                            diff=diff_ratio(keys, ok32[m] & a32, a32, ok64[m] & a64, a64)),
                correct_among_rejected=dict(k32=prop(ok32[m], ~a32), k64=prop(ok64[m], ~a64)),
                wrong_accepted=dict(k32=prop(~ok32[m] & a32), k64=prop(~ok64[m] & a64),
                                    diff=diff_prop(keys, ~ok32[m] & a32, ~ok64[m] & a64)))
        if refit is not None:
            okR, cR = refit['ok'][m], refit['conf'][m]
            thrC = refit['thr']
            aR, a32 = cR >= thrC, c32[m] >= 0.7
            d['refit_k64'] = dict(
                thr=thrC, top1=prop(okR), diff_vs_k32_v3=diff_prop(keys, ok32[m], okR), mcnemar_vs_k32_v3=mcnemar(ok32[m], okR),
                diff_vs_k64_v3=diff_prop(keys, ok64[m], okR), mcnemar_vs_k64_v3=mcnemar(ok64[m], okR),
                accepted=prop(aR), accepted_diff_vs_k32=diff_prop(keys, a32, aR),
                correct_among_accepted=prop(okR, aR),
                correct_among_accepted_diff_vs_k32=diff_ratio(keys, ok32[m] & a32, a32, okR & aR, aR),
                correct_among_rejected=prop(okR, ~aR),
                accepted_0p7=prop(cR >= 0.7), correct_among_accepted_0p7=prop(okR, cR >= 0.7),
                approx_roles=int(refit['approx'][m].sum()))
        res[lab] = d
    out.setdefault('paired', {})[s] = res
    lines.append(f'-- {s}: K=32 (frozen v3, exact K=32 run) vs K=64 (v3 weights in the K=64 search)')
    for lab in ('role2', 'role3', 'pooled23'):
        d = res[lab]
        lines.append(f"   {lab} n {d['n']}")
        lines.append(f"      truth in list   {d['recall']['k32']['p']:.3f} -> {d['recall']['k64']['p']:.3f}   diff {fmt_d(d['recall']['diff'])}")
        for mk, nm in (('top1_v1', 'top-1 v1 pick'), ('top1_v3', 'top-1 v3 rerank')):
            x = d[mk]
            lines.append(f"      {nm:<15} {x['k32']['p']:.3f} -> {x['k64']['p']:.3f}   diff {fmt_d(x['diff'])}  fixed {x['mcnemar']['fixed']} lost {x['mcnemar']['lost']}  McNemar p {x['mcnemar']['p']:.3g}")
        for tlab in (('thr0p7', 'thrB') if thrB != 0.7 else ('thr0p7',)):
            x = d[f'accept_{tlab}']
            lines.append(f"      accept (K=32 at 0.7, K=64 at {x['thr_k64']}): accepted {x['accepted']['k32']['p']:.3f} -> {x['accepted']['k64']['p']:.3f} ({fmt_d(x['accepted']['diff'])});"
                         f" correct|acc {x['correct_among_accepted']['k32']['p']:.3f} -> {x['correct_among_accepted']['k64']['p']:.3f} ({fmt_d(x['correct_among_accepted']['diff'])});"
                         f" correct|rej {x['correct_among_rejected']['k32']['p'] if x['correct_among_rejected']['k32']['n'] else float('nan'):.3f} ({x['correct_among_rejected']['k32']['n']}) -> "
                         f"{x['correct_among_rejected']['k64']['p'] if x['correct_among_rejected']['k64']['n'] else float('nan'):.3f} ({x['correct_among_rejected']['k64']['n']})")
        if 'refit_k64' in d:
            x = d['refit_k64']
            lines.append(f"      refit K=64: top-1 {fmt_p(x['top1'])}  vs K=32 v3 {fmt_d(x['diff_vs_k32_v3'])} (fixed {x['mcnemar_vs_k32_v3']['fixed']} lost {x['mcnemar_vs_k32_v3']['lost']}, p {x['mcnemar_vs_k32_v3']['p']:.3g})"
                         f"  vs K=64 v3 {fmt_d(x['diff_vs_k64_v3'])} (fixed {x['mcnemar_vs_k64_v3']['fixed']} lost {x['mcnemar_vs_k64_v3']['lost']})")
            lines.append(f"         at its threshold {x['thr']}: accepted {fmt_p(x['accepted'])} (vs K=32 {fmt_d(x['accepted_diff_vs_k32'])}); correct|acc {fmt_p(x['correct_among_accepted'])} (vs K=32 {fmt_d(x['correct_among_accepted_diff_vs_k32'])}); correct|rej {fmt_p(x['correct_among_rejected'])}")
            lines.append(f"         at 0.7: accepted {fmt_p(x['accepted_0p7'])}; correct|acc {fmt_p(x['correct_among_accepted_0p7'])};  role-3 records not exact (role-2 refit pick differs, no fixup): {x['approx_roles']}")
    return dict(J32=J32, J64=J64, ok32=ok32, ok64=ok64, t=t)


# ----------------------------------------------------------------------------------------------- refit on synthetic
def densities_equal(a, b):
    def gm(x, y):
        return all(np.array_equal(getattr(x, f), getattr(y, f)) for f in ('weights_', 'means_', 'covariances_', 'precisions_cholesky_'))
    ok = gm(a['static'], b['static']) and set(a['pair']) == set(b['pair']) and all(gm(a['pair'][L], b['pair'][L]) for L in a['pair'])
    return bool(ok and set(a['prior']) == set(b['prior']) and all(np.array_equal(a['prior'][f], b['prior'][f]) for f in a['prior']))


def load_feat(run):
    with open(AD/f'feat-{run}.pkl', 'rb') as fh:
        return pickle.load(fh)


def refit_apply(run, J64, w_v3, w_rf, role2_pick=None):
    """Offline re-ranking of a run's saved K=64 candidates: the v3 check (F @ w_v3 against the in-run utilities) and
    the refit's pick and confidence per record (NaN / -1 where the record has no features: normally solved roles of a
    null run). role2_pick: {gid: refit role-2 key16} of the integrated refit (for the role-3 dependence)."""
    feat = load_feat(run)
    n = len(J64['gid'])
    pick, conf = np.full(n, -1), np.full(n, np.nan)
    have = np.zeros(n, bool)
    maxdiff, pick_eq, conf_diff = 0.0, 0, 0.0
    k64 = key16(J64)
    for (g, r), e in feat.items():
        i = e['i']
        F, top = e['F'], e['top']
        u = F @ w_v3
        ref = J64['x_top_util'][i][:len(top)]
        maxdiff = max(maxdiff, float(np.nanmax(np.abs(u - ref))))
        pv, cv = softmax_pick(F, w_v3, top)
        pick_eq += int(pv == k64[i])
        conf_diff = max(conf_diff, abs(cv - float(J64['conf'][i])))
        pick[i], conf[i] = softmax_pick(F, w_rf, top)
        have[i] = True
    r2 = {int(J64['gid'][i]): int(pick[i]) for i in range(n) if J64['role'][i] == 2 and have[i]}
    if role2_pick is None:
        role2_pick = r2
    approx = np.zeros(n, bool)
    inrun2 = {int(J64['gid'][i]): int(k64[i]) for i in range(n) if J64['role'][i] == 2}
    for i in range(n):
        if J64['role'][i] == 3 and have[i]:
            g = int(J64['gid'][i])
            if g in role2_pick and g in inrun2 and role2_pick[g] != inrun2[g]:
                approx[i] = True
    t16 = key16(J64, 't0', 't1')
    dif = have & (pick != k64)
    return dict(pick=pick, conf=conf, have=have, approx=approx, role2_pick=role2_pick,
                v3check=dict(roles=int(have.sum()), max_abs_util_diff=maxdiff, picks_equal=pick_eq,
                             max_abs_conf_diff=conf_diff),
                vs_v3_k64=dict(picks_differ=int(dif.sum()), differ_role2=int((dif & (J64['role'] == 2)).sum()),
                               differ_role3=int((dif & (J64['role'] == 3)).sum()),
                               differ_with_either_correct=int((dif & ((pick == t16) | (k64 == t16))).sum()),
                               accept_flips_0p7=int((have & ((conf >= 0.7) != (J64['conf'] >= 0.7))).sum())))


def apply_fixups(run, J64, R):
    """Replace role-3 records whose refit role-2 pick differs from the in-run one by a one-group integrated refit run
    (work/v4-k64/analyse/fixup/<run>-g<gid>.npz, lsf_joint_k.py --rerank REFIT --chain-k 64, same null options)."""
    n_fixed, n_r2_mismatch = 0, 0
    for i in np.flatnonzero(R['approx']):
        g = int(J64['gid'][i])
        f = AD/'fixup'/f'{run}-g{g}.npz'
        if not f.exists():
            continue
        z = np.load(f)
        j2 = np.flatnonzero(z['role'] == 2)
        j3 = np.flatnonzero(z['role'] == 3)
        if len(j2) and int(key16(z)[j2[0]]) != R['role2_pick'].get(g):
            n_r2_mismatch += 1
        if len(j3):
            R['pick'][i] = int(key16(z)[j3[0]])
            R['conf'][i] = float(z['conf'][j3[0]])
            R['approx'][i] = False
            n_fixed += 1
    R['fixups'] = dict(applied=n_fixed, role2_mismatch=n_r2_mismatch, remaining_approx=int(R['approx'].sum()))
    return R


# ----------------------------------------------------------------------------------------------- nulls
NULL_RUNS = (('vb05-td3', 3, 'td', 'vb05'), ('vb05-td2', 2, 'td', 'vb05'), ('am02-td3', 3, 'td', 'am02'),
             ('am02-td2', 2, 'td', 'am02'), ('vb05-rm3', 3, 'rm', 'vb05'), ('vb05-rm2', 2, 'rm', 'vb05'))


def v1_rule_v1pick(J):
    n = len(J['gid'])
    out = np.zeros(n, bool)
    for i in range(n):
        k0, k1 = int(J['v1_k0'][i]), int(J['v1_k1'][i])
        hit = np.flatnonzero(J['top_keys'][i] == ((k0 << 8) | k1))
        s_ = J['top_S'][i][hit[0]] if len(hit) else J['smax'][i]
        out[i] = s_ > J['null_max'][i] and all(J['ev'][i] == [k0, k1]) and all(J['od'][i] == [k0, k1])
    return out


def null_section(out, lines, thrB, thrC, refits, chosen):
    res = {}
    lines.append('== Item 4: nulls (every accepted role under a null is wrong; acceptance = false-accept rate)')
    for run, r, kind, s in NULL_RUNS:
        J32, J64 = load_pair(run)
        m = (J64['role'] == r) & (J64['x_null'] != 0)
        keys = J64['gid'][m]
        t = key16(J64, 't0', 't1')
        assert not (key16(J32)[m] == t[m]).any() or kind == 'rm'
        a32, a64, a64B = J32['conf'][m] >= 0.7, J64['conf'][m] >= 0.7, J64['conf'][m] >= thrB
        v32, v64 = v1_rule_v1pick(J32)[m], v1_rule_v1pick(J64)[m]
        d = dict(kind=kind, role=r, n=int(m.sum()),
                 k32_v3_0p7=prop(a32), k64_v3_0p7=prop(a64), diff_k64_v3_0p7=diff_prop(keys, a32, a64),
                 k64_v3_thrB=prop(a64B), diff_k64_v3_thrB=diff_prop(keys, a32, a64B),
                 v1rule_k32=prop(v32), v1rule_k64=prop(v64),
                 conf_q_k32=[float(x) for x in np.quantile(J32['conf'][m], [0.1, 0.5, 0.9])],
                 conf_q_k64=[float(x) for x in np.quantile(J64['conf'][m], [0.1, 0.5, 0.9])])
        if kind == 'rm':
            d['note'] = 'pick equal to the (meaningless) original key: ' + str(int((key16(J64)[m] == t[m]).sum()))
        R = refits.get(run)
        if R is not None:
            cR = R['conf'][m]
            assert np.isfinite(cR).all()
            aC = cR >= thrC
            d.update(k64_refit_thrC=prop(aC), diff_k64_refit_thrC=diff_prop(keys, a32, aC),
                     k64_refit_0p7=prop(cR >= 0.7), refit_approx_roles=int(R['approx'][m].sum()),
                     conf_q_refit=[float(x) for x in np.quantile(cR, [0.1, 0.5, 0.9])])
        res[run] = d
        lines.append(f"-- {run} (role {r}, {kind}, n {d['n']})")
        lines.append(f"   v3 at 0.7: K=32 {fmt_p(d['k32_v3_0p7'])}  K=64 {fmt_p(d['k64_v3_0p7'])}  paired diff {fmt_d(d['diff_k64_v3_0p7'])}")
        lines.append(f"   v3 weights at K=64, threshold {thrB}: {fmt_p(d['k64_v3_thrB'])}  vs K=32 v3 at 0.7 {fmt_d(d['diff_k64_v3_thrB'])}")
        if R is not None:
            lines.append(f"   refit at K=64, threshold {thrC}: {fmt_p(d['k64_refit_thrC'])}  vs K=32 v3 at 0.7 {fmt_d(d['diff_k64_refit_thrC'])};  at 0.7 {fmt_p(d['k64_refit_0p7'])};  approx roles {d['refit_approx_roles']}")
        lines.append(f"   v1 rule (v1 pick): K=32 {fmt_p(d['v1rule_k32'])}  K=64 {fmt_p(d['v1rule_k64'])};  conf 10/50/90% K=32 {np.round(d['conf_q_k32'], 3).tolist()} K=64 {np.round(d['conf_q_k64'], 3).tolist()}")
    out['nulls'] = res
    return res


def natural_misses(out, lines, sets, thrB, thrC, refits):
    res = {}
    for s in sets:
        J32, J64 = load_pair(s)
        for r in (2, 3):
            m = J64['role'] == r
            o32 = m & ~J32['truth_in_top'].astype(bool)
            o64 = m & ~J64['truth_in_top'].astype(bool)
            d = dict(k32_n=int(o32.sum()), k64_n=int(o64.sum()),
                     k32_v3_0p7=prop(J32['conf'] >= 0.7, o32), k64_v3_0p7=prop(J64['conf'] >= 0.7, o64),
                     k64_v3_thrB=prop(J64['conf'] >= thrB, o64))
            R = refits.get(s)
            if R is not None:
                d['k64_refit_thrC'] = prop(R['conf'] >= thrC, o64)
            res[f'{s}-role{r}'] = d
            lines.append(f"   natural misses {s} role {r}: accepted K=32 v3@0.7 {fmt_p(d['k32_v3_0p7'])}; K=64 v3@0.7 {fmt_p(d['k64_v3_0p7'])};"
                         f" v3@{thrB} {fmt_p(d['k64_v3_thrB'])}" + (f"; refit@{thrC} {fmt_p(d['k64_refit_thrC'])}" if 'k64_refit_thrC' in d else ''))
    out['natural_misses'] = res
    return res


# ----------------------------------------------------------------------------------------------- DEV items 1 and 2
def dev_diagnosis(out, lines):
    res = {}
    allr = []
    for cap in ('dev1246', 'dev0448'):
        z = np.load(W/'dev64'/f'joint-{cap}-r1.npz')
        z32 = np.load(W/'dev32'/f'joint-{cap}-r1.npz')
        res[cap] = diag_block(z['x_truth_rank'], z['x_truth_ngt'], z['x_truth_nge'], z32['truth_in_top'].astype(bool))
        allr.append((z['x_truth_rank'], z['x_truth_ngt'], z['x_truth_nge']))
    res['pooled'] = diag_block(*[np.concatenate([a[i] for a in allr]) for i in range(3)])
    out.setdefault('diagnosis', {})['dev_role1'] = res
    lines.append('-- DEV proxy role 1 (no role-2 dependence: role 1 is the only pseudo-hidden role)')
    for k, d in res.items():
        lines.append('   ' + fmt_diag(k, d))
    return res


def dev_paired(out, lines, dev):
    V, D = dev['V'], dev['D']
    caps = ('dev1246', 'dev0448')
    thrB, thrC = D['B']['band_rule_threshold'], D['C']['band_rule_threshold']
    res = {}
    for lab, sel in (('dev1246', ('dev1246',)), ('dev0448', ('dev0448',)), ('pooled', caps)):
        def cat(name, f):
            return np.concatenate([V[name][c][f] for c in sel])
        keys = np.concatenate([np.stack([np.full(len(V['A'][c]['gid']), i), V['A'][c]['gid']], 1) for i, c in enumerate(caps) if c in sel])
        hA, hB, hC = cat('A', 'hit'), cat('B', 'hit'), cat('C', 'hit')
        cA, cB, cC = cat('A', 'conf'), cat('B', 'conf'), cat('C', 'conf')
        iA, iB = cat('A', 'inlist'), cat('B', 'inlist')
        v1A, v1B = cat('A', 'v1hit'), cat('B', 'v1hit')
        vaA, vaB = cat('A', 'v1acc'), cat('B', 'v1acc')
        d = dict(n=len(hA),
                 recall=dict(k32=prop(iA), k64=prop(iB), diff=diff_prop(keys, iA, iB)),
                 top1_v1=dict(k32=prop(v1A), k64=prop(v1B), diff=diff_prop(keys, v1A, v1B), mcnemar=mcnemar(v1A, v1B)),
                 v1_rule_accept=dict(k32=prop(vaA), k64=prop(vaB), correct_k32=prop(v1A, vaA), correct_k64=prop(v1B, vaB)))
        for nm, h, c, th in (('B', hB, cB, thrB), ('C', hC, cC, thrC)):
            aA, a7, aT = cA >= 0.7, c >= 0.7, c >= th
            d[f'rerank_{nm}'] = dict(
                top1_k32=prop(hA), top1_k64=prop(h), diff=diff_prop(keys, hA, h), mcnemar=mcnemar(hA, h),
                accepted_k32_0p7=prop(aA), accepted_k64_0p7=prop(a7), accepted_k64_thr=prop(aT), thr=th,
                correct_acc_k32_0p7=prop(hA, aA), correct_acc_k64_0p7=prop(h, a7), correct_acc_k64_thr=prop(h, aT),
                correct_acc_diff_thr=diff_ratio(keys, hA & aA, aA, h & aT, aT),
                correct_rej_k32_0p7=prop(hA, ~aA), correct_rej_k64_thr=prop(h, ~aT),
                accepted_diff_thr=diff_prop(keys, aA, aT))
        res[lab] = d
    out.setdefault('paired', {})['dev_role1'] = res
    lines.append('-- DEV proxy role 1, cross-capture (K=32: v3 recipe A; K=64: B = K=32 weights, C = refit)')
    for lab, d in res.items():
        lines.append(f"   {lab} n {d['n']}: truth in list {d['recall']['k32']['p']:.3f} -> {d['recall']['k64']['p']:.3f} ({fmt_d(d['recall']['diff'])});"
                     f" v1 top-1 {d['top1_v1']['k32']['p']:.3f} -> {d['top1_v1']['k64']['p']:.3f} ({fmt_d(d['top1_v1']['diff'])}, fixed {d['top1_v1']['mcnemar']['fixed']} lost {d['top1_v1']['mcnemar']['lost']});"
                     f" v1 rule accepted {d['v1_rule_accept']['k32']['p']:.3f} -> {d['v1_rule_accept']['k64']['p']:.3f}")
        for nm in 'BC':
            x = d[f'rerank_{nm}']
            lines.append(f"      re-ranker {nm}: top-1 {x['top1_k32']['p']:.3f} -> {x['top1_k64']['p']:.3f} ({fmt_d(x['diff'])}, fixed {x['mcnemar']['fixed']} lost {x['mcnemar']['lost']}, McNemar p {x['mcnemar']['p']:.3g})")
            lines.append(f"         accepted K=32@0.7 {x['accepted_k32_0p7']['p']:.3f}, K=64@0.7 {x['accepted_k64_0p7']['p']:.3f}, K=64@{x['thr']} {x['accepted_k64_thr']['p']:.3f};"
                         f" correct|acc {x['correct_acc_k32_0p7']['p']:.3f} / {x['correct_acc_k64_0p7']['p']:.3f} / {x['correct_acc_k64_thr']['p']:.3f} (diff at thr {fmt_d(x['correct_acc_diff_thr'])});"
                         f" correct|rej K=32 {fmt_p(x['correct_rej_k32_0p7'])}, K=64@thr {fmt_p(x['correct_rej_k64_thr'])}")
    return res


# ----------------------------------------------------------------------------------------------- listener inputs
FROZEN_FIELDS = ('gid', 'role', 'k0', 'k1', 't0', 't1', 'nframes', 'smax', 'null_max', 'null_q95', 'flips', 'j0_marg_best',
                 'j0_marg_margin', 'ev', 'od', 'truth_score', 'table_best', 'chain_margin', 'truth_in_top', 'top_keys',
                 'top_S', 'top_chain', 'conf', 'v1_k0', 'v1_k1')


def cmd_listen_prep():
    """joint.npz files for syn_listen.py, in the format run_heldout_v2.sh builds (halves concatenated, a then b; the
    frozen fields only): K=32 (the exact K=32 run), K=64 with v3 weights, and K=64 re-ranked by the refit (offline
    picks on the saved candidates, role-3 records replaced by fixups where the refit's role-2 pick differs)."""
    with open(V3, 'rb') as fh:
        v3 = pickle.load(fh)
    rf = None
    if REFIT.exists():
        with open(REFIT, 'rb') as fh:
            rf = pickle.load(fh)
    L = AD/'listen'
    L.mkdir(parents=True, exist_ok=True)
    info = {}
    for s in ('vb05', 'am02'):
        for k in (32, 64):
            a, b = np.load(W/s/f'joint{k}-a.npz'), np.load(W/s/f'joint{k}-b.npz')
            J = {f: np.concatenate([a[f], b[f]]) for f in FROZEN_FIELDS}
            M = np.load(W/s/f'joint{k}.npz')
            assert all(np.array_equal(J[f], M[f]) for f in FROZEN_FIELDS)
            np.savez_compressed(L/f'{s}-k{k}-v3.npz', **J)
            info[f'{s}-k{k}-v3'] = sha(L/f'{s}-k{k}-v3.npz')
        if rf is not None and (AD/f'feat-{s}.pkl').exists():
            J64 = load_joint(s, 64)
            R = apply_fixups(s, J64, refit_apply(s, J64, v3['w'], rf['w']))
            J = {f: J64[f].copy() for f in FROZEN_FIELDS}
            J['v1_k0'], J['v1_k1'] = J64['v1_k0'].copy(), J64['v1_k1'].copy()
            assert R['have'].all()
            J['k0'], J['k1'] = (R['pick'] >> 8).astype(J64['k0'].dtype), (R['pick'] & 255).astype(J64['k1'].dtype)
            J['conf'] = R['conf']
            np.savez_compressed(L/f'{s}-k64-refit.npz', **J)
            info[f'{s}-k64-refit'] = dict(sha256=sha(L/f'{s}-k64-refit.npz'), fixups=R['fixups'])
    (L/'listen-prep.json').write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


def cmd_fixup_list():
    """Groups whose refit role-2 pick differs from the in-run (v3, K=64) role-2 pick, per run with a role 3 under the
    refit: the one-group integrated runs needed for exact role-3 refit records."""
    with open(V3, 'rb') as fh:
        v3 = pickle.load(fh)
    with open(REFIT, 'rb') as fh:
        rf = pickle.load(fh)
    res = {}
    for s in ('vb05', 'am02'):
        J64 = load_joint(s, 64)
        R = refit_apply(s, J64, v3['w'], rf['w'])
        res[s] = sorted({int(J64['gid'][i]) for i in np.flatnonzero(R['approx'])})
        for run in (f'{s}-td3', f'{s}-rm3'):
            if (AD/f'feat-{run}.pkl').exists():
                Jn = load_joint(run, 64)
                Rn = refit_apply(run, Jn, v3['w'], rf['w'], role2_pick=R['role2_pick'])
                res[run] = sorted({int(Jn['gid'][i]) for i in np.flatnonzero(Rn['approx'])})
    print(json.dumps(res))
    (AD/'fixup-list.json').write_text(json.dumps(res, indent=1))


# ----------------------------------------------------------------------------------------------- per-segment eSTOI
def seg_estoi(x, y, fs):
    """pystoi 0.4.1 stoi(x, y, fs, extended=True), returning the per-segment intermediate values d_m (their mean is
    the eSTOI) and, for each segment, the 10 kHz sample index of its centre frame in the original signal."""
    from pystoi import utils
    from pystoi.stoi import FS, N_FRAME, NFFT, OBM, N, DYN_RANGE
    if fs != FS:
        x = utils.resample_oct(x, FS, fs)
        y = utils.resample_oct(y, FS, fs)
    w = np.hanning(N_FRAME + 2)[1:-1]
    hop = int(N_FRAME/2)
    starts = np.arange(0, len(x) - N_FRAME, hop)
    xf = np.array([w*x[i:i + N_FRAME] for i in starts])
    yf = np.array([w*y[i:i + N_FRAME] for i in starts])
    e = 20*np.log10(np.linalg.norm(xf, axis=1) + utils.EPS)
    mask = (np.max(e) - DYN_RANGE - e) < 0
    xs, ys = utils._overlap_and_add(xf[mask], hop), utils._overlap_and_add(yf[mask], hop)
    kept = starts[mask]
    xsp = utils.stft(xs, N_FRAME, NFFT, overlap=2).transpose()
    ysp = utils.stft(ys, N_FRAME, NFFT, overlap=2).transpose()
    xt = np.sqrt(np.matmul(OBM, np.square(np.abs(xsp))))
    yt = np.sqrt(np.matmul(OBM, np.square(np.abs(ysp))))
    xseg = np.array([xt[:, m - N:m] for m in range(N, xt.shape[1] + 1)])
    yseg = np.array([yt[:, m - N:m] for m in range(N, xt.shape[1] + 1)])
    xn, yn = utils.row_col_normalize(xseg), utils.row_col_normalize(yseg)
    d = np.sum(xn*yn/N, axis=(1, 2))
    centre = np.array([kept[min(m - N//2, len(kept) - 1)] for m in range(N, xt.shape[1] + 1)])
    return d, centre


def cmd_segstoi(d, syn, joint):
    """Per-segment eSTOI of every policy WAV in a syn_listen.py output dir (venv311: pystoi), checked against the
    dir's scores.json; segments mapped to groups (1.2 s = 12,000 samples at 10 kHz). The reference span is the one
    syn_listen.py scores: groups 0 .. max gid of the joint file, cut to the decoded length."""
    import wave
    d = Path(d)
    z = np.load(syn)
    G = min(int(np.load(joint)['gid'].max()) + 1, len(z['plain']))
    ref = z['pcm'][:G*60*640].astype(float)
    sc = json.loads((d/'scores.json').read_text())
    pols = [p for p in sc if p not in ('accept_rate', 'band_env_err_dB')]
    segs, chk, grp = {}, {}, None
    for p in pols:
        with wave.open(str(d/f'{p}.wav')) as wf:
            dec = np.frombuffer(wf.readframes(wf.getnframes()), '<i2').astype(float)
        m = min(len(dec), len(ref))
        dd, cen = seg_estoi(ref[:m], dec[:m], 32000)
        g = (cen // 12000).astype(int)
        if grp is None:
            grp = g
        assert np.array_equal(grp, g)
        segs[p] = dd
        chk[p] = dict(mean=float(dd.mean()), score=float(sc[p]), diff=float(dd.mean() - sc[p]), segments=len(dd))
        print(p, chk[p], flush=True)
    np.savez_compressed(d/'segments.npz', group=grp, **segs)
    (d/'segments-check.json').write_text(json.dumps(chk, indent=1))




# ----------------------------------------------------------------------------------------------- eSTOI
POLICIES = ('base', 'solver_p_g', 'solver_all_p_g', 'shuffled_all_p_g', 'exact')


def estoi_section(out, lines, chosen_tag, block=10):
    L = AD/'listen'
    ref = json.loads((ROOT/'examples/dec03/live-v3/scores-heldout-vb05.json').read_text())
    res = {}
    lines.append(f'== Item 5: eSTOI (frozen syn_listen.py; group-block bootstrap, blocks of {block} groups = 12 s)')
    for s in ('vb05', 'am02'):
        runs = {}
        for tag in ('k32-v3', 'k64-v3', chosen_tag):
            dd = L/f'{s}-{tag}'
            if (dd/'scores.json').exists() and (dd/'segments.npz').exists():
                z = np.load(dd/'segments.npz')
                runs[tag] = (json.loads((dd/'scores.json').read_text()), {k: z[k] for k in z.files})
        if 'k32-v3' not in runs:
            continue
        r_ = dict(scores={t: {p: runs[t][0].get(p) for p in POLICIES} | {'accept_rate': runs[t][0].get('accept_rate')} for t in runs})
        chk = json.loads((L/f'{s}-k32-v3'/'segments-check.json').read_text())
        r_['segment_mean_minus_score_max_abs'] = max(abs(v['diff']) for v in chk.values())
        if s == 'vb05':
            r_['k32_reproduces_live_v3'] = {p: dict(here=runs['k32-v3'][0][p], frozen=ref[p], equal=runs['k32-v3'][0][p] == ref[p]) for p in POLICIES}
        g0 = runs['k32-v3'][1]['group']
        diffs = {}
        for t in runs:
            if t == 'k32-v3':
                continue
            assert np.array_equal(runs[t][1]['group'], g0)
            diffs[t] = {}
            for p in POLICIES:
                a_, b_ = runs['k32-v3'][1][p], runs[t][1][p]
                c = np.stack([a_, b_, np.ones(len(a_))], 1)
                diffs[t][p] = gboot(g0 // block, c, lambda S: (S[:, 1] - S[:, 0])/S[:, 2])
        r_['diff_vs_k32'] = diffs
        res[s] = r_
        lines.append(f'-- {s}')
        lines.append('   policy            ' + '  '.join(f'{t:>14}' for t in runs))
        for p in POLICIES:
            lines.append(f'   {p:<17} ' + '  '.join(f'{runs[t][0][p]:>14.4f}' for t in runs))
        lines.append('   accept rate (roles 2/3): ' + '; '.join(f"{t} {runs[t][0].get('accept_rate')}" for t in runs))
        for t, dct in diffs.items():
            lines.append(f'   {t} minus k32-v3: ' + '; '.join(f'{p} {fmt_d(v)}' for p, v in dct.items()))
        if s == 'vb05':
            lines.append('   K=32 reproduces live-v3/scores-heldout-vb05.json: ' + ', '.join(
                f"{p} {v['here']:.4f} vs {v['frozen']:.4f} ({'equal' if v['equal'] else 'DIFFERS'})" for p, v in r_['k32_reproduces_live_v3'].items()))
        lines.append(f"   segment means reproduce scores.json to {r_['segment_mean_minus_score_max_abs']:.2e}")
    out['estoi'] = res
    return res


# ----------------------------------------------------------------------------------------------- cost
def cost_section(out, lines):
    st = json.loads((HERE/'setup.json').read_text())['timings']
    jobs = [json.loads(x) for x in (W/'measure'/'jobs.jsonl').read_text().splitlines()]
    meas = {j['name']: j['wall_s'] for j in jobs if j.get('rc') == 0 and j.get('kind') == 'lsf_syn'}
    mine = {}
    if (AD/'jobs.jsonl').exists():
        for x in (AD/'jobs.jsonl').read_text().splitlines():
            j = json.loads(x)
            if j['name'].startswith('timing-') and j['rc'] == 0:
                mine[j['name']] = j['wall_s']
    res = dict(setup_10_groups=st['syn_vb05_10_groups_roles_2_3_rerank_v3'],
               measure_k64_with_emulated_k32_250_groups_s=meas, timing_runs_s=mine)
    for nm in ('vb05', 'am02'):
        a, b = meas.get(f'{nm}-lsf-a'), meas.get(f'{nm}-lsf-b')
        if a and b:
            res[f'{nm}_k64_per_group_s'] = round((a + b)/500, 2)
    for k in (32, 64):
        for st_ in ('vb05', 'am02'):
            parts = [v for nm, v in mine.items() if nm.startswith(f'timing-{st_}-k{k}-')]
            if parts:
                res[f'timing_{st_}_k{k}_parts_s'] = parts
                res[f'timing_{st_}_k{k}_per_group_s'] = round(sum(parts)/(TIMING_GROUPS*len(parts)), 2)
    out['cost'] = res
    lines.append('== Item 6: cost per group (roles 2 and 3, v3 re-ranker in the search, nice 19, recorders running)')
    lines.append(f"   setup (10 vb05 groups, two runs at once): K=32 {st['syn_vb05_10_groups_roles_2_3_rerank_v3']['per_group_s']['K=32']} s, K=64 {st['syn_vb05_10_groups_roles_2_3_rerank_v3']['per_group_s']['K=64']} s, sweep alone ~4.0 s")
    lines.append(f"   measure phase, K=64 with exact K=32 emulated, 2 x 250 groups at once: vb05 {res.get('vb05_k64_per_group_s')} s/group, am02 {res.get('am02_k64_per_group_s')} s/group (wall, two processes)")
    for st_ in ('vb05', 'am02'):
        if f'timing_{st_}_k32_per_group_s' in res:
            lines.append(f"   timing runs here ({st_}, K=32 and K=64 alternating on the same {TIMING_GROUPS}-group blocks, one process, start-up included): K=32 {res[f'timing_{st_}_k32_per_group_s']} s, K=64 {res[f'timing_{st_}_k64_per_group_s']} s per group (parts {res[f'timing_{st_}_k32_parts_s']} / {res[f'timing_{st_}_k64_parts_s']} s)")
    return res


TIMING_GROUPS = 15


# ----------------------------------------------------------------------------------------------- go / stop
def go_stop(out, lines, syn_pooled, dev, refits, nulls, chosen):
    """The consult memo's rule, evaluated on the chosen variant at its band-rule threshold against frozen v3 at K=32."""
    D = dev['D']
    pd = out['paired']['dev_role1']['pooled'][f'rerank_{chosen}']
    crit = {}
    crit['a_syn_pooled_role3_top1'] = dict(diff=syn_pooled['role3_chosen_top1_diff'], pass_=syn_pooled['role3_chosen_top1_diff']['lo'] > 0)
    crit['b_dev_top1'] = dict(diff=pd['diff'], pass_=pd['diff']['lo'] > 0)
    cs = syn_pooled['role3_chosen_correct_acc_diff']
    crit['c_role3_correct_among_accepted'] = dict(syn_pooled=cs, per_set=syn_pooled['role3_chosen_correct_acc_per_set'],
                                                  dev=pd['correct_acc_diff_thr'],
                                                  pass_=(cs['d'] >= 0) and all(v['d'] >= 0 for v in syn_pooled['role3_chosen_correct_acc_per_set'].values()))
    td_rows = {}
    rise = False
    for run, d in nulls.items():
        if not run.split('-')[1].startswith('td'):
            continue
        key = 'diff_k64_refit_thrC' if chosen == 'C' else 'diff_k64_v3_thrB'
        if key not in d:
            continue
        k64 = d['k64_refit_thrC'] if chosen == 'C' else d['k64_v3_thrB']
        beyond = k64['p'] > d['k32_v3_0p7']['hi']
        td_rows[run] = dict(k32=d['k32_v3_0p7'], k64=k64, diff=d[key], k64_above_k32_interval=beyond,
                            paired_interval_above_0=d[key]['lo'] > 0)
        rise |= beyond or d[key]['lo'] > 0
    dtd = D[chosen]['td_accepted_thr']['pooled']
    dtd32 = D['A']['td_accepted_0p7']['pooled']
    td_rows['dev_role1'] = dict(k32=dtd32, k64=dtd, k64_above_k32_interval=dtd['p'] > dtd32['hi'])
    rise |= dtd['p'] > dtd32['hi']
    crit['d_truth_deleted_acceptance'] = dict(rows=td_rows, pass_=not rise)
    top1_gain = crit['a_syn_pooled_role3_top1']['pass_'] and crit['b_dev_top1']['pass_']
    go = all(c['pass_'] for c in crit.values())
    out['go_stop'] = dict(criteria=crit, verdict='GO (v4 freeze)' if go else 'STOP',
                          chosen=chosen, note='vb05 is the set on which the 93% truth-in-top-32 diagnosis was made (post hoc); am02 and the DEV proxy are the less biased readings')
    lines.append('== Item 7: go / stop (consult memo rule; chosen variant at its band-rule threshold vs frozen v3 at K=32 and 0.7)')
    lines.append(f"   (a) role-3 top-1, synthetic pooled: {fmt_d(crit['a_syn_pooled_role3_top1']['diff'])} -> {'pass' if crit['a_syn_pooled_role3_top1']['pass_'] else 'FAIL'}")
    lines.append(f"   (b) DEV proxy top-1 (role 1, cross-capture): {fmt_d(crit['b_dev_top1']['diff'])} -> {'pass' if crit['b_dev_top1']['pass_'] else 'FAIL'}")
    lines.append(f"   (c) role-3 correct among accepted, synthetic pooled {fmt_d(cs)}; per set " +
                 ', '.join(f"{k} {fmt_d(v)}" for k, v in syn_pooled['role3_chosen_correct_acc_per_set'].items()) +
                 f"; DEV {fmt_d(pd['correct_acc_diff_thr'])} -> {'pass' if crit['c_role3_correct_among_accepted']['pass_'] else 'FAIL'}")
    for run, r in td_rows.items():
        lines.append(f"   (d) truth-deleted {run}: K=32 {fmt_p(r['k32'])} -> K=64 {fmt_p(r['k64'])}"
                     + (f" paired {fmt_d(r['diff'])}" if 'diff' in r else '') + f"  above the K=32 interval: {r['k64_above_k32_interval']}")
    lines.append(f"   (d) -> {'pass' if crit['d_truth_deleted_acceptance']['pass_'] else 'FAIL'}")
    lines.append(f"   verdict: {out['go_stop']['verdict']}" + ('' if top1_gain else ' (no top-1 gain with an interval excluding 0 on both readings)'))
    return out['go_stop']


# ----------------------------------------------------------------------------------------------- LSF-equivalent picks
def _same(a, b):
    return bool(np.all((a == b) | (np.isnan(a) & np.isnan(b))))


def equiv_check(cands, picks):
    """cands: list of candidate dicts (top, real, truth); picks: {(gid, role): key16}. Counts wrong picks whose
    decoded LSF chain (whole group, as the chain re-score decodes it) equals the truth's, and roles where another
    listed key decodes like the truth."""
    n_wrong = n_equiv = n_cls = 0
    for C in cands:
        top = np.asarray(C['top'])
        ti = np.flatnonzero(top == C['truth'])
        if not len(ti):
            continue
        rt = C['real'][ti[0]]
        n_cls += int(sum(_same(C['real'][j], rt) for j in range(len(top)) if j != ti[0]) > 0)
        pk = picks.get((int(C['gid']), int(C['role'])))
        if pk is None or pk == C['truth']:
            continue
        pj = np.flatnonzero(top == pk)
        if len(pj):
            n_wrong += 1
            n_equiv += int(_same(C['real'][pj[0]], rt))
    return dict(wrong_picks_with_truth_listed=n_wrong, wrong_picks_lsf_equivalent_to_truth=n_equiv,
                roles_with_an_lsf_equivalent_key_listed=n_cls)


def equiv_section(out, lines, dev):
    res = {}
    for s_ in ('vb05', 'am02'):
        cands = []
        for h in 'ab':
            with open(W/s_/f'cands64-{h}.pkl', 'rb') as fh:
                cands += pickle.load(fh)
        J32, J64 = load_pair(s_)
        for lab, J in (('k32_v3', J32), ('k64_v3', J64)):
            picks = {(int(g), int(r)): int(k) for g, r, k in zip(J['gid'], J['role'], key16(J))}
            res[f'{s_}-{lab}'] = equiv_check(cands, picks)
    for cap in ('dev1246', 'dev0448'):
        with open(W/'dev64'/f'cands-{cap}-r1.pkl', 'rb') as fh:
            cands = pickle.load(fh)
        for nm in ('A', 'C'):
            picks = {(int(C['gid']), int(C['role'])): int(pk) for C, pk in zip(cands, dev['V'][nm][cap]['pick'])}
            res[f'{cap}-{nm}'] = equiv_check(cands, picks)
    out['lsf_equivalent_picks'] = res
    lines.append('-- LSF-equivalent keys (identical decoded LSF on every frame; counted wrong in key top-1): ' +
                 '; '.join(f"{k}: {v['wrong_picks_lsf_equivalent_to_truth']} of {v['wrong_picks_with_truth_listed']} wrong listed picks, {v['roles_with_an_lsf_equivalent_key_listed']} roles with one listed" for k, v in res.items()))
    return res


# ----------------------------------------------------------------------------------------------- report
def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def INPUTS():
    fs = [V3, CV_V3, REFIT, AD/'model-k32-check.pkl', W/'measure'/'jobs.jsonl', HERE/'lsf_joint_k.py', HERE/'rerank_k.py',
          ROOT/'examples/dec03/syn/syn_listen.py', ROOT/'examples/dec03/live-v3/scores-heldout-vb05.json']
    for run in ('vb05', 'am02') + tuple(r[0] for r in NULL_RUNS):
        fs += [W/run/'joint32.npz', W/run/'joint64.npz', AD/f'feat-{run}.pkl']
    for d in ('dev64', 'dev32', 'devtd64', 'devtd32'):
        fs += sorted((W/d).glob('joint-*.npz'))
    fs += [AD/'cvfold-dev1246.pkl', AD/'cvfold-dev0448.pkl']
    for s_ in ('vb05', 'am02'):
        fs += [W/s_/'pitch.npy', W/s_/'gain.npy', SYN[s_]]
        for t in ('k32-v3', 'k64-v3', 'k64-refit'):
            fs += [AD/'listen'/f'{s_}-{t}.npz', AD/'listen'/f'{s_}-{t}'/'scores.json', AD/'listen'/f'{s_}-{t}'/'segments.npz']
    return fs


def cmd_report():
    out = dict(phase='v4-k64 analyse (development data only)', written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               analyse_py_sha256=sha(Path(__file__)))
    lines = []
    dev = dev_analysis(out, lines)
    if dev is None:
        out['status'] = 'STOPPED: the K=32 v3 recipe did not reproduce work/dec03-rerank/rerank-cv-v3.json'
        (HERE/'results.json').write_text(json.dumps(jsonable(out), indent=1))
        print('\n'.join(lines))
        return
    chosen = dev['chosen']
    thrB, thrC = dev['D']['B']['band_rule_threshold'], dev['D']['C']['band_rule_threshold']
    thr_chosen = thrC if chosen == 'C' else thrB
    out['thresholds'] = dict(v3_frozen_k32=0.7, B_v3_weights_k64=thrB, C_refit_k64=thrC, chosen=chosen, chosen_threshold=thr_chosen)
    # ---- item 1
    lines.append('== Item 1: diagnosis (truth rank in the table order, role 3 split by role 2\'s committed pair)')
    for s_ in ('vb05', 'am02'):
        syn_diagnosis(s_, out, lines)
    dev_diagnosis(out, lines)
    equiv_section(out, lines, dev)
    # ---- the refit on the synthetic candidates
    with open(V3, 'rb') as fh:
        v3 = pickle.load(fh)
    refits = {}
    if REFIT.exists():
        with open(REFIT, 'rb') as fh:
            rf = pickle.load(fh)
        out['refit_model'] = dict(path=str(REFIT.relative_to(ROOT)), sha256=sha(REFIT),
                                  weights=dict(zip(rf['feats'], np.asarray(rf['w']).tolist())),
                                  v3_weights=dict(zip(v3['feats'], np.asarray(v3['w']).tolist())),
                                  densities_and_prior_equal_v3=densities_equal(v3, rf))
        if (AD/'model-k32-check.pkl').exists():
            out['refit_model']['k32_fit_on_dev32_sha256'] = sha(AD/'model-k32-check.pkl')
            out['refit_model']['k32_fit_reproduces_v3_pickle'] = sha(AD/'model-k32-check.pkl') == sha(V3)
        assert out['refit_model']['densities_and_prior_equal_v3']
        for s_ in ('vb05', 'am02'):
            if (AD/f'feat-{s_}.pkl').exists():
                J64 = load_joint(s_, 64)
                refits[s_] = apply_fixups(s_, J64, refit_apply(s_, J64, v3['w'], rf['w']))
        for run, r, kind, s_ in NULL_RUNS:
            if (AD/f'feat-{run}.pkl').exists():
                Jn = load_joint(run, 64)
                r2 = refits[s_]['role2_pick'] if (r == 3 and s_ in refits) else None
                refits[run] = apply_fixups(run, Jn, refit_apply(run, Jn, v3['w'], rf['w'], role2_pick=r2))
        out['refit_model']['v3_check_on_saved_candidates'] = {k: v['v3check'] for k, v in refits.items()}
        out['refit_model']['refit_vs_v3_k64_on_saved_candidates'] = {k: v['vs_v3_k64'] for k, v in refits.items()}
        lines.append('-- refit (both DEV captures, K=64) on the saved synthetic K=64 candidates: ' + '; '.join(
            f"{k}: picks differ from v3 {v['vs_v3_k64']['picks_differ']} (with either correct {v['vs_v3_k64']['differ_with_either_correct']}), accept flips at 0.7 {v['vs_v3_k64']['accept_flips_0p7']}, v3 re-check util diff {v['v3check']['max_abs_util_diff']:.1e}, picks equal {v['v3check']['picks_equal']}/{v['v3check']['roles']}"
            for k, v in refits.items()))
        out['refit_model']['fixups'] = {k: v.get('fixups') for k, v in refits.items()}
    # ---- item 2
    lines.append('== Item 2: paired K=32 vs K=64 (group bootstrap 95% intervals, 10,000 replicates; exact McNemar)')
    P = {}
    for s_ in ('vb05', 'am02'):
        R = refits.get(s_)
        rr = None
        if R is not None:
            J64 = load_joint(s_, 64)
            rr = dict(ok=R['pick'] == key16(J64, 't0', 't1'), conf=R['conf'], thr=thrC, approx=R['approx'])
        P[s_] = syn_paired(s_, out, lines, thrB, rr)
        if rr is not None:
            P[s_]['refit'] = rr
    # synthetic pooled role 3 (and role 2), chosen variant vs frozen v3 at K=32
    sp = {}
    for r in (2, 3):
        keys, o32, oC, a32, aC, setlab = [], [], [], [], [], []
        o64, a64 = [], []
        for si, s_ in enumerate(('vb05', 'am02')):
            J32, J64 = P[s_]['J32'], P[s_]['J64']
            m = J64['role'] == r
            keys.append(np.stack([np.full(m.sum(), si), J64['gid'][m]], 1))
            o32.append(P[s_]['ok32'][m])
            o64.append(P[s_]['ok64'][m])
            a32.append(J32['conf'][m] >= 0.7)
            a64.append(J64['conf'][m] >= 0.7)
            if chosen == 'C' and 'refit' in P[s_]:
                oC.append(P[s_]['refit']['ok'][m])
                aC.append(P[s_]['refit']['conf'][m] >= thrC)
            else:
                oC.append(P[s_]['ok64'][m])
                aC.append(J64['conf'][m] >= thrB)
            setlab.append(np.full(m.sum(), si))
        keys, o32, oC, a32, aC, setlab = map(np.concatenate, (keys, o32, oC, a32, aC, setlab))
        o64, a64 = np.concatenate(o64), np.concatenate(a64)
        d = dict(n=len(o32), top1_k32=prop(o32), top1_k64_v3=prop(o64), top1_chosen=prop(oC),
                 v3_k64_diff=diff_prop(keys, o32, o64), v3_k64_mcnemar=mcnemar(o32, o64),
                 chosen_diff=diff_prop(keys, o32, oC), chosen_mcnemar=mcnemar(o32, oC),
                 accepted_k32=prop(a32), accepted_chosen=prop(aC), accepted_diff=diff_prop(keys, a32, aC),
                 correct_acc_k32=prop(o32, a32), correct_acc_chosen=prop(oC, aC),
                 correct_acc_diff=diff_ratio(keys, o32 & a32, a32, oC & aC, aC),
                 correct_acc_per_set={s_: diff_ratio(keys[setlab == si], (o32 & a32)[setlab == si], a32[setlab == si],
                                                     (oC & aC)[setlab == si], aC[setlab == si]) for si, s_ in enumerate(('vb05', 'am02'))})
        sp[f'role{r}'] = d
        lines.append(f"-- synthetic pooled (vb05 + am02) role {r}, n {d['n']}: top-1 K=32 v3 {d['top1_k32']['p']:.3f}; K=64 v3 {d['top1_k64_v3']['p']:.3f} ({fmt_d(d['v3_k64_diff'])}, fixed {d['v3_k64_mcnemar']['fixed']} lost {d['v3_k64_mcnemar']['lost']}, p {d['v3_k64_mcnemar']['p']:.3g});"
                     f" chosen {chosen} {d['top1_chosen']['p']:.3f} ({fmt_d(d['chosen_diff'])}, fixed {d['chosen_mcnemar']['fixed']} lost {d['chosen_mcnemar']['lost']}, p {d['chosen_mcnemar']['p']:.3g})")
        lines.append(f"      accepted K=32@0.7 {d['accepted_k32']['p']:.3f} -> chosen@{thr_chosen} {d['accepted_chosen']['p']:.3f} ({fmt_d(d['accepted_diff'])}); correct|acc {d['correct_acc_k32']['p']:.4f} -> {d['correct_acc_chosen']['p']:.4f} ({fmt_d(d['correct_acc_diff'])})")
    out['paired']['synthetic_pooled'] = sp
    syn_pooled = dict(role3_chosen_top1_diff=sp['role3']['chosen_diff'], role3_chosen_correct_acc_diff=sp['role3']['correct_acc_diff'],
                      role3_chosen_correct_acc_per_set=sp['role3']['correct_acc_per_set'])
    dev_paired(out, lines, dev)
    # ---- item 4
    nulls = null_section(out, lines, thrB, thrC, refits, chosen)
    natural_misses(out, lines, ('vb05', 'am02'), thrB, thrC, refits)
    # ---- item 5
    estoi_section(out, lines, 'k64-refit' if chosen == 'C' else 'k64-v3-thrB')
    # ---- item 6
    cost_section(out, lines)
    # ---- item 7
    go_stop(out, lines, syn_pooled, dev, refits, nulls, chosen)
    # ---- K=256
    tr = np.concatenate([load_joint(s_, 64)['x_truth_rank'][load_joint(s_, 64)['role'] == 3] for s_ in ('vb05', 'am02')])
    miss = tr >= 64
    share = float(((tr >= 64) & (tr < 256)).sum()/miss.sum()) if miss.any() else 0.0
    out['inputs_sha256'] = {str(f.relative_to(ROOT)): sha(f) for f in INPUTS() if f.exists()}
    out['job_log'] = 'work/v4-k64/analyse/jobs.jsonl'
    out['k256'] = dict(role3_k64_list_misses=int(miss.sum()), with_rank_lt_256=int(((tr >= 64) & (tr < 256)).sum()),
                       share=share, want=share >= 0.30, ranks=sorted(int(x) for x in tr[miss]))
    lines.append(f"== K=256: role-3 K=64 list misses (vb05 + am02): {int(miss.sum())}, truth rank < 256 in {out['k256']['with_rank_lt_256']} ({share:.3f}); want K=256: {share >= 0.30}")
    (HERE/'results.json').write_text(json.dumps(jsonable(out), indent=1))
    print('\n'.join(lines))

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'run':
        cmd_run(sys.argv[2:])
    elif cmd == 'cvfold':
        cmd_cvfold(sys.argv[2])
    elif cmd == 'synfeat':
        cmd_synfeat(sys.argv[2:])
    elif cmd == 'fixup-list':
        cmd_fixup_list()
    elif cmd == 'listen-prep':
        cmd_listen_prep()
    elif cmd == 'segstoi':
        cmd_segstoi(*sys.argv[2:5])
    elif cmd == 'report':
        cmd_report()
    else:
        raise SystemExit(f'unknown subcommand {cmd}')
