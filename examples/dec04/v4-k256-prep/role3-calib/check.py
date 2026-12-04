#!/usr/bin/env python3
"""Regression checks of line C's search jobs (PLAN.md section 6, C0-C2). Light (no decoder). Exit 1 on a failed check.

    python3 check.py c0 OUT.json          # C0: synr1 smoke, K=256 with K=32 emulated, against a direct K=32 run
    python3 check.py synr1 SET OUT.json   # C1/C2: the 250-group synr1 run of SET

C0 (PLAN.md): rc 0 (the job's steps ran in order); the truth is (ks[11], ks[12]); y_F is 256 x 7; every array of
synr1-vb05-e32.npz except the y_F that lsf_joint_w.py adds equals synr1-vb05-k32.npz's, bit for bit (NaN == NaN).
Also: the e32 file's y_F is the first 32 rows of the K=256 file's y_F; the in-run utilities x_top_util equal y_F @ w(v3).
C1/C2: the same structural checks on the full run, plus: its first 3 groups' records equal the smoke run's (vb05).
"""
import json
from pathlib import Path
import pickle
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PC = ROOT/'work/v4-k256-prep/role3-calib'
V3 = ROOT/'work/dec03-rerank/model-v3-signed-nostatic.pkl'
SYN = {'vb05': ROOT/'work/syn/vb05/syn.npz', 'am02': ROOT/'work/syn/am02/syn.npz'}


def eq(a, b):
    if a.shape != b.shape:
        return False
    if a.dtype.kind == 'f' and b.dtype.kind == 'f':
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def structure(J, E, s, K=256, KE=32):
    ks = np.load(SYN[s])['ks']
    w = pickle.load(open(V3, 'rb'))['w']
    g = J['gid'].astype(int)
    out = dict(records=int(len(g)), groups=int(len(np.unique(g))), roles=sorted(set(int(x) for x in J['role'])))
    out['truth_is_ks11_ks12'] = bool((J['t0'] == ks[g, 11]).all() and (J['t1'] == ks[g, 12]).all())
    out['y_F_shape'] = list(J['y_F'].shape)
    out['y_F_ok'] = J['y_F'].shape[1:] == (K, 7)
    out['y_F_finite'] = bool(np.isfinite(J['y_F']).all())
    util = np.einsum('nkf,f->nk', J['y_F'], w)
    out['max_abs_util_minus_y_F_w'] = float(np.nanmax(np.abs(util - J['x_top_util'][:, :K])))
    out['x_e_src_all_0'] = bool((J['x_e_src'] == 0).all())
    out['x_e_matches_emulate_out'] = bool(
        (J['gid'] == E['gid']).all() and (J['x_e_k0'] == E['k0']).all() and (J['x_e_k1'] == E['k1']).all()
        and eq(J['x_e_conf'], E['conf']) and (J['x_e_v1_k0'] == E['v1_k0']).all()
        and (J['x_e_v1_k1'] == E['v1_k1']).all() and (J['x_e_truth_in_top'] == E['truth_in_top']).all())
    out['x_e_F_is_first_rows_of_y_F'] = bool(eq(J['x_e_F'], J['y_F'][:, :KE]))
    out['e_y_F_is_first_rows_of_y_F'] = bool(eq(E['y_F'], J['y_F'][:, :KE]))
    out['top_keys_prefix_equal'] = bool(eq(E['top_keys'][:, :KE], J['top_keys'][:, :KE]))
    out['truth_in_top'] = {KE: int(E['truth_in_top'].sum()), K: int(J['truth_in_top'].sum())}
    ok = (out['truth_is_ks11_ks12'] and out['y_F_ok'] and out['y_F_finite'] and out['max_abs_util_minus_y_F_w'] < 1e-9
          and out['x_e_src_all_0'] and out['x_e_matches_emulate_out'] and out['x_e_F_is_first_rows_of_y_F']
          and out['e_y_F_is_first_rows_of_y_F'] and out['top_keys_prefix_equal'] and out['roles'] == [1])
    return out, ok


def main():
    mode = sys.argv[1]
    if mode == 'c0':
        S = PC/'smoke'
        J, E, D = (np.load(S/f) for f in ('synr1-vb05.npz', 'synr1-vb05-e32.npz', 'synr1-vb05-k32.npz'))
        res, ok = structure(J, E, 'vb05')
        fe, fd = sorted(f for f in E.files if f != 'y_F'), sorted(D.files)
        res['e32_fields_equal_k32_fields'] = fe == fd
        res['e32_arrays_differ_from_k32'] = [f for f in fd if f in E.files and not eq(E[f], D[f])]
        res['k32_has_no_x_fields'] = not any(f.startswith('x_') for f in D.files)
        ok = ok and res['e32_fields_equal_k32_fields'] and not res['e32_arrays_differ_from_k32'] and res['k32_has_no_x_fields']
        out = Path(sys.argv[2])
    else:
        s = sys.argv[2]
        o = PC/'synr1'/s
        J, E = np.load(o/'joint256.npz'), np.load(o/'joint32e.npz')
        res, ok = structure(J, E, s)
        if s == 'vb05':
            Sm = np.load(PC/'smoke/synr1-vb05.npz')
            n = len(Sm['gid'])
            res['first_records_equal_smoke'] = all(eq(J[f][:n], Sm[f]) for f in Sm.files) and \
                sorted(J.files) == sorted(Sm.files)
            ok = ok and res['first_records_equal_smoke']
        out = Path(sys.argv[3])
    res['pass'] = bool(ok)
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
