#!/bin/bash
# Session 4, amendment 3 clause B.8 (restart): re-arm the grid starter with the REGISTERED START after the waiter or
# the loops were lost (for example a container restart), before or after START alike. Operational wrapper, not a
# protocol file. Deploy as work/cap-dec03/rearm-s4.sh and run it as that saved file, from a shell at normal priority
# (never under nice: the starter, its loops and recorders inherit the niceness):
#     bash work/cap-dec03/rearm-s4.sh --check     preflight only; changes nothing
#     bash work/cap-dec03/rearm-s4.sh             preflight, then launch the grid starter
# It launches exactly   setsid nohup bash examples/dec03/capture/amend3/start_session_grid.sh 2026-12-04T10:25:00Z
# 13:58 work/cap-dec03/raw-s4   (the switch's command; the starter starts the loops at once when START is past and
# passes START as the grid ANCHOR either way). Never "the current time as START", which would move the anchor.
# Refuses unless: amendment 3 is registered (amend3 MANIFEST matches, committed, pushed); this shell runs at nice 0;
# no start_session.sh or start_session_grid.sh waiter, no record_loop.sh or record_loop_grid.sh loop and no recorder
# exists for OUT; no fallback was declared (start-s4-fallback.pid absent: then amendment 2's restart rule applies,
# a human decision); more than 10 minutes remain to END. Log: a new start-s4-grid.rN.log (noclobber, N = 1, 2, ...);
# the PID goes to start-s4-grid.pid (the previous content is printed first). A lock keeps a second copy out.
# Exit: 0 re-armed (before START: the waiting line read back; after START: 4 grid loops with ANCHOR = START);
#       1 refused, nothing changed; 2 usage; 4 the starter did not come up as expected (see its log).
set -u
# ---- session-4 constants (the offline test replaces this block only) ----
START=2026-12-04T10:25:00Z; END=13:58; OUT=work/cap-dec03/raw-s4
G_LOGBASE=work/cap-dec03/start-s4-grid; G_PIDF=work/cap-dec03/start-s4-grid.pid; F_PIDF=work/cap-dec03/start-s4-fallback.pid
R_SCRIPT=work/cap-dec03/run-s4.sh; RUN_LOG=work/cap-dec03/run-s4.log
NICE_WANT=0
# ---- end of constants ----
CHECK=0
case "${1:-}" in --check) CHECK=1 ;; "") ;; *) echo "usage: bash work/cap-dec03/rearm-s4.sh [--check]"; exit 2 ;; esac
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P) || exit 2
cd "$ROOT" || exit 2
[ "$(cd "$(dirname "$0")" && pwd -P)" = "$ROOT/work/cap-dec03" ] && [ -f examples/dec03/capture/amend2/start_session.sh ] \
  || { echo "STOP: run this as work/cap-dec03/rearm-s4.sh inside the repository"; exit 2; }
A3=examples/dec03/capture/amend3
exec 8>> work/cap-dec03/rearm-s4.lock
flock -n 8 || { echo "STOP: another rearm-s4.sh holds work/cap-dec03/rearm-s4.lock"; exit 1; }

# ---- process helpers (same in switch-s4.sh, run-s4.sh, check-s4.sh, fallback-s4.sh, rearm-s4.sh) ----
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

s=$(date -u -d "$START" +%s); e=$(date -u -d "$(date -u -d "@$s" +%F) $END" +%s); now=$(date -u +%s)
G_ARGV="bash|$A3/start_session_grid.sh|$START|$END|$OUT"
joined() { argv "$1"; local IFS='|'; echo "${A[*]}"; }
run_s4() {  # PIDs of run-s4.sh started from ROOT
  local p
  for p in $(pgrep -f 'run-s4\.sh'); do
    argv "$p"; [ "${A[0]:-}" = bash ] && [ "$(seen_by "$p" "${A[1]:-/nonexistent}")" = "$ROOT/$R_SCRIPT" ] && echo "$p"
  done
  return 0
}
fails=0
check() {  # check DESCRIPTION COMMAND...
  if "${@:2}"; then echo "  ok    $1"; else echo "  FAIL  $1"; fails=$((fails + 1)); fi
}
echo "rearm-s4 $([ $CHECK = 1 ] && echo '--check ')at $(date -u +%FT%TZ) in $ROOT"
echo "session: START $START (ANCHOR $s), END $END, OUT $OUT"
echo "preflight:"
check "this shell runs at nice $NICE_WANT (now $(nice))" test "$(nice)" = "$NICE_WANT"
from=$(( s > now ? s : now ))
check "END is more than 10 minutes after the loops would start (the starter refuses otherwise)" test "$e" -gt $((from + 600))
a3_manifest() { test -s "$A3/MANIFEST.sha256" && sha256sum --quiet --strict -c "$A3/MANIFEST.sha256" \
  && grep -qE "^[0-9a-f]{64}  $A3/start_session_grid.sh\$" "$A3/MANIFEST.sha256" \
  && grep -qE "^[0-9a-f]{64}  $A3/record_loop_grid.sh\$" "$A3/MANIFEST.sha256"; }
