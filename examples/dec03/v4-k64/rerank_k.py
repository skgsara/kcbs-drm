#!/usr/bin/env python3
"""K-parameterised copy of examples/dec03/lsf-pair/rerank.py (v4-k64 development; the frozen file is untouched).

    python examples/dec03/v4-k64/rerank_k.py OUT.json [--signed] [--drop F,...] [--k K] [--data DIR]
    python examples/dec03/v4-k64/rerank_k.py fit MODEL.pkl [--lag2 3|0] [--signed] [--drop F,...] [--k K] [--data DIR]
    python examples/dec03/v4-k64/rerank_k.py apply MODEL.pkl MODE SRC JOINT.npz CANDS.pkl OUT.npz [--k K]

Changes from the frozen file (with the defaults, --k 32 and --data work/dec03-rerank, it computes the same):
  * features() builds a (K, n_feat) matrix for any K (default 32); rows past the real top-K are NaN, as before.
  * --k K uses the first K candidates by table rank of each saved role. When the saved run has more than K
    candidates (a K=64 run read at K=32), the v1 pick and the v1 accept rule are recomputed on those K exactly as
    lsf_joint.py computes them (pick: argsort(-chain[:K])[0]; smax: its table score; the null and the split
    halves do not depend on K). This needs runs made without --rerank, as the DEV runs are.
  * --data DIR reads joint-<cap>-r1.npz and cands-<cap>-r1.pkl from DIR instead of work/dec03-rerank.
  * rank() is split into rank_features() (the K x n_feat matrix) and rank_from_F() (utilities and softmax), so
    that lsf_joint_k.py can take the softmax of the first K' rows of the same matrix; rank() is their composition.

Frozen docstring follows.

Re-rank the joint LSF search's top-32 keys with learned LSF densities (v2 development, DEV only).

    python examples/dec03/lsf-pair/rerank.py OUT.json [--signed] [--drop F,...]   # cross-capture folds on DEV
    python examples/dec03/lsf-pair/rerank.py fit MODEL.pkl [--lag2 3|0] [--signed] [--drop F,...]
    python examples/dec03/lsf-pair/rerank.py apply MODEL.pkl MODE SRC JOINT.npz CANDS.pkl OUT.npz

Inputs (from lsf_joint.py dev ... --save-cands, role 1 pseudo-hidden, scales fitted on the other capture):
  work/dec03-rerank/joint-<cap>-r1.npz and cands-<cap>-r1.pkl for cap in dev1246, dev0448.

Two folds: each capture is the test set once. Within a fold everything learned comes from the other
capture only: the densities (from work/devsets/devvals.npz, exact role-0/1 frames of the training
capture's groups), the j0/j1 plaintext prior, and the weights of a conditional-logit model over the
32 candidates of a role. Features per candidate:
  table   v1 table score (BER, per-dimension Laplace anchors, pre-sort inversions)
  chain   v1 chain score (per-dimension Laplace over consecutive decoded frames within 3)
  prior   j0/j1 plaintext log-prior per coder family, summed over the role's frames
  static  log density of every decoded LSF vector under a full-covariance GMM of exact LSF vectors
  pair    log density of every consecutive decoded pair at lag 1, 3 or 4 under a full-covariance GMM of
          exact (x_u, x_w) pairs at that lag, minus the static log density of x_u (a conditional term)
  nber    frames whose LSF decode raised BER_detect
  ninv    frames with pre-sort inversions
Reported per fold and pooled: top-1 of the v1 pick (chain), of the table argmax, of chain + 0.5 table,
of the learned model, and of each single new feature; the share of roles whose truth is in the top 32;
and accuracy against coverage for the learned model's softmax confidence, beside v1's accept rule.

--signed bounds the weights of the quality scores (table, chain, prior, static, pair) at >= 0 and of the
counts (nber, ninv) at <= 0; --drop fixes the named features' weights at 0. Without either, the fit is
unbounded (v2's model).

`fit` trains the same model on both DEV captures. The live roles see consecutive decoded frames 2 apart
(role 2 before role 3 is solved), which never occurs between exact real frames, so by default the
lag-3 pair density stands in for lag 2 (`--lag2 0`: lag-2 pairs are skipped). `apply` re-ranks a saved
run (any lsf_solve.load_groups mode) and writes it back in lsf_joint.py's format with the v1 keys kept as
v1_k0/v1_k1 and the softmax probability of the pick as conf.
"""
import json
import pickle
from pathlib import Path
import sys

