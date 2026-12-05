#!/usr/bin/env python3
"""v4-k64 wider phase driver (development data only): the K=256 search with the exact K=64 result emulated.

    python3 examples/dec03/v4-k64/wider_run.py run [--only NAME,...]
    python3 examples/dec03/v4-k64/wider_run.py fixup        # one-group refit runs from work/v4-k64/wider/fixup-list.json

Queue, nice level and pause rule are measure_run.run() unchanged (imported; its job list, log directory and
jobs.jsonl are replaced by this file's): every job under `nice -n 19` with PYTHONDONTWRITEBYTECODE=1, at most 2 at
once, at most 1 while `pgrep -f 'run_capture_eval2|run_check.sh|recover_carousel_keys'` prints anything (the later
of two running jobs of this driver is SIGSTOPped to its own process group until the other ends or the evaluation is
gone). Only processes this driver started are ever signalled. One line per finished job in
work/v4-k64/wider/jobs.jsonl.

Groups: the first 250 groups of each set (--skip 0 --groups 250, the measure phase's half a), run as two jobs of 125
groups (a1: skip 0, a2: skip 125) so that two can run at once when the pause rule allows it. Chosen before any K=256
output existed and without looking at where the K=64 misses are.

Jobs, all lsf_joint_w.py (= lsf_joint_k.py with the re-ranker features saved) --chain-k 256 --emulate-k 64
--rerank v3, no candidate pickles:
  <set>      roles 2,3 normal                                   -> work/v4-k64/wider/<set>/joint256-aN.npz, joint64e-aN.npz
  <set>-td3  roles 2,3, role 3 truth-deleted (role 2 normal)    -> work/v4-k64/wider/<set>-td3/...
  <set>-td2  role 2 alone, truth-deleted                        -> work/v4-k64/wider/<set>-td2/...
  timing     wider_timing.sh: K=64 and K=256 (lsf_joint_k.py, no emulation, no pickles) alternating on the
             analyse phase's two 15-group am02 timing blocks (skip 200, 215), one process at a time.
The K=64 numbers come from the emulation (exact; compared field by field with the measure phase's K=64 runs of the
same groups by wider_analyse.py). The K=64 refit is applied offline to y_F / x_e_F (same densities and prior as v3).
"""
from pathlib import Path
import sys

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import measure_run as M  # noqa: E402

W = 'work/v4-k64/wider'
K, KE = 256, 64
LSFW = 'examples/dec03/v4-k64/lsf_joint_w.py'
CODE = [LSFW] + M.LSF_CODE
NULL = {'': [], 'td3': ['--truth-deleted', '--null-roles', '3'], 'td2': ['--truth-deleted', '--null-roles', '2']}


def job(s, tag, part, skip, n=125):
    o = f'{W}/{s}' + (f'-{tag}' if tag else '')
    roles = '2' if tag == 'td2' else '2,3'
    cmd = ['python3', LSFW, 'syn', M.SYN[s], f'{o}/joint{K}-{part}.npz', '--roles', roles, '--skip', str(skip),
           '--groups', str(n), '--rerank', M.MODEL, '--chain-k', str(K), '--emulate-k', str(KE),
           '--emulate-out', f'{o}/joint{KE}e-{part}.npz'] + NULL[tag]
    name = f'{s}' + (f'-{tag}' if tag else '') + f'-k{K}-{part}'
    return dict(name=name, cmd=cmd, log=f'{o}/joint-{part}.log', kind='lsf_syn_wider' + (f'_{tag}' if tag else ''),
                inputs=[M.SYN[s], M.MODEL] + CODE, outputs=[f'{o}/joint{K}-{part}.npz', f'{o}/joint{KE}e-{part}.npz'])


TIMING = dict(name='timing-am02-k64-k256', cmd=['bash', 'examples/dec03/v4-k64/wider_timing.sh'],
              log=f'{W}/timing/timing.log', kind='timing',
              inputs=[M.SYN['am02'], M.MODEL, 'examples/dec03/v4-k64/wider_timing.sh'] + M.LSF_CODE,
              outputs=[f'{W}/timing/times.txt'] + [f'{W}/timing/am02-k{k}-{p}.npz' for p in 'ab' for k in (64, 256)])

REFIT = 'work/v4-k64/analyse/model-k64-signed-nostatic.pkl'


def fixup_jobs():
    """One-group integrated refit runs (lsf_joint_k.py --rerank REFIT, K=256 with K=64 emulated, the run's own null
    options) for the groups wider_analyse.py fixup-list names: there the refit's role-2 pick differs from the in-run v3
    pick at some K, so the offline refit role-3 record is not exact (role 3 is decoded on top of role 2)."""
    import json
    lst = json.loads((M.ROOT/W/'fixup-list.json').read_text())
    out = []
    for run, by_k in lst.items():
        s, tag = (run.split('-') + [''])[:2]
        for g in sorted({g for v in by_k.values() for g in v}):
            o = f'{W}/fixup/{run}-g{g}'
            cmd = ['python3', 'examples/dec03/v4-k64/lsf_joint_k.py', 'syn', M.SYN[s], f'{o}.npz', '--roles', '2,3',
                   '--skip', str(g), '--groups', '1', '--rerank', REFIT, '--chain-k', str(K), '--emulate-k', str(KE),
                   '--emulate-out', f'{o}-e64.npz'] + NULL[tag]
            out.append(dict(name=f'fixup-{run}-g{g}', cmd=cmd, log=f'{o}.log', kind='fixup',
                            inputs=[M.SYN[s], REFIT] + M.LSF_CODE, outputs=[f'{o}.npz', f'{o}-e64.npz']))
    return out


JOBS = []
for tag in ('', 'td3', 'td2'):
    for s in ('vb05', 'am02'):
        JOBS += [job(s, tag, 'a1', 0), job(s, tag, 'a2', 125)]
JOBS.append(TIMING)

if __name__ == '__main__':
    M.JOBS = JOBS
    M.MLOG = M.ROOT/W
    M.JOBS_JSONL = M.MLOG/'jobs.jsonl'
    if sys.argv[1] == 'fixup':
        M.JOBS = fixup_jobs()
        sys.exit(M.run(None))
    if sys.argv[1] == 'run':
        only = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
        sys.exit(M.run(only))
    elif sys.argv[1] == 'list':
        for j in JOBS:
            print(j['name'], ' '.join(j['cmd']))
