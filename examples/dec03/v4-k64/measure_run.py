#!/usr/bin/env python3
"""v4-k64 measurement phase driver (development data only).

    python3 examples/dec03/v4-k64/measure_run.py run [--only NAME,...]   # the heavy jobs, queued
    python3 examples/dec03/v4-k64/measure_run.py post [--only NAME,...]  # merge halves, summaries (light)
    python3 examples/dec03/v4-k64/measure_run.py json                    # examples/dec03/v4-k64/measure.json

`run` executes the job list below in order through a queue. Every job runs under `nice -n 19` with
PYTHONDONTWRITEBYTECODE=1 in its own process group. At most 2 jobs run at once, and at most 1 while
`pgrep -f run_capture_eval2` prints anything (checked before every start and every 15 s): if that process
appears while 2 jobs of this driver run, the later one is stopped (SIGSTOP to its own process group) until the
other one ends or run_capture_eval2 is gone. Only processes this driver started are ever signalled.
Each finished job appends one line to work/v4-k64/measure/jobs.jsonl (command, start/end, wall and paused
seconds, exit code, log, inputs, outputs). `json` hashes every input and output and writes measure.json.

Jobs: vb05 first (K=64 with the exact K=32 emulated, roles 2,3, v3 re-ranker, candidates saved, two halves
of 250 groups as run_heldout_v2.sh), then the DEV proxy (role 1 pseudo-hidden, scales fitted on the other
capture, K=64 with K=32 emulated, no re-ranker, candidates saved: the inputs of rerank_k.py's cross-capture
folds), then vb05's pitch and gain keys (frozen solvers, as run_heldout_v2.sh calls them), then am02 the same
way as vb05.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
W = 'work/v4-k64'
MLOG = ROOT/W/'measure'
JOBS_JSONL = MLOG/'jobs.jsonl'
MODEL = 'work/dec03-rerank/model-v3-signed-nostatic.pkl'
LSFK = 'examples/dec03/v4-k64/lsf_joint_k.py'
SYN = {'vb05': 'work/syn/vb05/syn.npz', 'am02': 'work/syn/am02/syn.npz'}
SYN_SHA = {'vb05': '5c44f77e', 'am02': '79874684'}
DEV = {'dev1246': ('work/devsets/dev1246.npz', '0:622'), 'dev0448': ('work/devsets/dev0448.npz', '622:1805')}
LSF_CODE = [LSFK, 'examples/dec03/v4-k64/rerank_k.py', 'examples/dec03/lsf-pair/lsf_solve.py',
            'examples/dec03/lsf-pair/lsf_sweep.py', 'scripts/mask_method_params.py', 'scripts/group_key_audit.py',
            'work/dec03-lsf/EVS_dec_lsfsweep', 'work/devsets/devvals.npz']
K, KE = 64, 32


def lsf_syn_job(s, half, skip, n=250):
    o = f'{W}/{s}'
    cmd = ['python3', LSFK, 'syn', SYN[s], f'{o}/joint{K}-{half}.npz', '--roles', '2,3', '--skip', str(skip),
           '--groups', str(n), '--rerank', MODEL, '--chain-k', str(K), '--save-cands', f'{o}/cands{K}-{half}.pkl',
           '--emulate-k', str(KE), '--emulate-out', f'{o}/joint{KE}-{half}.npz',
           '--emulate-cands', f'{o}/cands{KE}-{half}.pkl']
    return dict(name=f'{s}-lsf-{half}', cmd=cmd, log=f'{o}/joint-{half}.log', kind='lsf_syn',
                inputs=[SYN[s], MODEL] + LSF_CODE,
                outputs=[f'{o}/joint{K}-{half}.npz', f'{o}/cands{K}-{half}.pkl', f'{o}/joint{KE}-{half}.npz',
                         f'{o}/cands{KE}-{half}.pkl'])


def lsf_dev_job(cap):
    src, ex = DEV[cap]
    o64, o32 = f'{W}/dev{K}', f'{W}/dev{KE}'
    cmd = ['python3', LSFK, 'dev', src, f'{o64}/joint-{cap}-r1.npz', '--roles', '1', '--exclude-gids', ex,
           '--chain-k', str(K), '--save-cands', f'{o64}/cands-{cap}-r1.pkl', '--emulate-k', str(KE),
           '--emulate-out', f'{o32}/joint-{cap}-r1.npz', '--emulate-cands', f'{o32}/cands-{cap}-r1.pkl']
    return dict(name=f'{cap}-lsf-r1', cmd=cmd, log=f'{o64}/{cap}.log', kind='lsf_dev',
                inputs=[src] + LSF_CODE,
                outputs=[f'{o64}/joint-{cap}-r1.npz', f'{o64}/cands-{cap}-r1.pkl', f'{o32}/joint-{cap}-r1.npz',
                         f'{o32}/cands-{cap}-r1.pkl'])


def pitch_job(s):
    o = f'{W}/{s}'
    return dict(name=f'{s}-pitch', cmd=['python3', 'examples/dec03/pitch-byte/pitch_solve.py', SYN[s], f'{o}/pitch.npy'],
                log=f'{o}/pitch.log', kind='pitch',
                inputs=[SYN[s], 'examples/dec03/pitch-byte/pitch_solve.py', 'examples/dec03/pitch-byte/pitch_dev2.py',
                        'work/devsets/devvals.npz'],
                outputs=[f'{o}/pitch.npy'])


def gain_job(s):
    o = f'{W}/{s}'
    return dict(name=f'{s}-gain', cmd=['python3', 'examples/dec03/gain-bytes/gain_solve.py', 'syn', SYN[s], f'{o}/gain.npy',
                                       '--roles', '1,2,3'],
                log=f'{o}/gain.log', kind='gain',
                inputs=[SYN[s], 'examples/dec03/gain-bytes/gain_solve.py', 'work/devsets/dev1246.npz',
                        'work/devsets/dev0448.npz', 'work/ref/evs/src/c-code/lib_com/rom_com.c'],
                outputs=[f'{o}/gain.npy'])


JOBS = [lsf_syn_job('vb05', 'a', 0), lsf_syn_job('vb05', 'b', 250),
        lsf_dev_job('dev1246'), lsf_dev_job('dev0448'),
        pitch_job('vb05'), gain_job('vb05'),
        lsf_syn_job('am02', 'a', 0), lsf_syn_job('am02', 'b', 250),
        pitch_job('am02'), gain_job('am02')]


def busy():
    return subprocess.run(['pgrep', '-f', 'run_capture_eval2'], capture_output=True).returncode == 0


def utc(t=None):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t))


def say(*x):
    print(utc(), *x, flush=True)


def run(only=None):
    MLOG.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in JOBS if only is None or j['name'] in only]
    for j in jobs:
        for p in j['outputs'] + [j['log']]:
            (ROOT/p).parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    queue, running, failed = list(jobs), [], []
    while queue or running:
        b = busy()
        # finished jobs
        for r in list(running):
            rc = r['p'].poll()
            if rc is None:
                continue
            if r['stopped']:
                r['paused'] += time.time() - r['stop_t']
            end = time.time()
            r['fh'].close()
            j = r['job']
            rec = dict(name=j['name'], kind=j['kind'], cmd='nice -n 19 ' + shlex.join(j['cmd']), cwd=str(ROOT),
                       env='PYTHONDONTWRITEBYTECODE=1', log=j['log'], start=utc(r['t0']), end=utc(end),
                       wall_s=round(end - r['t0'], 1), paused_s=round(r['paused'], 1), rc=rc,
                       eval_busy_seen=r['busy_seen'], inputs=j['inputs'], outputs=j['outputs'])
            with open(JOBS_JSONL, 'a') as fh:
                fh.write(json.dumps(rec) + '\n')
            say('done', j['name'], 'rc', rc, 'wall', rec['wall_s'], 'paused', rec['paused_s'])
            if rc != 0:
                failed.append(j['name'])
            running.remove(r)
        for r in running:
            r['busy_seen'] |= b
        # keep at most 1 job running (not stopped) while run_capture_eval2 is up
        active = [r for r in running if not r['stopped']]
        if b and len(active) > 1:
            r = max(active, key=lambda x: x['t0'])
            os.killpg(r['p'].pid, signal.SIGSTOP)
            r['stopped'], r['stop_t'] = True, time.time()
            say('run_capture_eval2 running: paused', r['job']['name'])
        elif any(r['stopped'] for r in running) and (not b or not active):
            r = min((x for x in running if x['stopped']), key=lambda x: x['t0'])
            os.killpg(r['p'].pid, signal.SIGCONT)
            r['paused'] += time.time() - r['stop_t']
            r['stopped'] = False
            say('resumed', r['job']['name'])
        # start new jobs
        cap = 1 if b else 2
        while queue and len(running) < cap and not any(r['stopped'] for r in running):
            j = queue.pop(0)
            fh = open(ROOT/j['log'], 'w')
            fh.write(f'start {utc()} cmd: nice -n 19 {shlex.join(j["cmd"])}\n')
            fh.flush()
            p = subprocess.Popen(['nice', '-n', '19'] + j['cmd'], cwd=ROOT, env=env, stdout=fh,
                                 stderr=subprocess.STDOUT, start_new_session=True)
            running.append(dict(job=j, p=p, fh=fh, t0=time.time(), paused=0.0, stopped=False, stop_t=0.0, busy_seen=b))
            say('start', j['name'], 'pid', p.pid, 'eval busy' if b else '')
            b = busy()
            cap = 1 if b else 2
        time.sleep(15)
    say('all done; failed:', failed)
    return 1 if failed else 0


SUMMARY = r'''
import sys, numpy as np
out, thr, K, KE = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
J = {}
for k in (K, KE):
    a, b = np.load(f'{out}/joint{k}-a.npz'), np.load(f'{out}/joint{k}-b.npz')
    J[k] = {f: np.concatenate([a[f], b[f]]) for f in a.files}
    np.savez_compressed(f'{out}/joint{k}.npz', **J[k])
for k in (KE, K):
    j = J[k]
    ok = (j['k0'] == j['t0']) & (j['k1'] == j['t1'])
    ok1 = (j['v1_k0'] == j['t0']) & (j['v1_k1'] == j['t1'])
    acc = j['conf'] >= thr
    for r in (2, 3):
        m = j['role'] == r
        print(f'K={k} LSF role {r}: n {m.sum()}  top-1 {ok[m].mean():.3f} (v1 pick {ok1[m].mean():.3f})  truth in top-{k} {j["truth_in_top"][m].mean():.3f}'
              f'  accepted {acc[m].mean():.3f}  correct among accepted {ok[m & acc].mean():.3f}'
              f'  among rejected {ok[m & ~acc].mean() if (m & ~acc).any() else float("nan"):.3f}')
A, E = J[K], J[KE]
assert (A['gid'] == E['gid']).all() and (A['role'] == E['role']).all()
okA = (A['k0'] == A['t0']) & (A['k1'] == A['t1'])
okE = (E['k0'] == E['t0']) & (E['k1'] == E['t1'])
for r in (2, 3):
    m = A['role'] == r
    tr = A['x_truth_rank'][m]
    print(f'role {r}: K={KE}->{K} fixed {int((okA & ~okE)[m].sum())} lost {int((~okA & okE)[m].sum())}'
          f'  truth table rank <{KE} {np.mean((tr >= 0) & (tr < KE)):.3f}  <{K} {np.mean((tr >= 0) & (tr < K)):.3f}'
          f'  roles whose K={KE} result came from a separate K\' search: {int((A["x_e_src"][m] == 1).sum())}')
for name in ('pitch', 'gain'):
    R = np.load(f'{out}/{name}.npy')
    for r in sorted(set(R[:, 1].astype(int))):
        x = R[R[:, 1] == r]
        k, t = x[:, 2].astype(int), x[:, 3].astype(int)
        nb = 8 if name == 'pitch' else 13
        print(f'{name} role {r}: n {len(x)}  all bits {np.mean(k == t):.3f}  per bit {np.mean([((k ^ t) >> b) & 1 == 0 for b in range(nb)]):.3f}')
'''

DEV_SUMMARY = r'''
import sys, numpy as np
d64, d32 = sys.argv[1], sys.argv[2]
for cap in ('dev1246', 'dev0448'):
    A, E = np.load(f'{d64}/joint-{cap}-r1.npz'), np.load(f'{d32}/joint-{cap}-r1.npz')
    okA = (A['k0'] == A['t0']) & (A['k1'] == A['t1'])
    okE = (E['k0'] == E['t0']) & (E['k1'] == E['t1'])
    tr = A['x_truth_rank']
    print(f'{cap} role 1: n {len(okA)}  v1 top-1 K=32 {okE.mean():.3f} K=64 {okA.mean():.3f}'
          f'  truth in top-32 {E["truth_in_top"].mean():.3f} top-64 {A["truth_in_top"].mean():.3f}'
          f'  (table rank <32 {np.mean((tr >= 0) & (tr < 32)):.3f} <64 {np.mean((tr >= 0) & (tr < 64)):.3f})'
          f'  K=32 from a separate search: {int((A["x_e_src"] == 1).sum())}')
'''


def post(only=None):
    """Merge the synthetic halves (as run_k64.sh) and write the summaries; light, recorded in jobs.jsonl."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    steps = []
    for s in ('vb05', 'am02'):
        o = f'{W}/{s}'
        need = [f'{o}/joint{k}-{h}.npz' for k in (K, KE) for h in 'ab'] + [f'{o}/pitch.npy', f'{o}/gain.npy']
        if all((ROOT/p).exists() for p in need):
            steps.append(dict(name=f'{s}-merge-summary', kind='merge_summary',
                              cmd=['python3', '-c', SUMMARY, o, '0.7', str(K), str(KE)], log=f'{o}/summary.txt',
                              inputs=need, outputs=[f'{o}/joint{K}.npz', f'{o}/joint{KE}.npz', f'{o}/summary.txt']))
    need = [f'{W}/dev{k}/joint-{c}-r1.npz' for k in (K, KE) for c in DEV]
    if all((ROOT/p).exists() for p in need):
        steps.append(dict(name='dev-summary', kind='summary', cmd=['python3', '-c', DEV_SUMMARY, f'{W}/dev{K}', f'{W}/dev{KE}'],
                          log=f'{W}/dev{K}/summary.txt', inputs=need, outputs=[f'{W}/dev{K}/summary.txt']))
    steps = [st for st in steps if only is None or st['name'] in only]
    for st in steps:
        t0 = time.time()
        with open(ROOT/st['log'], 'w') as fh:
            rc = subprocess.run(['nice', '-n', '19'] + st['cmd'], cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT).returncode
        end = time.time()
        shown = st['cmd'][:2] + ['<inline script in measure_run.py: ' + ('SUMMARY' if st['kind'] == 'merge_summary' else 'DEV_SUMMARY') + '>'] + st['cmd'][3:]
        rec = dict(name=st['name'], kind=st['kind'], cmd='nice -n 19 ' + shlex.join(shown), cwd=str(ROOT),
                   env='PYTHONDONTWRITEBYTECODE=1', log=st['log'], start=utc(t0), end=utc(end), wall_s=round(end - t0, 1),
                   paused_s=0.0, rc=rc, eval_busy_seen=busy(), inputs=st['inputs'], outputs=st['outputs'])
        with open(JOBS_JSONL, 'a') as fh:
            fh.write(json.dumps(rec) + '\n')
        say('post', st['name'], 'rc', rc)
        print((ROOT/st['log']).read_text())