sys.dont_write_bytecode = True          # never write __pycache__ into the frozen examples/dec03/lsf-pair or scripts/

import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from sklearn.mixture import GaussianMixture  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LSF = ROOT/'examples/dec03/lsf-pair'      # frozen; imported read-only
sys.path.insert(0, str(LSF))
sys.path.insert(0, str(HERE))
from lsf_joint_k import family, train_prior  # noqa: E402
from lsf_solve import acelp, load_groups  # noqa: E402

DATA = ROOT/'work/dec03-rerank'

CAPS = {'dev1246': (0, 622), 'dev0448': (622, 1805)}
LAGS = (1, 3, 4)
FEATS = ('table', 'chain', 'prior', 'static', 'pair', 'nber', 'ninv')
SIGN = (1, 1, 1, 1, 1, -1, -1)          # sign a weight may take under --signed: quality scores >= 0, counts <= 0


def bounds(signed=False, drop=()):
    """L-BFGS-B bounds for the weights; None (unbounded, v2) when neither option is used."""
    if not signed and not drop:
        return None
    out = []
    for f, sg in zip(FEATS, SIGN):
        if f in drop:
            out.append((0.0, 0.0))
        elif signed:
            out.append((0.0, None) if sg > 0 else (None, 0.0))
        else:
            out.append((None, None))
    return out


def options(argv):
    signed = '--signed' in argv
    drop = tuple(argv[argv.index('--drop') + 1].split(',')) if '--drop' in argv else ()
    assert all(d in FEATS for d in drop), drop
    return signed, drop


def k_options(argv):
    """v4: (K, data dir) from --k and --data; defaults 32 and work/dec03-rerank (the frozen file's)."""
    K = int(argv[argv.index('--k') + 1]) if '--k' in argv else 32
    data = Path(argv[argv.index('--data') + 1]) if '--data' in argv else DATA
    return K, data


def topk(C, K):
    """The first K candidate keys of a saved role by table rank, padded with -1 to length K."""
    t = np.asarray(C['top'])[:K]
    return np.pad(t, (0, K - len(t)), constant_values=-1) if len(t) < K else t


def v1_at_k(J, i, C, K):
    """(v1 key16, accepted by v1's rule) of saved role i as a --chain-k K run of lsf_joint.py would have saved it.
    With as many saved candidates as K this is the frozen computation from J['k0'], J['k1']; with more, the pick
    is recomputed on the first K (argsort(-chain[:K])[0], as lsf_joint.py; runs without --rerank only)."""
    if len(C['top']) <= K:
        k0, k1, smax = int(J['k0'][i]), int(J['k1'][i]), J['smax'][i]
    else:
        assert np.isnan(J['conf'][i]), 'K restriction needs a run without --rerank'
        oc = np.argsort(-J['top_chain'][i][:K])
        key = int(J['top_keys'][i][oc[0]])
        assert key == int(C['top'][oc[0]])
        k0, k1, smax = key >> 8, key & 255, J['top_S'][i][oc[0]]
    acc = bool(smax > J['null_max'][i] and all(J['ev'][i] == [k0, k1]) and all(J['od'][i] == [k0, k1]))
    return (k0 << 8) | k1, acc


SC = 1000.0


def fit_densities(gids, seed=0):
    z = np.load(ROOT/'work/devsets/devvals.npz')
    v, m, good, gid = z['vals'][:, :16].astype(np.float64)/SC, z['mode'], z['good'], z['gid']
    use = np.isin(gid, gids) & good & np.isfinite(v).all(1) & acelp(m)
    static = GaussianMixture(16, covariance_type='full', reg_covar=1e-4, random_state=seed, max_iter=300).fit(v[use])
    pair = {}
    for L in LAGS:
        u = np.flatnonzero(use[:-L] & use[L:] & (gid[:-L] == gid[L:]))
        X = np.concatenate([v[u], v[u + L]], 1)
        pair[L] = GaussianMixture(16, covariance_type='full', reg_covar=1e-4, random_state=seed, max_iter=300).fit(X)
    return static, pair


