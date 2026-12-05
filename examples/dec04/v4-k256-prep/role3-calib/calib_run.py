#!/usr/bin/env python3
"""Line C of v4-k256-prep (PLAN.md sections 2, 6 and 10): the role-3 calibration of the DEV proxy. Development data only.

    python3 examples/dec04/v4-k256-prep/role3-calib/calib_run.py run              # the queue (cap 1)
    python3 examples/dec04/v4-k256-prep/role3-calib/calib_run.py enable NAME ...  # enable jobs
    python3 examples/dec04/v4-k256-prep/role3-calib/calib_run.py list

At most 1 job of this line runs at a time; while `pgrep -f 'run_capture_eval2|run_check.sh|recover_carousel_keys'`
prints anything, none runs (the running job is SIGSTOPped to its own process group; busy_cap = 0). The queue reads
PC/calib/enabled.txt every 10 s. Job records: PC/calib/jobs.jsonl; driver log: PC/calib/driver.log.

Budget stop (PLAN.md section 2): no new job starts once the line's CPU passes 1.5 x its upper estimate in section 10
(line C and the rest, 2.5 h upper: 3.75 h).
"""
import importlib
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import jobqueue  # noqa: E402
import calib_jobs  # noqa: E402

PC = calib_jobs.PC
CPU_STOP_S = 1.5*2.5*3600
LOGD = ROOT/PC/'calib'


def jobs():
    importlib.reload(calib_jobs)
    return calib_jobs.jobs()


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
    rc, cpu = jobqueue.run(enabled, 1, LOGD/'jobs.jsonl', ROOT/PC/'logs', say, cpu_stop_s=CPU_STOP_S, done_before=d,
                           cpu_used_s=c, busy_cap=0,
                           idle_exit=lambda: stopfile.exists() or all_names <= (d | set(done_before()[0])))
    sys.exit(rc)


if __name__ == '__main__':
    main()
