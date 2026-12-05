#!/bin/sh
# Q1 arms in PLAN 8 order, one at a time (heavy.py: flock, nice -n 19, CPU log, 4.0 h refusal).
# SYN main, N1, N2, then DEV main, N1, N2. Stops at the first failing job.
set -e
cd "$(dirname "$0")/../../../.."
H=examples/dec04/hq-beam; PY=work/venv311/bin/python
for s in syn dev; do
  for a in main n1 n2; do
    python3 $H/heavy.py --label q1-$s-$a -- $PY $H/q1-exact/run_arm.py --set $s --arm $a --check
  done
done
