"""Verifier: plan.py was last modified (19:16:47) about 45 s after the evaluation plan run started (~19:16:02,
from plan_eval.json 'seconds' and its mtime).  Check that the CURRENT plan.py reproduces the cached evaluation
plan bit-for-bit on two sources (all arrays: classes, every draw, |x|-change flags).

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-value/verify/plan_repro.py

Imports the study's plan.plan_stream read-only (no file is written by the import or the call).
Writes verify/results/plan_repro.json.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
V = Path(__file__).resolve().parent
S = V.parent
sys.path.insert(0, str(S / 'scripts'))
import numpy as np  # noqa: E402
from plan import plan_stream  # noqa: E402
from common import TcxPool, load_stream  # noqa: E402


def main():
    out = {}
    with TcxPool(2) as pool:
        for name in ('nov27-programme', 'librosa-brahms'):
            frames, _ = load_stream(name)
            o, info = plan_stream(pool, frames, name, roles9=[0, 1, 2, 3], roles10=[0, 1, 2])
            z = np.load(S / 'cache' / f'plan_{name}.npz')
            diff = [k for k in z.files if not np.array_equal(np.asarray(o[k]), z[k])]
            out[name] = dict(arrays_compared=len(z.files), arrays_differing=diff)
            print(name, out[name], flush=True)
    (V / 'results' / 'plan_repro.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