def ciphers(cap):
    class A:
        skip, groups, min_acelp = 0, 10**9, 0.5
    return {G['gid']: G['frames'] for G in load_groups('dev', str(ROOT/f'work/devsets/{cap}.npz'), A)}


def cand_features(top, top_S, top_chain, real, ber, inv, slots, modes, good, c0, c1, static, pair, prior):
    """(K, len(FEATS)) feature matrix for one role's K candidates (the arrays lsf_joint.py holds)."""
    K = len(top)
    F = np.full((K, len(FEATS)), np.nan)
    F[:, 0] = top_S[:K]
    F[:, 1] = top_chain[:K]
    fams = [family(modes[s]) for s in slots]
    for k, key in enumerate(top):
        idx = ((c0 ^ (int(key) >> 8)) << 8) | (c1 ^ (int(key) & 255))
        F[k, 2] = sum(prior[f][x] if f in prior else 0.0 for f, x in zip(fams, idx))
        R = real[k].astype(np.float64)/SC
        fr = [f for f in range(60) if good[f] and np.isfinite(R[f]).all()]
        st = static.score_samples(R[fr]) if fr else np.zeros(0)
        F[k, 3] = st.sum()
        sp = 0.0
        for a, (u, w) in enumerate(zip(fr[:-1], fr[1:])):
            if w - u in pair:
                sp += pair[w - u].score_samples(np.concatenate([R[u], R[w]])[None])[0] - st[a]
        F[k, 4] = sp
        F[k, 5] = ber[k].sum()
        F[k, 6] = inv[k].sum()
    return F


def features(C, J, frames, static, pair, prior, K=32):
    """(K, len(FEATS)) feature matrix for one saved role's first K candidates; rows past the real top-K are NaN."""
    i = np.flatnonzero((J['gid'] == C['gid']) & (J['role'] == C['role']))[0]
    k = min(len(C['top']), K)
    F = np.full((K, len(FEATS)), np.nan)
    slots = C['slots']
    F[:k] = cand_features(C['top'][:k], J['top_S'][i][:k], J['top_chain'][i][:k], C['real'][:k], C['ber'][:k],
                          C['inv'][:k], slots, C['modes'], C['good'], frames[slots, 1].astype(int),
                          frames[slots, 4].astype(int), static, pair, prior)
    return F


def fit_model(caps, lag2=3, signed=False, drop=(), K=32, data=DATA):
    """Deployable model from the given DEV captures: densities, prior and conditional-logit weights."""
    gids = np.concatenate([np.arange(*CAPS[c]) for c in caps])
    static, pair = fit_densities(gids)
    prior = train_prior([str(ROOT/f'work/devsets/{c}.npz') for c in caps])
    Fs, ys = [], []
    for cap in caps:
        J = np.load(Path(data)/f'joint-{cap}-r1.npz')
        with open(Path(data)/f'cands-{cap}-r1.pkl', 'rb') as fh:
            Cs = pickle.load(fh)
        frames = ciphers(cap)
        for C in Cs:
            F = features(C, J, frames[C['gid']], static, pair, prior, K)
            ok = np.isfinite(F).all(1)
            y = np.flatnonzero(topk(C, K)[ok] == C['truth'])
            if len(y):
                Fs.append(F[ok])
                ys.append(int(y[0]))
    sd = standardise(Fs)
    w = minimize(nll, np.zeros(len(FEATS)), args=([F/sd for F in Fs], ys), jac=True, method='L-BFGS-B',
                 bounds=bounds(signed, drop)).x
    if lag2:
        pair = dict(pair)
        pair[2] = pair[lag2]
    return dict(static=static, pair=pair, prior=prior, w=w/sd, caps=list(caps), lag2=lag2, feats=FEATS,
                signed=signed, drop=list(drop))


def rank_features(model, *args):
    """(K, len(FEATS)) features of the K candidates under the model's densities and prior (rank()'s first step)."""
    return cand_features(*args, model['static'], model['pair'], model['prior'])


def rank_from_F(model, F):
    """rank()'s second step on a feature matrix (any number of rows): (scores, probabilities)."""
    s = F @ model['w']
    p = np.exp(s - s.max())
    return s, p/p.sum()


def rank(model, *args):
    """Softmax over candidates: (scores, probabilities). args as cand_features without the densities."""
    return rank_from_F(model, rank_features(model, *args))


