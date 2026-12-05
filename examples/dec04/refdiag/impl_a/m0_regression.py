#!/usr/bin/env python3
"""M0: re-run the registered reference check (amend2/ref_check.check) on the three failed runs and compare
with the registered ref_check.json. Writes work/refdiag/a/m0.json (and the full re-run outputs in m0/)."""
import json
import os

from common import CAP, FAILED, KEYED, OUT, ROOT, save
from ref_check import check

REGISTERED = {'s2_edo_222046Z': (0.093, 0.087), 's4_jl1edu_102501Z': (0.058, 0.056), 's4_edo_102501Z': (0.098, 0.087)}


def main():
    os.chdir(ROOT)   # the registered outputs use repository-relative paths
    (OUT/'m0').mkdir(parents=True, exist_ok=True)
    res = {}
    for key, d in FAILED.items():
        k = KEYED[key]
        keyed = CAP/d/f'keyed-{k["stamp"]}'
        centre = float((CAP/d/'centre.txt').read_text())
        new = check(str(keyed.relative_to(ROOT)), str((CAP/d/'am.wav').relative_to(ROOT)), centre)
        (OUT/'m0'/f'ref_check_{key}.json').write_text(json.dumps(new, indent=1) + '\n')
        old = json.loads((CAP/d/'ref_check.json').read_text())
        diffs = {f: abs(new['coarse'][f] - old['coarse'][f]) for f in ('correlation', 'runner_up_beyond_0p5s',
                                                                       'offset_s', 'runner_up_offset_s')}
        diffs.update({f'primary {w}': abs(new['primary_window_correlation'][w] - old['primary_window_correlation'][w])
                      for w in old['primary_window_correlation']})
        same_windows = new['primary'] == [tuple(p) for p in old['primary']] or \
            [list(p) for p in new['primary']] == old['primary']
        same_windows &= [list(p) for p in new['secondary']] == old['secondary']
        exp_peak, exp_runner = REGISTERED[key]
        res[key] = dict(
            eval_dir=d, centre_s=centre, n_secondary=len(new['secondary']), n_primary=len(new['primary']),
            registered=old['coarse'], rerun=new['coarse'],
            registered_primary=old['primary_window_correlation'], rerun_primary=new['primary_window_correlation'],
            max_abs_difference=max(diffs.values()), same_windows=bool(same_windows),
            matches_quoted=bool(round(new['coarse']['correlation'], 3) == exp_peak and
                                round(new['coarse']['runner_up_beyond_0p5s'], 3) == exp_runner),
            passed=new['passed'], reasons=new['reasons'])
    out = dict(runs=res, all_reproduced=all(r['max_abs_difference'] < 1e-9 and r['same_windows'] and r['matches_quoted']
                                            for r in res.values()))
    save('m0.json', out)
    print(json.dumps({k: (round(v['rerun']['correlation'], 4), round(v['rerun']['runner_up_beyond_0p5s'], 4),
                          v['max_abs_difference']) for k, v in res.items()}), out['all_reproduced'])


if __name__ == '__main__':
    main()
