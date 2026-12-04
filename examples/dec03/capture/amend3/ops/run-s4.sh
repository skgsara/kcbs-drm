#!/bin/bash
# Operational wrapper (not a protocol file), session 4: waits until 13:58 UTC and then until no record_loop_grid.sh
# or record_loop.sh loop, no start_session_grid.sh or start_session.sh waiter and no recorder writes into
# work/cap-dec03/raw-s4 (a session's runs start only after all of its record loops have exited), then runs session 4
# JL1EDU, and session 4 Edogawa only if JL1EDU gives no evaluation (exit 3/4/5/7/8).
# Any other non-zero exit is an infrastructure failure: it stops here for repair and an -r2 rerun.
# Same as run-s3.sh except: the session, the process wait (run-s3.sh's 'record_loop.sh .* raw-s3' pattern does not
# match record_loop_grid.sh; this one also waits for orphaned recorders), the refusal to overwrite an existing
# eval directory or log, and a lock so that a second copy cannot run. Deploy as work/cap-dec03/run-s4.sh and start it
# as that saved file:  setsid nohup bash work/cap-dec03/run-s4.sh >> work/cap-dec03/run-s4.log 2>&1 < /dev/null &
# (append: a relaunch after a container restart keeps the earlier log).
set -u
# ---- session-4 constants (the offline test replaces this block only) ----
END_AT=2026-12-04T13:58:00Z; OUT=work/cap-dec03/raw-s4; FROM=20261204T102000Z; TO=20261204T140000Z
EVAL=work/cap-dec03/eval-s4; EVAL_EDO=work/cap-dec03/eval-s4-edo
# ---- end of constants ----
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P) || exit 2
cd "$ROOT" || exit 2
[ "$(cd "$(dirname "$0")" && pwd -P)" = "$ROOT/work/cap-dec03" ] && [ -f examples/dec03/capture/amend2/run_capture_eval2.sh ] \
  || { echo "STOP: run this as work/cap-dec03/run-s4.sh inside the repository"; exit 2; }

# ---- process helpers (same in switch-s4.sh, run-s4.sh, check-s4.sh, fallback-s4.sh) ----
# Processes are found with pgrep -f (dots escaped) and then kept only if argv[1] is the named script and the named
# argument, resolved from the process's own working directory, is ROOT/OUT. Copies of the tree used for tests and
# shells whose command text merely mentions a script name therefore never count.
argv() { A=(); mapfile -d '' A 2>/dev/null < "/proc/$1/cmdline"; return 0; }
seen_by() { (cd "/proc/$1/cwd" 2>/dev/null && realpath -m -- "$2"); }
pids() {  # pids PATTERN SCRIPT N
  local p
  for p in $(pgrep -f "$1"); do
    [ "$p" = "$$" ] && continue
    argv "$p"
    [ "${A[1]:-}" ] && [ "${A[1]##*/}" = "$2" ] && [ "${#A[@]}" -gt "$3" ] || continue
    [ "$(seen_by "$p" "${A[$3]}")" = "$ROOT/$OUT" ] && echo "$p"
  done
  return 0
}
grid_loops()     { pids 'record_loop_grid\.sh ' record_loop_grid.sh 6; }
frozen_loops()   { pids 'record_loop\.sh ' record_loop.sh 6; }
grid_waiters()   { pids 'start_session_grid\.sh ' start_session_grid.sh 4; }
frozen_waiters() { pids 'start_session\.sh ' start_session.sh 4; }
recorders() {  # "PID OUTFILE" for recorder processes (timeout and python) writing into OUT
  local p i
  for p in $(pgrep -f 'record_ubersdr_iq\.py '); do
    argv "$p"
    for i in "${!A[@]}"; do
      if [ "${A[$i]}" = --out ] && [ -n "${A[$((i + 1))]:-}" ] \
         && [ "$(seen_by "$p" "$(dirname -- "${A[$((i + 1))]}")")" = "$ROOT/$OUT" ]; then echo "$p ${A[$((i + 1))]}"; break; fi
    done
  done
  return 0
}
words() { echo $*; }
# ---- end of process helpers ----

exec 9>> work/cap-dec03/run-s4.lock
flock -n 9 || { echo "STOP: another run-s4.sh holds work/cap-dec03/run-s4.lock"; exit 1; }
for f in "$EVAL" "$EVAL.log" "$EVAL_EDO" "$EVAL_EDO.log"; do
  [ ! -e "$f" ] || { echo "STOP: $f exists; run_capture_eval2.sh would fail on it (mkdir) or its log would be overwritten"; exit 1; }
done
echo "waiting for $END_AT, then for every loop, waiter and recorder of $OUT to exit: $(date -u +%FT%TZ)"
# session 4 ends at 13:58 UTC: wait for that time first, so the loop check cannot pass before the loops start
while [ "$(date -u +%s)" -lt "$(date -u -d "$END_AT" +%s)" ]; do sleep 30; done
last=""
while :; do
  busy=$(words $(grid_loops) $(frozen_loops) $(grid_waiters) $(frozen_waiters) $(recorders | cut -d' ' -f1))
  [ -z "$busy" ] && break
  [ "$busy" = "$last" ] || echo "still running for $OUT at $(date -u +%T): $busy"
  last=$busy; sleep 20
done
echo "loops exited: $(date -u +%FT%TZ)"
echo "start jl1edu: $(date -u +%FT%TZ)"
bash examples/dec03/capture/amend2/run_capture_eval2.sh "$OUT" "$FROM" "$TO" "$EVAL" > "$EVAL.log" 2>&1
rc=$?
echo "jl1edu exit=$rc: $(date -u +%FT%TZ)"
case $rc in
  0) echo "scored: the run decides"; exit 0 ;;
  3|4|5|7|8) ;;
  *) echo "infrastructure failure: repair the cause, rerun into ${EVAL}-r2"; exit $rc ;;
esac
echo "start edo: $(date -u +%FT%TZ)"
bash examples/dec03/capture/amend2/run_capture_eval2.sh "$OUT" "$FROM" "$TO" "$EVAL_EDO" edo > "$EVAL_EDO.log" 2>&1
rc=$?
echo "edo exit=$rc: $(date -u +%FT%TZ)"
exit $rc
