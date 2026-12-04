#!/usr/bin/env python3
"""jobqueue.py (PLAN.md calls it queue.py; renamed so that it cannot shadow the standard-library module `queue` for
scripts in this directory). Job queue for line C (role-3 calibration) of v4-k256-prep (development data only), copied from
../dev-k256/jobqueue.py (a copy of measure_run.run with the cap, the job list and dependencies as parameters, PLAN.md
section 2). One change: `busy_cap`, the number of jobs allowed to run while a registered evaluation runs (line D: 1, as
before; line C: 0, PLAN.md section 2 "line C starts nothing and SIGSTOPs its running job").

Every job runs as `env PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19
CMD` in its own process group. A job is a list of steps run one after the other in the same slot (the heavy command,
then its light checks and clean-up); a step that exits non-zero ends the job with that exit code.

  * At most `cap` jobs run at once. While `pgrep -f 'run_capture_eval2|run_check.sh|recover_carousel_keys'` prints
    anything, at most 1 runs: the later one is stopped with SIGSTOP to its own process group until the other ends or
    the evaluation is gone. Only processes this queue started are ever signalled.
  * A job starts only when every job it needs has finished with exit code 0.
  * A failed job (rc != 0) stops the line: no new job starts; running jobs finish.
  * Budget: the line's total CPU (user + sys of every finished step, from wait4) is kept; when it passes `cpu_stop_s`
    no new job starts.
  * Each finished job appends one line to `jobs_jsonl`: name, steps, start, end, wall, paused, CPU seconds, rc,
    eval busy seen, input SHA-256 at start, output SHA-256 at end.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import time

ROOT = Path(__file__).resolve().parents[4]
BUSY = 'run_capture_eval2|run_check.sh|recover_carousel_keys'
PREFIX = ['env', 'PYTHONDONTWRITEBYTECODE=1', 'OMP_NUM_THREADS=1', 'OPENBLAS_NUM_THREADS=1', 'MKL_NUM_THREADS=1',
          'nice', '-n', '19']


def utc(t=None):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t if t is not None else time.time()))


def sha(p):
    p = ROOT/p
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def busy():
    return bool(subprocess.run(['pgrep', '-f', BUSY], capture_output=True, text=True).stdout.strip())


class Slot:
    def __init__(self, job, logdir):
        self.job, self.step, self.t0 = job, -1, time.time()
        self.paused, self.stopped, self.stop_t, self.busy_seen = 0.0, False, 0.0, False
        self.cpu, self.rc, self.p, self.fh, self.pending = 0.0, None, None, None, False
        self.log = Path(logdir)/f"{job['name']}.log"
        self.in_sha = {q: sha(q) for q in job.get('inputs', [])}
        self.fh = open(self.log, 'w')
        self.next_step()

    def next_step(self):
        self.step += 1
        cmd = self.job['steps'][self.step]
        self.fh.write(f'{utc()} step {self.step}: {shlex.join(PREFIX + cmd)}\n')
        self.fh.flush()
        self.p = subprocess.Popen(PREFIX + cmd, cwd=ROOT, stdout=self.fh, stderr=subprocess.STDOUT,
                                  start_new_session=True)

    def poll(self):
        """None while running; else the job's exit code (after its last step or first failed step)."""
        if self.pending:                # a step ended while the job was stopped: start the next one once resumed
            if not self.stopped:
                self.pending = False
                self.next_step()
            return None
        pid, status, ru = os.wait4(self.p.pid, os.WNOHANG)
        if pid == 0:
            return None
        rc = os.waitstatus_to_exitcode(status)
        self.p.returncode = rc
        self.cpu += ru.ru_utime + ru.ru_stime
        self.fh.write(f'{utc()} step {self.step} rc {rc} cpu {ru.ru_utime + ru.ru_stime:.1f}s\n')
        self.fh.flush()
        if rc == 0 and self.step + 1 < len(self.job['steps']):
            if self.stopped:            # never start a step of a stopped job
                self.pending = True
                return None
            self.next_step()
            return None
        self.rc = rc
        self.fh.close()
        return rc


