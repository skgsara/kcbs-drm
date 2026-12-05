#!/usr/bin/env python3
"""Job definitions of line C (PLAN.md section 6: prerequisite 3, the role-3 calibration of the DEV proxy), reloaded by
calib_run.py's queue every 10 s, so that a job can be added once its code exists and has passed its light tests.
Development data only: the synthetic sets vb05 and am02 (work/syn/), groups 0-249, and the existing v4-k64 outputs.

Outputs under work/v4-k256-prep/role3-calib/ (PC below). PLAN.md writes $P/synr1, $P/calib, $P/ties, $P/listen; this
role's outputs are kept in the role3-calib subdirectory instead (the role's assignment), with the same layout below it.
"""
PC = 'work/v4-k256-prep/role3-calib'
LSFK = 'examples/dec03/v4-k64/lsf_joint_k.py'
LSFW = 'examples/dec03/v4-k64/lsf_joint_w.py'
V3 = 'work/dec03-rerank/model-v3-signed-nostatic.pkl'
CODE = 'examples/dec04/v4-k256-prep/role3-calib'
LSF_CODE = [LSFK, LSFW, 'examples/dec03/v4-k64/rerank_k.py', 'examples/dec03/lsf-pair/lsf_solve.py',
            'examples/dec03/lsf-pair/lsf_sweep.py']
# line D's D8 model (PLAN.md $P/model/...; line D keeps its outputs in work/v4-k256-prep/dev-k256/)
C256 = 'work/v4-k256-prep/dev-k256/model/model-k256-signed-nostatic.pkl'
D9 = 'work/v4-k256-prep/dev-k256/dev/report.json'
SYN = {'vb05': 'work/syn/vb05/syn.npz', 'am02': 'work/syn/am02/syn.npz'}


def synr1_job(name, s, needs):
    o = f'{PC}/synr1/{s}'
    cmd = ['python3', LSFW, 'synr1', SYN[s], f'{o}/joint256.npz', '--roles', '1', '--skip', '0', '--groups', '250',
           '--rerank', V3, '--chain-k', '256', '--emulate-k', '32', '--emulate-out', f'{o}/joint32e.npz']
    return dict(name=name, needs=needs,
                steps=[cmd, ['python3', f'{CODE}/check.py', 'synr1', s, f'{o}/check.json']],
                inputs=[SYN[s], V3, 'work/devsets/devvals.npz'] + LSF_CODE,
                outputs=[f'{o}/joint256.npz', f'{o}/joint32e.npz', f'{o}/check.json'])


