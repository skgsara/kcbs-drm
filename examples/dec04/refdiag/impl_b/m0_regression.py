#!/usr/bin/env python3
"""M0: re-run the registered reference check (examples/dec03/capture/amend2/ref_check.py, unchanged) on the
three failed runs and compare with the registered ref_check.json files.

    nice -n 19 python3 examples/dec04/refdiag/impl_b/m0_regression.py

Run from the repository root. Outputs go to work/refdiag/b/m0/; a summary is printed and written to
work/refdiag/b/m0/m0_summary.json.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT/'work/refdiag/b/m0'
RUNS = [
    ('s2_edo_222046Z', 'work/cap-dec03/eval-s2-edo'),
    ('s4_jl1edu_102501Z', 'work/cap-dec03/eval-s4'),
    ('s4_edo_102501Z', 'work/cap-dec03/eval-s4-edo'),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    ok = True
    for name, d in RUNS:
        reg = json.loads((ROOT/d/'ref_check.json').read_text())
        centre = (ROOT/d/'centre.txt').read_text().strip()
        out = OUT/f'{name}.json'
        proc = subprocess.run([sys.executable, 'examples/dec03/capture/amend2/ref_check.py', reg['keyed'], reg['am'],
                               centre, str(out)], cwd=ROOT, capture_output=True, text=True)
        new = json.loads(out.read_text())
        nums = [(new['coarse'][k], reg['coarse'][k]) for k in reg['coarse']] + \
            [(new['primary_window_correlation'][k], reg['primary_window_correlation'][k])
             for k in reg['primary_window_correlation']]
        maxdiff = max(abs(a - b) for a, b in nums)
        same = dict(
            centre=float(centre) == reg['centre_s'],
            primary=new['primary'] == reg['primary'], secondary=new['secondary'] == reg['secondary'],
            coarse_and_windows_within_1e9=maxdiff < 1e-9,
            coarse_and_windows_bit_identical=maxdiff == 0,
            passed=new['passed'] == reg['passed'], reasons=new['reasons'] == reg['reasons'])
        ok &= all(v for k, v in same.items() if k != 'coarse_and_windows_bit_identical')
        summary[name] = dict(keyed=reg['keyed'], am=reg['am'], centre_s=float(centre), exit_code=proc.returncode,
                             registered=dict(peak=reg['coarse']['correlation'], runner_up=reg['coarse']['runner_up_beyond_0p5s'],
                                             grid_offset_s=reg['coarse']['grid_offset_s'],
                                             runner_up_offset_s=reg['coarse']['runner_up_offset_s'],
                                             primary_windows=reg['primary_window_correlation']),
                             rerun=dict(peak=new['coarse']['correlation'], runner_up=new['coarse']['runner_up_beyond_0p5s'],
                                        grid_offset_s=new['coarse']['grid_offset_s'],
                                        runner_up_offset_s=new['coarse']['runner_up_offset_s'],
                                        primary_windows=new['primary_window_correlation']),
                             n_secondary=len(new['secondary']), max_abs_numeric_difference=maxdiff,
                             checks=same)
        print(name, json.dumps(summary[name]['rerun']), f'maxdiff {maxdiff:.2e}', same, flush=True)
    summary['all_agree_within_1e9'] = bool(ok)
    (OUT/'m0_summary.json').write_text(json.dumps(summary, indent=1) + '\n')
    print('all agree within 1e-9', ok)


if __name__ == '__main__':
    main()