def run(jobs_fn, cap, jobs_jsonl, logdir, say, cpu_stop_s=float('inf'), done_before=(), cpu_used_s=0.0, on_done=None,
        idle_exit=True, busy_cap=1):
    """jobs_fn() returns the currently enabled jobs (re-read every loop, so jobs can be enabled while the queue runs);
    jobs already in done_before count as done. With idle_exit the queue ends when nothing runs and nothing can start."""
    Path(logdir).mkdir(parents=True, exist_ok=True)
    Path(jobs_jsonl).parent.mkdir(parents=True, exist_ok=True)
    running, done, failed, seen = [], set(done_before), [], set(done_before)
    queue = []
    stop = False
    cpu = cpu_used_s
    while True:
        if not stop:
            for j in jobs_fn():
                if j['name'] not in seen:
                    seen.add(j['name'])
                    for q in j.get('outputs', []):
                        (ROOT/q).parent.mkdir(parents=True, exist_ok=True)
                    queue.append(j)
                    say('enabled', j['name'], 'needs', j.get('needs', []))
        b = busy()
        for s in list(running):
            rc = s.poll()
            if rc is None:
                continue
            if s.stopped:
                s.paused += time.time() - s.stop_t
            end = time.time()
            j = s.job
            cpu += s.cpu
            rec = dict(name=j['name'], steps=[shlex.join(PREFIX + c) for c in j['steps']], cwd=str(ROOT),
                       log=str(s.log.relative_to(ROOT)), start=utc(s.t0), end=utc(end), wall_s=round(end - s.t0, 1),
                       paused_s=round(s.paused, 1), cpu_s=round(s.cpu, 1), rc=rc, eval_busy_seen=s.busy_seen,
                       needs=j.get('needs', []), inputs_sha256_at_start=s.in_sha,
                       outputs_sha256_at_end={q: sha(q) for q in j.get('outputs', [])},
                       line_cpu_s_after=round(cpu, 1))
            with open(jobs_jsonl, 'a') as fh:
                fh.write(json.dumps(rec) + '\n')
            say('done', j['name'], 'rc', rc, 'wall', rec['wall_s'], 'cpu', rec['cpu_s'], 'paused', rec['paused_s'],
                'line cpu', round(cpu, 1))
            running.remove(s)
            if rc == 0:
                done.add(j['name'])
                if on_done:
                    on_done(j, rec)
            else:
                failed.append(j['name'])
        for s in running:
            s.busy_seen |= b
        active = [s for s in running if not s.stopped]
        if b and len(active) > busy_cap:
            s = max(active, key=lambda x: x.t0)
            try:
                os.killpg(s.p.pid, signal.SIGSTOP)
            except ProcessLookupError:
                pass
            s.stopped, s.stop_t = True, time.time()
            say('registered evaluation running: paused', s.job['name'])
        elif any(s.stopped for s in running) and (not b or len(active) < busy_cap):
            s = min((x for x in running if x.stopped), key=lambda x: x.t0)
            try:
                os.killpg(s.p.pid, signal.SIGCONT)
            except ProcessLookupError:
                pass
            s.paused += time.time() - s.stop_t
            s.stopped = False
            say('resumed', s.job['name'])
        if failed and not stop:
            say('a job failed (', failed, '): the line stops; not started:', [j['name'] for j in queue])
            queue, stop = [], True
        if cpu > cpu_stop_s and not stop:
            say(f'line CPU {cpu:.0f}s passed the stop {cpu_stop_s:.0f}s: not started:', [j['name'] for j in queue])
            queue, stop = [], True
        c = busy_cap if b else cap
        started = True
        while started and len(running) < c and not any(s.stopped for s in running):
            started = False
            for j in queue:
                if all(n in done for n in j.get('needs', [])):
                    queue.remove(j)
                    s = Slot(j, logdir)
                    s.busy_seen = b
                    running.append(s)
                    say('start', j['name'], 'pid', s.p.pid, 'eval busy' if b else '')
                    started = True
                    break
        ie = idle_exit() if callable(idle_exit) else idle_exit
        if not running and (stop or (ie and not any(all(n in done for n in j.get('needs', [])) for j in queue))):
            if queue:
                say('nothing runnable (unmet needs):', [(j['name'], j.get('needs')) for j in queue])
            break
        time.sleep(10)
    say('queue done; failed:', failed, 'line cpu', round(cpu, 1))
    return (1 if failed else 0), cpu