def jobs():
    S = f'{PC}/smoke'
    J = [dict(name='C0', needs=[],
              steps=[['python3', LSFW, 'synr1', SYN['vb05'], f'{S}/synr1-vb05.npz', '--roles', '1', '--skip', '0',
                      '--groups', '3', '--rerank', V3, '--chain-k', '256', '--emulate-k', '32', '--emulate-out',
                      f'{S}/synr1-vb05-e32.npz'],
                     ['python3', LSFK, 'synr1', SYN['vb05'], f'{S}/synr1-vb05-k32.npz', '--roles', '1', '--skip', '0',
                      '--groups', '3', '--rerank', V3, '--chain-k', '32', '--no-extra'],
                     ['python3', f'{CODE}/check.py', 'c0', f'{S}/check.json']],
              inputs=[SYN['vb05'], V3, 'work/devsets/devvals.npz'] + LSF_CODE,
              outputs=[f'{S}/synr1-vb05.npz', f'{S}/synr1-vb05-e32.npz', f'{S}/synr1-vb05-k32.npz', f'{S}/check.json'])]
    J += [synr1_job('C1', 'vb05', ['C0']), synr1_job('C2', 'am02', ['C0'])]
    T = f'{PC}/test'
    J.append(dict(name='T4', needs=['C1', 'C2'],      # test of C3's picks file and C4's decoder path (K=64 refit stand-in)
                  steps=[['python3', f'{CODE}/test_c4.py', 'build'],
                         ['python3', f'{CODE}/tie_audio_syn.py', '--picks', f'{T}/picks-refit.npz',
                          '--gids', '0,1,2,3,4,5,17,18,31,95,363,364', '--out', f'{T}/ties-test.json']],
                  inputs=['work/v4-k64/analyse/model-k64-signed-nostatic.pkl', f'{PC}/synr1/vb05/joint256.npz',
                          f'{PC}/synr1/am02/joint256.npz'],
                  outputs=[f'{T}/picks-refit.npz', f'{T}/ties-test.json', f'{T}/ties-test.npz']))
    J.append(dict(name='C3', needs=['C1', 'C2', 'T4'],
                  steps=[['python3', f'{CODE}/calib_apply.py', 'apply', '--model', C256],
                         ['python3', f'{CODE}/calib_apply.py', 'fixups', '--model', C256],
                         ['python3', f'{CODE}/calib_apply.py', 'exact', '--model', C256],
                         ['python3', f'{CODE}/calib_apply.py', 'finish', '--model', C256]],
                  inputs=[C256, V3, f'{PC}/synr1/vb05/joint256.npz', f'{PC}/synr1/am02/joint256.npz'] + LSF_CODE,
                  outputs=[f'{PC}/calib/fixup-list.json', f'{PC}/calib/picks.npz', f'{PC}/calib/apply.json']))
    J.append(dict(name='C4', needs=['C3'],
                  steps=[['python3', f'{CODE}/tie_audio_syn.py', '--out', f'{PC}/ties/syn.json']],
                  inputs=[f'{PC}/calib/picks.npz'] + LSF_CODE,
                  outputs=[f'{PC}/ties/syn.json', f'{PC}/ties/syn.npz']))
    J.append(dict(name='C5', needs=['C3'],
                  steps=[['python3', f'{CODE}/listen_run.py', '--d9', D9]],
                  inputs=[f'{PC}/calib/picks.npz', D9, 'examples/dec03/syn/syn_listen.py',
                          'examples/dec03/v4-k64/analyse.py'],
                  outputs=[f'{PC}/listen/{s}-{t}/scores.json' for s in SYN for t in ('k32-v3', 'k256-c256')]))
    # C6 needs only C4 here: C5 needs D9 (C256's DEV threshold), which does not exist (line D stopped at D8); without
    # D9, calib_analyse.py reports G3/G4 as not evaluable and skips the eSTOI section (NOTES.md, 18:35).
    J.append(dict(name='C6', needs=['C4'],
                  steps=[['python3', f'{CODE}/calib_analyse.py', '--d9', D9, '--out', f'{PC}/calib/report.json']],
                  inputs=[f'{PC}/calib/picks.npz', f'{PC}/ties/syn.npz', D9],
                  outputs=[f'{PC}/calib/report.json']))
    # Descriptive additions after D8's failure (NOTES.md 19:05): C5d = listen_run.py without D9 (C256 at 0.7, tag
    # k256-c256-t0p7); C6b = calib_analyse.py again with that eSTOI section and the secondary usability readings.
    J.append(dict(name='C5d', needs=['C3'],
                  steps=[['python3', f'{CODE}/listen_run.py', '--d9', D9]],
                  inputs=[f'{PC}/calib/picks.npz', 'examples/dec03/syn/syn_listen.py', 'examples/dec03/v4-k64/analyse.py'],
                  outputs=[f'{PC}/listen/{s}-{t}/scores.json' for s in SYN for t in ('k32-v3', 'k256-c256-t0p7')]))
    J.append(dict(name='C6b', needs=['C4', 'C5d'],
                  steps=[['python3', f'{CODE}/calib_analyse.py', '--d9', D9, '--out', f'{PC}/calib/report.json']],
                  inputs=[f'{PC}/calib/picks.npz', f'{PC}/ties/syn.npz'],
                  outputs=[f'{PC}/calib/report.json']))
    return J
