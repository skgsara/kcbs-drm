#!/usr/bin/env python3
"""Regression of rerank_k.py against the frozen rerank.py on small DEV candidate sets (v4-k64 setup).

    python examples/dec03/v4-k64/rerank_regress.py DIR32 DIR64 OUTDIR [--signed] [--drop static]

DIR32 holds joint-<cap>-r1.npz / cands-<cap>-r1.pkl for both DEV captures from a K=32 run (here the exact K=32
emulation written by a K=64 lsf_joint_k.py run), DIR64 the same roles at K=64. Each step runs in its own process:
  frozen      examples/dec03/lsf-pair/rerank.py (imported read-only) with its module ROOT pointed at a scratch
              root OUTDIR/root, whose work/dec03-rerank holds copies of DIR32's files and whose work/devsets is a
              symlink to the real work/devsets: CV (OUT.json), fit (MODEL.pkl) and apply on the dev1246 run
  k32         rerank_k.py CV / fit / apply with --data DIR32 (native K=32 inputs)
  k32r        rerank_k.py with --k 32 --data DIR64 (K=64 inputs restricted to table ranks < 32)
  k64         rerank_k.py with --k 64 --data DIR64 (smoke test of a K=64 CV and fit)
and compares the CV JSONs (bytes and parsed), the model pickles (bytes) and the apply outputs (array by array).
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LSF = ROOT/'examples/dec03/lsf-pair'
CAPS = ('dev1246', 'dev0448')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(code, log):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    with open(log, 'w') as fh:
        r = subprocess.run(['nice', '-n', '19', sys.executable, '-c', code], cwd=ROOT, env=env, stdout=fh,
                           stderr=subprocess.STDOUT)
    if r.returncode:
        raise SystemExit(f'failed: see {log}')


def frozen_code(fake, argv):
    return (f"import sys; sys.dont_write_bytecode = True; from pathlib import Path; sys.path.insert(0, {str(LSF)!r}); "
            f"import rerank; rerank.ROOT = Path({str(fake)!r}); sys.argv = {argv!r}; rerank.main()")


def k_code(argv):
    return (f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(HERE)!r}); "
            f"import rerank_k; sys.argv = {argv!r}; rerank_k.main()")


def main():
    d32, d64, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
    opts = [x for x in sys.argv[4:]]
    out.mkdir(parents=True, exist_ok=True)
    fake = out/'root'
    (fake/'work/dec03-rerank').mkdir(parents=True, exist_ok=True)
    if not (fake/'work/devsets').exists():
        os.symlink(ROOT/'work/devsets', fake/'work/devsets')
    for cap in CAPS:
        for f in (f'joint-{cap}-r1.npz', f'cands-{cap}-r1.pkl'):
            shutil.copyfile(d32/f, fake/'work/dec03-rerank'/f)
    model = str(ROOT/'work/dec03-rerank/model-v3-signed-nostatic.pkl')
    src = str(ROOT/'work/devsets/dev1246.npz')
    steps = {
        'frozen': (lambda argv: frozen_code(fake, argv), [], fake/'work/dec03-rerank'),
        'k32': (k_code, ['--data', str(d32)], d32),
        'k32r': (k_code, ['--k', '32', '--data', str(d64)], d64),
        'k64': (k_code, ['--k', '64', '--data', str(d64)], d64),
    }
    res = {}
    for name, (code, extra, ddir) in steps.items():
        cv, fit, app = out/f'cv-{name}.json', out/f'model-{name}.pkl', out/f'apply-{name}.npz'
        run(code(['rerank.py', str(cv)] + opts + extra), out/f'cv-{name}.log')
        run(code(['rerank.py', 'fit', str(fit)] + opts + extra), out/f'fit-{name}.log')
        kk = [a for a in extra if a != '--data' and not a.startswith('/')]
        run(code(['rerank.py', 'apply', model, 'dev', src, str(ddir/'joint-dev1246-r1.npz'),
                  str(ddir/'cands-dev1246-r1.pkl'), str(app)] + kk), out/f'apply-{name}.log')
        res[name] = dict(cv_sha=sha(cv), model_sha=sha(fit), apply_sha=sha(app))
    ref = json.loads((out/'cv-frozen.json').read_text())
    A = np.load(out/'apply-frozen.npz')
    cmp = {}
    for name in ('k32', 'k32r'):
        B = np.load(out/f'apply-{name}.npz')
        keys = ('k0', 'k1', 'conf', 'v1_k0', 'v1_k1', 'gid', 'role', 't0', 't1')
        cmp[name] = dict(cv_bytes_equal=res[name]['cv_sha'] == res['frozen']['cv_sha'],
                         cv_parsed_equal=json.loads((out/f'cv-{name}.json').read_text()) == ref,
                         model_bytes_equal=res[name]['model_sha'] == res['frozen']['model_sha'],
                         apply_bytes_equal=res[name]['apply_sha'] == res['frozen']['apply_sha'],
                         apply_pick_arrays_equal={k: bool(np.array_equal(A[k], B[k], equal_nan=A[k].dtype.kind == 'f'))
                                                  for k in keys})
    k64 = json.loads((out/'cv-k64.json').read_text())
    summary = dict(steps=res, compare_to_frozen=cmp,
                   cv_pooled={n: json.loads((out/f'cv-{n}.json').read_text())['pooled'] for n in steps})
    (out/'rerank_regress.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(dict(compare_to_frozen=cmp, cv_pooled=summary['cv_pooled'], k64_truth_in_top=k64['pooled']['truth_in_top']), indent=1))


if __name__ == '__main__':
    main()
