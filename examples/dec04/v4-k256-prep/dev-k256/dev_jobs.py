#!/usr/bin/env python3
"""Job definitions of line D (PLAN.md sections 4, 5 and 10), reloaded by dev_run.py's queue every 10 s so that a job
can be added or fixed while the queue runs. Outputs under work/v4-k256-prep/dev-k256/ (PD)."""
PD = 'work/v4-k256-prep/dev-k256'
LSFK = 'examples/dec03/v4-k64/lsf_joint_k.py'
CODE = 'examples/dec04/v4-k256-prep/dev-k256'
K64 = 'work/v4-k64'
DEV = {'dev1246': '0:622', 'dev0448': '622:1805'}


def lsf_job(name, cap, td, needs):
    o, oe, ref = (('devtd256', 'devtd64e', 'devtd64') if td else ('dev256', 'dev64e', 'dev64'))
    j = f'{PD}/{o}/joint-{cap}-r1.npz'
    c = f'{PD}/{o}/cands-{cap}-r1.pkl'
    je = f'{PD}/{oe}/joint-{cap}-r1.npz'
    ce = f'{PD}/{oe}/cands-{cap}-r1.pkl'
    cmd = ['python3', LSFK, 'dev', f'work/devsets/{cap}.npz', j, '--roles', '1', '--exclude-gids', DEV[cap],
           '--chain-k', '256', '--save-cands', c, '--emulate-k', '64', '--emulate-out', je, '--emulate-cands', ce]
    if td:
        cmd.append('--truth-deleted')
    chk = f'{PD}/{oe}/check-{cap}'
    steps = [cmd,
             ['python3', f'{CODE}/check.py', 'cands', ce, f'{K64}/{ref}/cands-{cap}-r1.pkl', chk + '-cands.json'],
             ['python3', f'{CODE}/check.py', 'npz', je, f'{K64}/{ref}/joint-{cap}-r1.npz', chk + '-npz.json'],
             ['python3', f'{CODE}/check.py', 'prefix', j, f'{K64}/{ref}/joint-{cap}-r1.npz', '64', chk + '-prefix.json'],
             ['rm', '-f', ce]]          # the emulated K=64 pickle, after its byte check (its SHA-256 stays in the check JSON)
    return dict(name=name, steps=steps, needs=needs,
                inputs=[f'work/devsets/{cap}.npz', 'work/devsets/devvals.npz', LSFK, f'{K64}/{ref}/cands-{cap}-r1.pkl',
                        f'{K64}/{ref}/joint-{cap}-r1.npz'],
                outputs=[j, c, je, chk + '-cands.json', chk + '-npz.json', chk + '-prefix.json'])


