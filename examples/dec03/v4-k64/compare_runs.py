#!/usr/bin/env python3
"""Array-by-array comparison of lsf_joint(_k).py outputs (v4-k64 regression).

    python examples/dec03/v4-k64/compare_runs.py npz A.npz B.npz [--json OUT.json]
    python examples/dec03/v4-k64/compare_runs.py cands A.pkl B.pkl [--json OUT.json]
    python examples/dec03/v4-k64/compare_runs.py offline K64.npz K32.npz [--k 32] [--json OUT.json]

npz: every array of the union of keys: present in each, dtype, shape, and exact equality (NaN == NaN, same
     dtype and shape required), plus both files' SHA-256 and whether the files are byte-identical.
cands: the --save-cands pickles: same number of roles, and per role every field exactly equal; file SHA-256.
offline: the K=32 picks re-derived from a K=64 run's saved arrays alone, restricted to table ranks < k
     (v1 pick argsort(-top_chain[:k])[0]; re-ranker pick argmax and softmax of x_top_util[:k]; truth in top k
     from x_truth_rank < k), against a real K=32 run, for the roles whose group state is the same in both runs
     (x_e_src == 0 when present, else every role before the first role whose pick differs in the group).
"""
import hashlib
import json
import pickle
import sys

import numpy as np


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def eq(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.dtype != b.dtype or a.shape != b.shape:
        return False
    if a.dtype.kind in 'fc':
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def cmp_npz(pa, pb):
    A, B = np.load(pa), np.load(pb)
    keys = list(A.files) + [k for k in B.files if k not in A.files]
    arrays = {}
    for k in keys:
        r = dict(in_a=k in A.files, in_b=k in B.files)
        if r['in_a']:
            r['dtype_a'], r['shape_a'] = str(A[k].dtype), list(A[k].shape)
        if r['in_b']:
            r['dtype_b'], r['shape_b'] = str(B[k].dtype), list(B[k].shape)
        r['equal'] = eq(A[k], B[k]) if r['in_a'] and r['in_b'] else None
        arrays[k] = r
    common = [k for k in keys if arrays[k]['in_a'] and arrays[k]['in_b']]
    return dict(a=pa, b=pb, sha_a=sha(pa), sha_b=sha(pb), byte_identical=sha(pa) == sha(pb),
                n_common=len(common), all_common_equal=all(arrays[k]['equal'] for k in common),
                only_a=[k for k in keys if not arrays[k]['in_b']], only_b=[k for k in keys if not arrays[k]['in_a']],
                arrays=arrays)


def cmp_cands(pa, pb):
    with open(pa, 'rb') as fh:
        A = pickle.load(fh)
    with open(pb, 'rb') as fh:
        B = pickle.load(fh)
    bad = []
    if len(A) != len(B):
        bad.append(f'length {len(A)} != {len(B)}')
    for i, (x, y) in enumerate(zip(A, B)):
        if list(x) != list(y):
            bad.append(f'role {i}: keys differ')
            continue
        for k in x:
            if not eq(x[k], y[k]):
                bad.append(f'role {i} ({x["gid"]}, {x["role"]}): {k}')
    return dict(a=pa, b=pb, sha_a=sha(pa), sha_b=sha(pb), byte_identical=sha(pa) == sha(pb), n_roles=[len(A), len(B)],
                all_equal=not bad, differences=bad[:50])


def offline(p64, p32, k=32):
    A, B = np.load(p64), np.load(p32)
    n = len(A['gid'])
    assert n == len(B['gid']) and (A['gid'] == B['gid']).all() and (A['role'] == B['role']).all()
    if 'x_e_src' in A.files:
        same = A['x_e_src'] == 0
    else:
        same = np.ones(n, bool)
        for g in np.unique(A['gid']):
            ix = np.flatnonzero(A['gid'] == g)
            for j, i in enumerate(ix):
                if (A['k0'][i], A['k1'][i]) != (B['k0'][i], B['k1'][i]):
                    same[ix[j + 1:]] = False
                    break
    res = dict(n=n, n_same_state=int(same.sum()), mismatch={})
    rer = np.isfinite(A['x_top_util'][:, 0]).any()
    for i in np.flatnonzero(same):
        tk = A['top_keys'][i][:k]
        chk = {}
        chk['top_keys'] = eq(tk, B['top_keys'][i][:k])
        chk['top_S'] = eq(A['top_S'][i][:k], B['top_S'][i][:k])
        chk['top_chain'] = eq(A['top_chain'][i][:k], B['top_chain'][i][:k])
        oc = np.argsort(-A['top_chain'][i][:k])
        v1 = int(tk[oc[0]])
        chk['v1'] = v1 == (int(B['v1_k0'][i]) << 8 | int(B['v1_k1'][i]))
        ch = A['top_chain'][i][:k]
        chk['chain_margin'] = eq(ch[oc[0]] - ch[oc[1]] if len(oc) > 1 else np.inf, B['chain_margin'][i])
        if rer:
            s = A['x_top_util'][i][:k]
            p = np.exp(s - s.max())
            p = p/p.sum()
            b = int(np.argmax(p))
            chk['pick'] = int(tk[b]) == (int(B['k0'][i]) << 8 | int(B['k1'][i]))
            chk['conf'] = eq(p[b], B['conf'][i])
            chk['conf_close'] = bool(abs(p[b] - B['conf'][i]) <= 1e-12)
        else:
            chk['pick'] = v1 == (int(B['k0'][i]) << 8 | int(B['k1'][i]))
        chk['truth_in_top'] = bool(A['x_truth_rank'][i] < k) == bool(B['truth_in_top'][i])
        for c, ok in chk.items():
            if not ok:
                res['mismatch'].setdefault(c, []).append(int(i))
    res['all_equal'] = not any(c for c in res['mismatch'] if c != 'conf') and not res['mismatch'].get('conf')
    res['all_equal_but_conf_bits'] = not any(c for c in res['mismatch'] if c != 'conf')
    return res


def main():
    mode, a, b = sys.argv[1:4]
    if mode == 'npz':
        r = cmp_npz(a, b)
    elif mode == 'cands':
        r = cmp_cands(a, b)
    else:
        k = int(sys.argv[sys.argv.index('--k') + 1]) if '--k' in sys.argv else 32
        r = offline(a, b, k)
    short = {k: v for k, v in r.items() if k != 'arrays'}
    if 'arrays' in r:
        short['unequal'] = [k for k, v in r['arrays'].items() if v['equal'] is False]
    print(json.dumps(short, indent=1))
    if '--json' in sys.argv:
        with open(sys.argv[sys.argv.index('--json') + 1], 'w') as fh:
            json.dump(r, fh, indent=1)


if __name__ == '__main__':
    main()
