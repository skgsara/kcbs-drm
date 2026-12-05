#!/usr/bin/env python3
"""Line D of v4-k256-prep (PLAN.md sections 4, 5 and 10): the DEV proxy at K=256. Development data only.

    python3 examples/dec04/v4-k256-prep/dev-k256/dev_run.py run       # the queue (cap 2), runs until every job is done
    python3 examples/dec04/v4-k256-prep/dev-k256/dev_run.py enable NAME ...   # enable jobs (the queue picks them up)
    python3 examples/dec04/v4-k256-prep/dev-k256/dev_run.py list

Outputs go under work/v4-k256-prep/dev-k256/ (PD below; PLAN.md writes $P = work/v4-k256-prep, and this role's outputs
are kept in the dev-k256 subdirectory). The queue reads PD/dev/enabled.txt every 10 s, so a job is enabled only once
its code exists and has passed its own light tests. Job records: PD/dev/jobs.jsonl; driver log: PD/dev/driver.log.

Budget stops (PLAN.md section 2 and this role): the line stops starting jobs when its CPU passes 2 x the nominal line-D
estimate (2 x 3.3 h = 6.6 h; this is stricter than 1.5 x the upper estimate, 7.95 h).
"""
import json
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import importlib  # noqa: E402
import jobqueue  # noqa: E402
import dev_jobs  # noqa: E402

PD = dev_jobs.PD
CPU_STOP_S = 2*3.3*3600
LOGD = ROOT/PD/'dev'


def jobs():
    importlib.reload(dev_jobs)
    return dev_jobs.jobs()


def enabled():
    f = LOGD/'enabled.txt'
    names = set(f.read_text().split()) if f.exists() else set()
    return [j for j in jobs() if j['name'] in names]


def done_before():
    f = LOGD/'jobs.jsonl'
    if not f.exists():
        return set(), 0.0
    recs = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return {r['name'] for r in recs if r['rc'] == 0}, sum(r['cpu_s'] for r in recs)


def say(*a):
    msg = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()) + ' ' + ' '.join(str(x) for x in a)
    print(msg, flush=True)
    with open(LOGD/'driver.log', 'a') as fh:
        fh.write(msg + '\n')


def main():
    LOGD.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == 'enable':
        with open(LOGD/'enabled.txt', 'a') as fh:
            for n in sys.argv[2:]:
                assert n in {j['name'] for j in jobs()}, n
                fh.write(n + '\n')
        return
    if cmd == 'list':
        d, c = done_before()
        for j in jobs():
            print(j['name'], 'needs', j['needs'], 'done' if j['name'] in d else '')
        print('line cpu so far', c)
        return
    d, c = done_before()
    all_names = {j['name'] for j in jobs()}
    stopfile = LOGD/'driver.stop'
    rc, cpu = jobqueue.run(enabled, 2, LOGD/'jobs.jsonl', ROOT/PD/'logs', say, cpu_stop_s=CPU_STOP_S, done_before=d,
                           cpu_used_s=c, idle_exit=lambda: stopfile.exists() or all_names <= (d | set(done_before()[0])))
    sys.exit(rc)


if __name__ == '__main__':
    main()