def jobs():
    P = f'{PD}/pilot'
    J = [dict(name='D0', needs=[],
              steps=[['python3', LSFK, 'dev', 'work/devsets/dev1246.npz', f'{P}/dev1246-k256.npz', '--roles', '1',
                      '--exclude-gids', '0:622', '--groups', '20', '--chain-k', '256', '--save-cands',
                      f'{P}/dev1246-k256-cands.pkl', '--emulate-k', '64', '--emulate-out', f'{P}/dev1246-e64.npz',
                      '--emulate-cands', f'{P}/dev1246-e64-cands.pkl'],
                     ['python3', f'{CODE}/check.py', 'pilot', P, f'{P}/check.json'],
                     ['rm', '-f', f'{P}/dev1246-e64-cands.pkl']],
              inputs=['work/devsets/dev1246.npz', 'work/devsets/devvals.npz', LSFK,
                      f'{K64}/nullreg/after/dev1246-k64-cands.pkl', f'{K64}/nullreg/after/dev1246-k64.npz'],
              outputs=[f'{P}/dev1246-k256.npz', f'{P}/dev1246-k256-cands.pkl', f'{P}/dev1246-e64.npz', f'{P}/check.json'])]
    J += [lsf_job('D1', 'dev1246', False, ['D0']), lsf_job('D2', 'dev0448', False, ['D0']),
          lsf_job('D3', 'dev1246', True, ['D0']), lsf_job('D4', 'dev0448', True, ['D0'])]
    J.append(dict(name='T5', needs=['D0'],          # a test of tie_audio.py on the pilot's 20 dev1246 roles
                  steps=[['python3', f'{CODE}/tie_audio.py', 'dev', '--dev', f'{PD}/ties/pilot-link', '--caps', 'dev1246',
                          '--out', f'{PD}/ties/test-pilot.json']],
                  inputs=[f'{PD}/pilot/dev1246-k256-cands.pkl'], outputs=[f'{PD}/ties/test-pilot.json']))
    J.append(dict(name='D5', needs=['D1', 'D2', 'T5'],
                  steps=[['python3', f'{CODE}/tie_audio.py', 'dev', '--out', f'{PD}/ties/dev.json']],
                  inputs=[f'{PD}/dev256/cands-dev1246-r1.pkl', f'{PD}/dev256/cands-dev0448-r1.pkl', LSFK],
                  outputs=[f'{PD}/ties/dev.json', f'{PD}/ties/dev.npz']))
    J.append(dict(name='D8', needs=['D1', 'D2'],
                  steps=[['python3', 'examples/dec03/v4-k64/rerank_k.py', 'fit', f'{PD}/model/model-k256-signed-nostatic.pkl',
                          '--signed', '--drop', 'static', '--k', '256', '--data', f'{PD}/dev256'],
                         ['python3', f'{CODE}/check_model.py', f'{PD}/model/model-k256-signed-nostatic.pkl',
                          f'{PD}/model/check.json']],
                  inputs=[f'{PD}/dev256/joint-dev1246-r1.npz', f'{PD}/dev256/joint-dev0448-r1.npz',
                          f'{PD}/dev256/cands-dev1246-r1.pkl', f'{PD}/dev256/cands-dev0448-r1.pkl',
                          'examples/dec03/v4-k64/rerank_k.py', 'work/dec03-rerank/model-v3-signed-nostatic.pkl'],
                  outputs=[f'{PD}/model/model-k256-signed-nostatic.pkl', f'{PD}/model/check.json']))
    for name, test, need in (('D7', 'dev1246', 'D3'), ('D6', 'dev0448', 'D4')):
        J.append(dict(name=name, needs=['D1', 'D2', need],
                      steps=[['python3', f'{CODE}/cvfold_k.py', test, '--k', '256', '--dev', f'{PD}/dev256',
                              '--devtd', f'{PD}/devtd256', '--out', f'{PD}/cv/cvfold-{test}.pkl'],
                             ['python3', f'{CODE}/cvfold_k.py', 'check', f'{PD}/cv/cvfold-{test}.pkl',
                              f'{K64}/analyse/cvfold-{test}.pkl', f'{PD}/cv/check-{test}.json']],
                      inputs=[f'{PD}/dev256/joint-dev1246-r1.npz', f'{PD}/dev256/joint-dev0448-r1.npz',
                              f'{PD}/dev256/cands-dev1246-r1.pkl', f'{PD}/dev256/cands-dev0448-r1.pkl',
                              f'{PD}/devtd256/joint-{test}-r1.npz', f'{PD}/devtd256/cands-{test}-r1.pkl',
                              f'{K64}/analyse/cvfold-{test}.pkl'],
                      outputs=[f'{PD}/cv/cvfold-{test}.pkl', f'{PD}/cv/check-{test}.json']))
    J.append(dict(name='D9', needs=['D5', 'D6', 'D7'],
                  steps=[['python3', f'{CODE}/dev_analyse.py', '--out', f'{PD}/dev/report.json']],
                  inputs=[f'{PD}/cv/cvfold-dev1246.pkl', f'{PD}/cv/cvfold-dev0448.pkl', f'{PD}/ties/dev.npz',
                          'work/dec03-rerank/rerank-cv-v3.json', 'examples/dec03/v4-k64/results.json'],
                  outputs=[f'{PD}/dev/report.json', f'{PD}/dev/per-role.npz']))
    J.append(dict(name='R', needs=['D9'],
                  steps=[['python3', f'{CODE}/recompute.py', '--out', f'{PD}/dev/recompute.json']],
                  inputs=[f'{PD}/dev/report.json', f'{PD}/dev/per-role.npz', f'{PD}/ties/dev.npz',
                          f'{PD}/cv/cvfold-dev1246.pkl', f'{PD}/cv/cvfold-dev0448.pkl'],
                  outputs=[f'{PD}/dev/recompute.json']))
    return J
