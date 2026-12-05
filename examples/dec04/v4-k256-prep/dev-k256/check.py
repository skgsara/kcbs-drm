#!/usr/bin/env python3
"""Light regression checks of line D (PLAN.md section 4). Each writes a JSON file and exits 1 if the check fails.

  check.py cands A.pkl REF.pkl OUT.json             A byte-identical to REF (SHA-256); else the per-field differences
  check.py npz A.npz REF.npz OUT.json               every non-x_ array of A equals REF's (same non-x_ key set, dtype,
                                                    shape, NaN == NaN)
  check.py prefix K256.npz REF.npz K OUT.json       the first K columns of top_keys / top_S / top_chain of every record of
                                                    K256 equal REF's (same gid/role order); also gid, role, t0, t1
  check.py pilot PILOT_DIR OUT.json                 D0: the three checks above against work/v4-k64/nullreg/after, and the
                                                    seconds per role (from the job log) -> CPU projection for D1-D4
"""
import hashlib
import json
from pathlib import Path
import pickle
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def eq(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.dtype != b.dtype or a.shape != b.shape:
        return False
    if a.dtype.kind in 'fc':
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def cmp_cands(a, ref):
    sa, sr = sha(a), sha(ref)
    r = dict(a=str(a), ref=str(ref), sha_a=sa, sha_ref=sr, byte_identical=sa == sr)
    if not r['byte_identical']:
        with open(a, 'rb') as fh:
            A = pickle.load(fh)
        with open(ref, 'rb') as fh:
            B = pickle.load(fh)
        bad = [] if len(A) == len(B) else [f'length {len(A)} != {len(B)}']
        for i, (x, y) in enumerate(zip(A, B)):
            if list(x) != list(y):
                bad.append(f'role {i}: keys differ')
                continue
            bad += [f'role {i} ({x["gid"]}, {x["role"]}): {k}' for k in x if not eq(x[k], y[k])]
        r['field_differences'] = bad[:50]
        r['n_field_differences'] = len(bad)
    r['pass'] = r['byte_identical']
    return r


def cmp_npz(a, ref):
    A, B = np.load(a), np.load(ref)
    ka = [k for k in A.files if not k.startswith('x_')]
    kb = [k for k in B.files if not k.startswith('x_')]
    unequal = [k for k in ka if k in kb and not eq(A[k], B[k])]
    r = dict(a=str(a), ref=str(ref), sha_a=sha(a), n_non_x=len(ka), only_a=[k for k in ka if k not in kb],
             only_ref=[k for k in kb if k not in ka], unequal=unequal)
    r['pass'] = not r['only_a'] and not r['only_ref'] and not unequal
    return r


def cmp_prefix(a, ref, K):
    A, B = np.load(a), np.load(ref)
    r = dict(a=str(a), ref=str(ref), K=int(K), n=[int(len(A['gid'])), int(len(B['gid']))])
    same = len(A['gid']) == len(B['gid'])
    for k in ('gid', 'role', 't0', 't1'):
        same &= eq(A[k], B[k]) if len(A['gid']) == len(B['gid']) else False
    r['records_aligned'] = bool(same)
    for k in ('top_keys', 'top_S', 'top_chain'):
        r[k] = bool(same and eq(A[k][:, :K], B[k][:, :K]))
    r['pass'] = all(r[k] for k in ('records_aligned', 'top_keys', 'top_S', 'top_chain'))
    return r


def pilot(d, out):
    d = Path(d)
    ref = ROOT/'work/v4-k64/nullreg/after'
    res = dict(cands=cmp_cands(d/'dev1246-e64-cands.pkl', ref/'dev1246-k64-cands.pkl'),
               npz=cmp_npz(d/'dev1246-e64.npz', ref/'dev1246-k64.npz'),
               prefix=cmp_prefix(d/'dev1246-k256.npz', ref/'dev1246-k64.npz', 64))
    J = np.load(d/'dev1246-k256.npz')
    res['roles'] = int(len(J['gid']))
    res['pass'] = all(res[k]['pass'] for k in ('cands', 'npz', 'prefix'))
    return res


def main():
    m = sys.argv[1]
    if m == 'cands':
        r, out = cmp_cands(*sys.argv[2:4]), sys.argv[4]
    elif m == 'npz':
        r, out = cmp_npz(*sys.argv[2:4]), sys.argv[4]
    elif m == 'prefix':
        r, out = cmp_prefix(sys.argv[2], sys.argv[3], int(sys.argv[4])), sys.argv[5]
    elif m == 'pilot':
        r, out = pilot(sys.argv[2], sys.argv[3]), sys.argv[3]
    else:
        raise SystemExit(__doc__)
    Path(out).write_text(json.dumps(r, indent=1))
    print(m, 'PASS' if r['pass'] else 'FAIL', json.dumps({k: v for k, v in r.items() if k in ('pass', 'byte_identical', 'unequal', 'only_a', 'only_ref', 'top_keys', 'records_aligned', 'roles')}))
    sys.exit(0 if r['pass'] else 1)


if __name__ == '__main__':
    main()
