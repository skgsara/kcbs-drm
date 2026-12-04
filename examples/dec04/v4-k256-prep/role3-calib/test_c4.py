#!/usr/bin/env python3
"""Test of C3's picks file and C4's decoder path before the D8 model exists (job T4; development data only).

    python3 test_c4.py build      # calib_apply.build with the K=64 refit standing in for C256 -> PC/test/picks-refit.npz

The K=64 refit (work/v4-k64/analyse/model-k64-signed-nostatic.pkl) has v3's densities and prior, like C256, and its
K=256 role-3 fixups already exist (work/v4-k64/wider/fixup/, vb05 g95 and am02 g31). T4 then runs tie_audio_syn.py on
this file for a few groups that include the am02 tie groups (17, 18, 363, 364) and the two fixup groups. Nothing here
is a result of the round.
"""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calib_apply as CA  # noqa: E402

if __name__ == '__main__':
    assert sys.argv[1] == 'build'
    CA.FIXDIR = CA.ROOT/'work/v4-k64/wider/fixup'
    allR, checks, v3, mc = CA.build(CA.ROOT/'work/v4-k64/analyse/model-k64-signed-nostatic.pkl', fix=True)
    out = CA.PC/'test'
    out.mkdir(parents=True, exist_ok=True)
    print(CA.save(allR, out/'picks-refit.npz'))
    print({k: v for k, v in checks.items()})
