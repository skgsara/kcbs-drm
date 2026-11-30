#!/bin/bash
# Run the shell commands listed in STEPS one at a time (so the family never uses more than the 2 threads of one exh run).
# The file is re-read after every step, so steps can be appended while it runs. Completed steps go to STEPS.done.
#   bash driver.sh work/key-sweep/exhaustive/steps.txt work/key-sweep/exhaustive/driver.log
STEPS=$1; LOG=$2; DONE=$STEPS.done
touch "$DONE"
while true; do
  next=$(grep -v '^#' "$STEPS" | grep -v '^$' | grep -v -x -F -f "$DONE" | head -1)
  [ -z "$next" ] && break
  echo "$(date -Is) START $next" >> "$LOG"
  bash -c "$next" >> "$LOG" 2>&1; rc=$?
  echo "$(date -Is) END rc=$rc $next" >> "$LOG"
  echo "$next" >> "$DONE"
done
echo "$(date -Is) ALL DONE" >> "$LOG"
