#!/usr/bin/env python3
"""Run one heavy job of the hq-beam study: serialized, niced, CPU-logged.

    python3 examples/dec04/hq-beam/heavy.py --label NAME [--budget-h 4.0] -- CMD [ARGS...]

- Takes an exclusive flock on work/hq-beam/heavy.lock (waits for it), so at most one heavy job of this
  study runs at any time.
- Runs CMD under `nice -n 19`.
- Appends one JSON line to work/hq-beam/cpu.jsonl: label, command, start/end (UTC), wall seconds, user and
  sys CPU seconds of the child and its descendants (RUSAGE_CHILDREN delta), return code, and the running
  total in CPU hours.
- Refuses to start when the logged total has reached the budget (default 4.0 CPU-hours, PLAN.md section 8).
"""
import argparse
import datetime as dt
import fcntl
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT/'work/hq-beam'
LOCK = WORK/'heavy.lock'
LOG = WORK/'cpu.jsonl'


def logged_total_h():
    if not LOG.exists():
        return 0.0
    tot = 0.0
    for line in LOG.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            tot += r['cpu_user_s'] + r['cpu_sys_s']
    return tot/3600.0


def main():
    if '--' not in sys.argv:
        raise SystemExit('usage: heavy.py --label NAME [--budget-h H] -- CMD ...')
    i = sys.argv.index('--')
    ap = argparse.ArgumentParser()
    ap.add_argument('--label', required=True)
    ap.add_argument('--budget-h', type=float, default=4.0)
    a = ap.parse_args(sys.argv[1:i])
    cmd = sys.argv[i + 1:]
    WORK.mkdir(parents=True, exist_ok=True)
    with open(LOCK, 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        tot = logged_total_h()
        if tot >= a.budget_h:
            print(f'heavy.py: budget reached ({tot:.3f} h >= {a.budget_h} h): STOPPED AT BUDGET', file=sys.stderr)
            raise SystemExit(99)
        r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        t0 = time.time()
        start = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
        rc = subprocess.call(['nice', '-n', '19'] + cmd)
        r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        rec = dict(label=a.label, cmd=' '.join(cmd), start=start,
                   end=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                   wall_s=round(time.time() - t0, 2),
                   cpu_user_s=round(r1.ru_utime - r0.ru_utime, 3), cpu_sys_s=round(r1.ru_stime - r0.ru_stime, 3),
                   rc=rc)
        rec['total_cpu_h'] = round(tot + (rec['cpu_user_s'] + rec['cpu_sys_s'])/3600.0, 4)
        with open(LOG, 'a') as f:
            f.write(json.dumps(rec) + '\n')
        print(f"heavy.py: {a.label}: rc {rc}, cpu {rec['cpu_user_s'] + rec['cpu_sys_s']:.1f} s, "
              f"wall {rec['wall_s']:.1f} s, study total {rec['total_cpu_h']:.4f} CPU-h", file=sys.stderr)
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
