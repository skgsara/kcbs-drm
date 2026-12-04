#!/usr/bin/env python3
"""v4-k64 wider phase (development data only): lsf_joint_k.py with the re-ranker feature matrices saved.

    python3 examples/dec03/v4-k64/lsf_joint_w.py <lsf_joint_k.py arguments, with --rerank MODEL>

lsf_joint_k.py is imported, not modified, and its main() runs unchanged. Three module functions are wrapped:
pick_from (to keep a copy of the feature matrix it is given), solve_role (to attach that copy to the role's
records) and emu_fields (to carry the K' features into the main record). Nothing the search computes changes;
the only difference in the outputs is two extra fields:

  y_F     (K, 7) per record of the main output: the re-ranker features (rerank_k.FEATS order) of the role's K
          candidates in table-rank order, exactly the matrix the in-run model scored (F @ w = x_top_util).
          In the --emulate-out file: the K' run's features (K' rows).
  x_e_F   (K', 7) per record of the main output (with --emulate-k): the features of the K' run's candidates,
          i.e. the first K' rows of y_F when x_e_src = 0, the K' track's own features when x_e_src = 1.

Any model with the same densities and prior (the K=64 refit shares v3's) is then applied offline as softmax(F @ w).
"""
from pathlib import Path
import sys

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import lsf_joint_k as L  # noqa: E402

_pick, _solve, _emu = L.pick_from, L.solve_role, L.emu_fields
_stash = []


def pick_from(top, chain, S_top, combine_w, F, model, k):
    if F is not None:
        _stash.append((int(k), np.array(F[:k], np.float64, copy=True)))
    return _pick(top, chain, S_top, combine_w, F, model, k)


def solve_role(G, fr, good, r, a, K, scales, model, emulate_k=0, null_mode=None):
    _stash.clear()
    out = _solve(G, fr, good, r, a, K, scales, model, emulate_k, null_mode)
    if out is None:
        return out
    assert model is not None and K, 'lsf_joint_w.py needs --rerank and --chain-k > 0'
    st = list(_stash)
    assert len(st) == (2 if 'rec_e' in out else 1) and st[0][0] == K == len(st[0][1]), [s[0] for s in st]
    out['rec']['y_F'] = st[0][1]
    if 'rec_e' in out:
        assert st[1][0] == emulate_k and np.array_equal(st[1][1], st[0][1][:emulate_k])
        out['rec_e']['y_F'] = st[1][1]
    return out


def emu_fields(rec_e, src):
    d = _emu(rec_e, src)
    d['x_e_F'] = rec_e['y_F']
    return d


L.pick_from, L.solve_role, L.emu_fields = pick_from, solve_role, emu_fields

if __name__ == '__main__':
    L.main()
