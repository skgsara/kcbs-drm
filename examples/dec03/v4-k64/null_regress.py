#!/usr/bin/env python3
"""Regression and emulation-exactness checks of lsf_joint_k.py's null options (v4 measure phase, light).

    python3 examples/dec03/v4-k64/null_regress.py OUT.json

Reads the outputs of measure_run.py's null_regression jobs (work/v4-k64/nullreg/) and checks:
  off    with no null option the file's output is byte-identical to the output of the file before the change
         (work/v4-k64/nullreg/before/, made with lsf_joint_k.py sha256 6e6456ed...): vb05 10 groups roles 2,3 K=64
         --emulate-k 32 with the v3 re-ranker, and dev1246 role 1 20 groups K=64 --emulate-k 32 (npz and cands, both K).
  emu    in each null mode the K=32 result written by a K=64 --emulate-k 32 run is byte-identical to a separate
         --chain-k 32 --no-extra run (td on role 3 of vb05; td on DEV role 1; rm on role 3 of vb05).
  track  the cross-role K' track: K=4 --emulate-k 1 against a real K=1 run, 40 vb05 groups, the null on roles 2 and 3
         (td and rm); reports how many roles took the K' track (x_e_src == 1).
  sanity truth-deleted roles never pick the truth and never have it in the top-K; x_td_full_eq_* are 0.
"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from compare_runs import cmp_cands, cmp_npz  # noqa: E402

R = ROOT/'work/v4-k64/nullreg'


def pair(kind, a, b):
    a, b = str(a), str(b)
    r = cmp_npz(a, b) if kind == 'npz' else cmp_cands(a, b)
    ident = r['byte_identical']
    return dict(kind=kind, a=str(Path(a).relative_to(ROOT)), b=str(Path(b).relative_to(ROOT)), byte_identical=ident,
                all_equal=r.get('all_equal', r.get('all_common_equal')), sha_a=r.get('sha_a'), sha_b=r.get('sha_b'), detail=r)


def main():
    out = {}
    B, A = R/'before', R/'after'
    out['off'] = [pair(k, B/f, A/f) for f, k in (('vb05-k64.npz', 'npz'), ('vb05-k64-cands.pkl', 'cands'),
                                                ('vb05-k32.npz', 'npz'), ('vb05-k32-cands.pkl', 'cands'),
                                                ('dev1246-k64.npz', 'npz'), ('dev1246-k64-cands.pkl', 'cands'),
                                                ('dev1246-k32.npz', 'npz'), ('dev1246-k32-cands.pkl', 'cands'))]
    out['emu'] = []
    for t in ('emu-td3-vb05', 'emu-td-dev', 'emu-rm3-vb05'):
        out['emu'] += [pair('npz', R/f'{t}-k64-e32.npz', R/f'{t}-k32.npz'),
                       pair('cands', R/f'{t}-k64-e32-cands.pkl', R/f'{t}-k32-cands.pkl')]
    out['track'] = []
    for t in ('track-td', 'track-rm'):
        J = np.load(R/f'{t}-k4.npz')
        out['track'] += [pair('npz', R/f'{t}-k4-e1.npz', R/f'{t}-k1.npz'),
                         pair('cands', R/f'{t}-k4-e1-cands.pkl', R/f'{t}-k1-cands.pkl')]
        out['track'][-1]['roles_on_kprime_track'] = int((J['x_e_src'] == 1).sum())
        out['track'][-1]['roles'] = int(len(J['gid']))
    san = {}
    for t in ('emu-td3-vb05-k64', 'emu-td-dev-k64', 'track-td-k4'):
        J = np.load(R/f'{t}.npz')
        m = J['x_null'] == 1
        san[t] = dict(td_roles=int(m.sum()),
                      pick_is_truth=int(((J['k0'] == J['t0']) & (J['k1'] == J['t1']) & m).sum()),
                      v1_pick_is_truth=int(((J['v1_k0'] == J['t0']) & (J['v1_k1'] == J['t1']) & m).sum()),
                      truth_in_top=int((J['truth_in_top'].astype(bool) & m).sum()),
                      full_eq_slots=int(J['x_td_full_eq_slots'][m].sum()), full_eq_all=int(J['x_td_full_eq_all'][m].sum()),
                      removed_not_full_eq_slots=J['x_td_removed_not_full_eq_slots'][m].tolist(),
                      removed_not_full_eq_all=J['x_td_removed_not_full_eq_all'][m].tolist(),
                      n_equiv=J['x_td_n_equiv'][m].tolist(), n_equiv_r1=J['x_td_n_equiv_r1'][m].tolist(),
                      n_flagdiff=J['x_td_n_flagdiff'][m].tolist())
    out['sanity'] = san
    ok = all(p['byte_identical'] for g in ('off', 'emu', 'track') for p in out[g])
    ok &= all(v['pick_is_truth'] == 0 and v['truth_in_top'] == 0 and v['v1_pick_is_truth'] == 0 for v in san.values())
    out['pass'] = bool(ok)
    with open(sys.argv[1], 'w') as fh:
        json.dump(out, fh, indent=1, default=lambda x: x.item() if hasattr(x, 'item') else str(x))
    for g in ('off', 'emu', 'track'):
        for p in out[g]:
            extra = f"  (K' track roles {p['roles_on_kprime_track']} of {p['roles']})" if 'roles_on_kprime_track' in p else ''
            print(f"{g:5s} {p['kind']:5s} {p['a']}  vs  {p['b']}: byte-identical {p['byte_identical']}  all equal {p['all_equal']}{extra}")
    for t, v in san.items():
        print(f"sanity {t}: td roles {v['td_roles']}  pick==truth {v['pick_is_truth']}  v1 pick==truth {v['v1_pick_is_truth']}"
              f"  truth in top {v['truth_in_top']}  full-decode equal (slots/all) {v['full_eq_slots']}/{v['full_eq_all']}"
              f"  removed keys per role {v['n_equiv']}  removed-but-full-decode-differs (slots) {v['removed_not_full_eq_slots']}")
    print('PASS' if ok else 'FAIL')


if __name__ == '__main__':
    main()
