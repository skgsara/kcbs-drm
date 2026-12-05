#!/usr/bin/env python3
"""DEV fold features at any K (PLAN.md section 3, `cvfold_k.py`): analyse.py cvfold (examples/dec03/v4-k64/analyse.py,
cmd_cvfold) with K and the data directories as arguments. Development data only.

    python3 cvfold_k.py TEST --k 256 --dev DIR --devtd DIR --out CVFOLD.pkl
    python3 cvfold_k.py check CVFOLD.pkl REF_CVFOLD.pkl OUT.json [--kref 64]

Same statements as cmd_cvfold: densities (rerank_k.fit_densities) and prior (lsf_joint_k.train_prior) learned on the
training capture (the capture that is not TEST); for every role of both captures (DIR_dev) and for the truth-deleted
roles of the test capture (DIR_devtd), rerank_k.features() row by row on the first K candidates (no batch path), the
first K keys by table rank, the truth, and the v1 pick and v1 accept rule as a --chain-k k run would have saved them
for k in (32, 64, K) (rerank_k.v1_at_k). Each row is computed from its candidate alone, so the first 64 rows equal
the K=64 pass bit for bit; `check` verifies that against work/v4-k64/analyse/cvfold-TEST.pkl (features NaN for NaN,
keys, truth, v1_32/acc_32/v1_64/acc_64, gid, i).
"""
import json
from pathlib import Path
import pickle
import sys
import time

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def cvfold(test, K, ddev, ddevtd, out):
    import rerank_k as R
    from lsf_joint_k import train_prior
    train = [c for c in R.CAPS if c != test][0]
    t0 = time.time()
    static, pair = R.fit_densities(np.arange(*R.CAPS[train]))
    prior = train_prior([str(ROOT/f'work/devsets/{train}.npz')])
    t_fit = time.time() - t0
    res = dict(test=test, train=train, t_fit=t_fit, K=K, rows={})
    ks = sorted({32, 64, K})
    for tag, ddir, caps in (('dev', Path(ddev), tuple(R.CAPS)), ('devtd', Path(ddevtd), (test,))):
        for cap in caps:
            J = np.load(ddir/f'joint-{cap}-r1.npz')
            with open(ddir/f'cands-{cap}-r1.pkl', 'rb') as fh:
                Cs = pickle.load(fh)
            frames = R.ciphers(cap)
            rows = []
            t1 = time.time()
            for n_, C in enumerate(Cs):
                i = int(np.flatnonzero((J['gid'] == C['gid']) & (J['role'] == C['role']))[0])
                F = R.features(C, J, frames[C['gid']], static, pair, prior, K)
                row = dict(gid=int(C['gid']), i=i, F=F, top=R.topk(C, K), truth=int(C['truth']), ntop=len(C['top']))
                for k in ks:
                    row[f'v1_{k}'], row[f'acc_{k}'] = R.v1_at_k(J, i, C, k)
                rows.append(row)
                if (n_ + 1) % 50 == 0:
                    print(tag, cap, n_ + 1, f'{time.time() - t1:.0f}s', flush=True)
            res['rows'][(tag, cap)] = rows
            print(tag, cap, len(rows), f'{time.time() - t1:.0f}s', flush=True)
    with open(out, 'wb') as fh:
        pickle.dump(res, fh, protocol=4)
    print('done', f'{time.time() - t0:.0f}s')


def same(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and a.dtype == b.dtype and bool(np.array_equal(a, b, equal_nan=a.dtype.kind == 'f'))


def check(path, ref, out, kref=64):
    with open(path, 'rb') as fh:
        A = pickle.load(fh)
    with open(ref, 'rb') as fh:
        B = pickle.load(fh)
    r = dict(a=str(path), ref=str(ref), kref=kref, test=A['test'], train=A['train'],
             same_folds=A['test'] == B['test'] and A['train'] == B['train'],
             same_blocks=sorted(map(str, A['rows'])) == sorted(map(str, B['rows'])), blocks={})
    ok = r['same_folds'] and r['same_blocks']
    for key in B['rows']:
        ra, rb = A['rows'].get(key, []), B['rows'][key]
        bad = []
        if len(ra) != len(rb):
            bad.append(f'n {len(ra)} != {len(rb)}')
        for x, y in zip(ra, rb):
            for f in ('gid', 'i', 'truth', 'ntop', 'v1_32', 'acc_32', 'v1_64', 'acc_64'):
                if f in y and x[f] != y[f] and not (f == 'ntop'):
                    bad.append(f'gid {y["gid"]}: {f}')
            if not same(x['F'][:kref], y['F'][:kref]):
                bad.append(f'gid {y["gid"]}: F[:{kref}]')
            if not same(x['top'][:kref], y['top'][:kref]):
                bad.append(f'gid {y["gid"]}: top[:{kref}]')
        r['blocks'][str(key)] = dict(n=[len(ra), len(rb)], n_bad=len(bad), bad=bad[:20])
        ok &= not bad
    r['pass'] = bool(ok)
    Path(out).write_text(json.dumps(r, indent=1))
    print('check', 'PASS' if ok else 'FAIL', {k: v['n_bad'] for k, v in r['blocks'].items()})
    sys.exit(0 if ok else 1)


def main():
    if sys.argv[1] == 'check':
        check(sys.argv[2], sys.argv[3], sys.argv[4], int(arg('--kref', 64)))
        return
    cvfold(sys.argv[1], int(arg('--k', 256)), arg('--dev'), arg('--devtd'), arg('--out'))


if __name__ == '__main__':
    main()