def nll(w, Fs, ys, lam=1e-2):
    tot, grad = 0.0, np.zeros_like(w)
    for F, y in zip(Fs, ys):
        s = F @ w
        s = s - s.max()
        p = np.exp(s)
        p /= p.sum()
        tot -= np.log(p[y] + 1e-300)
        grad -= F[y] - p @ F
    tot += lam*np.sum(w**2)
    grad += 2*lam*w
    return tot, grad


def standardise(Fs):
    D = np.concatenate([F - F.mean(0) for F in Fs])
    sd = D.std(0)
    sd[sd == 0] = 1
    return sd


def apply(model_path, mode, src, joint, cands, out, K=None):
    """Re-rank a saved lsf_joint.py run: a joint-format npz with the re-ranked key and its confidence.
    v4: K restricts every role to its first K candidates by table rank (None: all saved candidates, frozen)."""
    with open(model_path, 'rb') as fh:
        model = pickle.load(fh)
    J = dict(np.load(joint))
    with open(cands, 'rb') as fh:
        Cs = pickle.load(fh)
    class A:
        skip, groups, min_acelp = 0, 10**9, 0.5
    frames = {G['gid']: G['frames'] for G in load_groups(mode, src, A)}
    n = len(J['gid'])
    J0 = dict(J)
    J['v1_k0'], J['v1_k1'] = J['k0'].copy(), J['k1'].copy()
    J['conf'] = np.full(n, np.nan)
    for C in Cs:
        i = np.flatnonzero((J['gid'] == C['gid']) & (J['role'] == C['role']))[0]
        fr = frames[C['gid']]
        sl = C['slots']
        k = len(C['top']) if K is None else min(int(K), len(C['top']))
        if k < len(C['top']):
            v1, _ = v1_at_k(J0, i, C, k)
            J['v1_k0'][i], J['v1_k1'][i] = v1 >> 8, v1 & 255
        _, p = rank(model, C['top'][:k], J['top_S'][i][:k], J['top_chain'][i][:k], C['real'][:k], C['ber'][:k],
                    C['inv'][:k], sl, C['modes'], C['good'], fr[sl, 1].astype(int), fr[sl, 4].astype(int))
        b = int(np.argmax(p))
        J['k0'][i], J['k1'][i] = int(C['top'][b]) >> 8, int(C['top'][b]) & 255
        J['conf'][i] = p[b]
    np.savez_compressed(out, **J)
    t = (J['t0'] << 8) | J['t1']
    for r in sorted(set(J['role'].tolist())):
        m = J['role'] == r
        v1 = ((J['v1_k0'][m].astype(int) << 8) | J['v1_k1'][m]) == t[m]
        v2 = ((J['k0'][m].astype(int) << 8) | J['k1'][m]) == t[m]
        print(f'role {r}: n {m.sum()}  v1 top-1 {v1.mean():.3f}  re-ranked top-1 {v2.mean():.3f}', flush=True)
        c = J['conf'][m]
        for q in (0.5, 0.7, 0.9, 0.95):
            sel = c >= q
            print(f'   conf >= {q}: coverage {sel.mean():.3f}  correct {v2[sel].mean() if sel.any() else float("nan"):.3f}')