check "amendment 3 is installed: $A3/MANIFEST.sha256 lists both scripts and matches" a3_manifest
tracked() { git ls-files --error-unmatch "$A3/record_loop_grid.sh" "$A3/start_session_grid.sh" "$A3/MANIFEST.sha256" > /dev/null 2>&1; }
check "amendment 3 is committed (tracked, no uncommitted or untracked change in $A3)" \
  eval 'tracked && test -z "$(git status --porcelain -- "$A3" 2>&1)"'
check "amendment 3 is pushed (identical to the upstream branch $(git rev-parse --abbrev-ref '@{u}' 2>/dev/null))" \
  git diff --quiet '@{u}' -- "$A3"
check "no fallback was declared ($F_PIDF absent; after a fallback amendment 2's restart rule applies)" test ! -e "$F_PIDF"
check "no grid waiter for $OUT (found: $(words $(grid_waiters)))" test -z "$(grid_waiters)"
check "no amendment-2 waiter for $OUT (found: $(words $(frozen_waiters)))" test -z "$(frozen_waiters)"
check "no record_loop_grid.sh loop writes into $OUT (found: $(words $(grid_loops)))" test -z "$(grid_loops)"
check "no record_loop.sh loop writes into $OUT (found: $(words $(frozen_loops)))" test -z "$(frozen_loops)"
check "no recorder writes into $OUT (found: $(recorders | cut -d' ' -f1 | xargs))" test -z "$(recorders)"
N=1; while [ -e "$G_LOGBASE.r$N.log" ]; do N=$((N + 1)); done
LOG=$G_LOGBASE.r$N.log
echo "  info  log will be $LOG; $G_PIDF now: $(cat "$G_PIDF" 2>/dev/null || echo absent)"
if [ "$fails" -gt 0 ]; then echo "REFUSED: $fails preflight check(s) failed; nothing changed"; exit 1; fi
if [ "$CHECK" = 1 ]; then echo "preflight ok (--check: nothing changed)"; exit 0; fi

if [ "$now" -lt "$s" ] && [ "$now" -ge $((s - 5)) ]; then  # too close to START to read a waiting line: launch after it
  sleep $((s - now + 1)); now=$(date -u +%s)
fi
set -C
setsid nohup bash "$A3/start_session_grid.sh" "$START" "$END" "$OUT" > "$LOG" 2>&1 < /dev/null 8>&- &
G=$!
set +C
echo "launched the grid starter PID $G at $(date -u +%FT%TZ) (log $LOG)"
got=""; for i in $(seq 80); do got=$(head -n 1 "$LOG" 2>/dev/null); [ -n "$got" ] && break; sleep 0.25; done
rc=0
if [ "$now" -lt "$s" ]; then  # before START: the waiter must wait, alone
  LINE="waiting: loops start $(date -u -d "@$s" +%FT%TZ), end $(date -u -d "@$e" +%FT%TZ), into $OUT"
  sleep 2
  found=$(words $(grid_waiters))
  if [ "$got" = "$LINE" ] && [ "$found" = "$G" ] && [ "$(joined "$G")" = "$G_ARGV" ] && [ "$(ps -o ni= -p "$G" | tr -d ' ')" = "$NICE_WANT" ]; then
    echo "$G" > "$G_PIDF"
    echo "RE-ARMED: grid waiter PID $G (ni $(ps -o ni= -p "$G" | tr -d ' ')): $got (PID saved in $G_PIDF)"
  else
    echo "STARTER NOT AS EXPECTED: wanted '$LINE' and grid waiter $G; grid waiters found: ${found:-none}; log:"; cat "$LOG"; rc=4
  fi
else  # START is past: the starter launches at once; count the loops and their ANCHOR
  for i in $(seq 40); do grep -q '^started ' "$LOG" 2>/dev/null && break; sleep 0.25; done
  sleep 2
  GL=$(words $(grid_loops)); n=0; bad=0
  for p in $GL; do argv "$p"; n=$((n + 1)); echo "  grid loop $p ni $(ps -o ni= -p "$p" | tr -d ' '): ${A[4]} anchor ${A[7]:-none}"
    [ "${A[7]:-}" = "$s" ] && [ "$(ps -o ni= -p "$p" | tr -d ' ')" = "$NICE_WANT" ] || bad=$((bad + 1)); done
  if [[ "$got" == "waiting: loops start "*", end $(date -u -d "@$e" +%FT%TZ), into $OUT" ]] && grep -q '^started ' "$LOG" \
     && [ "$n" = 4 ] && [ "$bad" = 0 ] && [ -z "$(frozen_loops)" ]; then
    echo "$G" > "$G_PIDF"
    echo "RESTARTED per B.8: 4 grid loops with ANCHOR $s (START $START) write into $OUT; log $LOG"
  else
    echo "STARTER NOT AS EXPECTED: $n grid loops ($bad with a wrong anchor or niceness); log:"; cat "$LOG"; rc=4
  fi
fi
if [ -z "$(run_s4)" ]; then
  echo "NOTE: run-s4.sh is not running. Relaunch it (it waits for 13:58 and the loops):"
  echo "      setsid nohup bash $R_SCRIPT >> $RUN_LOG 2>&1 < /dev/null &"
fi
exit $rc