def sha(p):
    h = hashlib.sha256()
    with open(ROOT/p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def write_json():
    recs = [json.loads(x) for x in JOBS_JSONL.read_text().splitlines() if x.strip()]
    last = {}
    for r in recs:                      # a re-run of a job supersedes the earlier record; keep both, mark it
        last[r['name']] = r
    cache = {}

    def h(p):
        if p not in cache:
            cache[p] = dict(path=p, sha256=sha(p), bytes=(ROOT/p).stat().st_size) if (ROOT/p).exists() else dict(path=p, missing=True)
        return cache[p]
    runs = []
    for r in recs:
        x = dict(r)
        x['superseded'] = last[r['name']] is not r
        x['inputs'] = [h(p) for p in r['inputs']]
        x['outputs'] = [h(p) for p in r['outputs']] if not x['superseded'] else [dict(path=p) for p in r['outputs']]
        x['log'] = h(r['log'])
        runs.append(x)
    pins = {s: dict(path=SYN[s], pinned_prefix=SYN_SHA[s], sha256=h(SYN[s])['sha256'],
                    ok=h(SYN[s])['sha256'].startswith(SYN_SHA[s])) for s in SYN}
    out = dict(
        phase='v4-k64 measure (development data only)',
        driver='examples/dec03/v4-k64/measure_run.py', driver_sha256=sha('examples/dec03/v4-k64/measure_run.py'),
        rules='every job under nice -n 19, PYTHONDONTWRITEBYTECODE=1, at most 2 at once and 1 while run_capture_eval2 runs',
        syn_pins=pins,
        notes=[
            'K=32 results are not separate runs: lsf_joint_k.py --emulate-k 32 writes the exact --chain-k 32 result '
            '(npz and --save-cands pickle in the frozen format; byte-identical to a frozen K=32 run in the setup regression). '
            'Where role 2\'s K=32 pick differs from its K=64 pick, role 3 was re-solved at K=32 on the K=32 track (x_e_src=1).',
            'Synthetic runs: roles 2,3, --rerank v3 model, two halves of 250 groups (--skip 0/250) as run_heldout_v2.sh; '
            'joint64.npz / joint32.npz are the halves concatenated (a then b). Candidate pickles stay per half.',
            'DEV runs: role 1 pseudo-hidden, no --rerank (re-ranker training data), --exclude-gids = the capture\'s own '
            'devvals group ids, so the LSF scales are fitted on the other capture (rerank.py CAPS).',
            'pitch_solve.py and gain_solve.py are the frozen scripts, called exactly as run_heldout_v2.sh calls them.',
            'wall_s includes paused_s (time stopped while run_capture_eval2 ran and another job of this driver was active).'],
        runs=runs)
    path = HERE/'measure.json'
    path.write_text(json.dumps(out, indent=1) + '\n')
    print('wrote', path, len(runs), 'runs')


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    cmd = sys.argv[1]
    if cmd == 'run':
        only = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
        sys.exit(run(only))
    elif cmd == 'post':
        post(set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None)
    elif cmd == 'json':
        write_json()