def main():
    if sys.argv[1] == 'fit':
        # rerank.py fit MODEL.pkl [--lag2 3|0] [--signed] [--drop static,...]
        lag2 = int(sys.argv[sys.argv.index('--lag2') + 1]) if '--lag2' in sys.argv else 3
        K, data = k_options(sys.argv)
        model = fit_model(tuple(CAPS), lag2, *options(sys.argv), K=K, data=data)
        with open(sys.argv[2], 'wb') as fh:
            pickle.dump(model, fh, protocol=4)
        print('weights', dict(zip(FEATS, np.round(model['w'], 4).tolist())))
        return
    if sys.argv[1] == 'apply':
        # rerank.py apply MODEL.pkl MODE SRC JOINT.npz CANDS.pkl OUT.npz [--k K]
        apply(*sys.argv[2:8], K=int(sys.argv[sys.argv.index('--k') + 1]) if '--k' in sys.argv else None)
        return
    out = Path(sys.argv[1])
    signed, drop = options(sys.argv)
    K, ddir = k_options(sys.argv)
    data = {}
    for cap in CAPS:
        J = np.load(Path(ddir)/f'joint-{cap}-r1.npz')
        with open(Path(ddir)/f'cands-{cap}-r1.pkl', 'rb') as fh:
            C = pickle.load(fh)
        data[cap] = (J, C, ciphers(cap))
    res = {}
    pooled = {}
    for test in CAPS:
        train = [c for c in CAPS if c != test][0]
        lo, hi = CAPS[train]
        static, pair = fit_densities(np.arange(lo, hi))
        prior = train_prior([str(ROOT/f'work/devsets/{train}.npz')])
        rows = {}
        for cap in CAPS:
            J, Cs, frames = data[cap]
            rows[cap] = []
            for C in Cs:
                F = features(C, J, frames[C['gid']], static, pair, prior, K)
                ok = np.isfinite(F).all(1)
                top = topk(C, K)
                y = np.flatnonzero(top == C['truth'])
                i = np.flatnonzero((J['gid'] == C['gid']) & (J['role'] == C['role']))[0]
                v1, acc = v1_at_k(J, i, C, K)
                rows[cap].append(dict(F=F[ok], top=top[ok], y=int(y[0]) if len(y) and ok[y[0]] else -1,
                                      truth=C['truth'], v1=v1, acc=acc))
        tr = [r for r in rows[train] if r['y'] >= 0]
        sd = standardise([r['F'] for r in tr])
        Fs = [r['F']/sd for r in tr]
        ys = [r['y'] for r in tr]
        w = minimize(nll, np.zeros(len(FEATS)), args=(Fs, ys), jac=True, method='L-BFGS-B',
                     bounds=bounds(signed, drop)).x
        te = rows[test]
        def top1(pick):
            return float(np.mean([r['top'][pick(r)] == r['truth'] for r in te]))
        R = dict(n=len(te), truth_in_top=float(np.mean([r['y'] >= 0 for r in te])),
                 v1=float(np.mean([r['v1'] == r['truth'] for r in te])),
                 chain=top1(lambda r: int(np.argmax(r['F'][:, 1]))),
                 table=top1(lambda r: int(np.argmax(r['F'][:, 0]))),
                 chain_05table=top1(lambda r: int(np.argmax(r['F'][:, 1] + 0.5*r['F'][:, 0]))),
                 weights=dict(zip(FEATS, (w/sd).tolist())))
        for j, f in enumerate(FEATS[2:5], 2):
            R[f'only_{f}'] = top1(lambda r, j=j: int(np.argmax(r['F'][:, j])))
        R['learned'] = top1(lambda r: int(np.argmax(r['F']/sd @ w)))
        # confidence: softmax probability of the learned pick
        conf, hit = [], []
        for r in te:
            s = r['F']/sd @ w
            p = np.exp(s - s.max())
            p /= p.sum()
            conf.append(p.max())
            hit.append(r['top'][int(np.argmax(s))] == r['truth'])
        conf, hit = np.array(conf), np.array(hit)
        R['per_role'] = dict(conf=conf.tolist(), hit=hit.astype(int).tolist())
        R['learned_conf_curve'] = {f'{q:.2f}': [float(np.mean(conf >= q)), float(hit[conf >= q].mean()) if (conf >= q).any() else None]
                                   for q in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)}
        a1 = np.array([r['acc'] for r in te])
        v1hit = np.array([r['v1'] == r['truth'] for r in te])
        R['v1_accept'] = [float(a1.mean()), float(v1hit[a1].mean()) if a1.any() else None]
        R['learned_on_v1_accepted'] = float(hit[a1].mean()) if a1.any() else None
        R['learned_on_v1_rejected'] = float(hit[~a1].mean()) if (~a1).any() else None
        res[test] = R
        pooled.setdefault('n', 0)
        for k in ('v1', 'chain', 'table', 'chain_05table', 'learned', 'truth_in_top', 'only_prior', 'only_static', 'only_pair'):
            pooled[k] = pooled.get(k, 0.0) + R[k]*R['n']
        pooled['n'] += R['n']
        print(test, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in R.items()}), flush=True)
    res['pooled'] = {k: (v/pooled['n'] if k != 'n' else v) for k, v in pooled.items()}
    print('pooled', json.dumps({k: round(v, 3) for k, v in res['pooled'].items()}))
    out.write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
