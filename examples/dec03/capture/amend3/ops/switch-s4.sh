#!/bin/bash
# Amendment 3, session 4: replace the armed amendment-2 waiter (PID 202) by the grid waiter.
# Operational wrapper, not a protocol file. Deploy as work/cap-dec03/switch-s4.sh and run it as that saved file,
# from a shell at normal priority (never under nice: the starter, its loops and recorders inherit the niceness),
# after amendment 3 is committed and pushed and before 10:15 UTC:
#     bash work/cap-dec03/switch-s4.sh [--check] MANIFEST [WAITER_PID]
# MANIFEST (a path from the repository root, or absolute) is the registered sha256 list, with paths from the
# repository root; it must cover examples/dec03/capture/amend3/record_loop_grid.sh and start_session_grid.sh.
# WAITER_PID defaults to 202. A lock (work/cap-dec03/switch-s4.lock) keeps a second copy from running at once.
# Steps: (1) preflight: every check is printed, and any failure stops here with the waiter untouched;
# (2) stop the waiter by its PID (SIGTERM) and confirm that no start_session.sh or start_session_grid.sh waiter
# and no loop remains for OUT; (3) launch start_session_grid.sh with setsid nohup at normal priority, log
# start-s4-grid.log, PID start-s4-grid.pid; (4) read back its "waiting" line. If the grid starter does not come
# up, the amendment-2 waiter is re-armed with its exact command line (the registered state) into
# start-s4-rearm.log. --check runs the preflight only and changes nothing.
# Exit: 0 switched; 1 preflight failed (waiter untouched); 2 usage; 3 waiter not stopped or another waiter or
# loop appeared (nothing launched); 4 grid starter failed, amendment-2 waiter re-armed; 5 NO WAITER ARMED.
set -u
# ---- session-4 constants (the offline test replaces this block only) ----
START=2026-12-04T10:25:00Z; END=13:58; OUT=work/cap-dec03/raw-s4
DEADLINE=2026-12-04T10:15:00Z
WPID_DEFAULT=202; W_LOG=work/cap-dec03/start-s4.log
G_LOG=work/cap-dec03/start-s4-grid.log; G_PIDF=work/cap-dec03/start-s4-grid.pid; R_LOG=work/cap-dec03/start-s4-rearm.log
NICE_WANT=0
# ---- end of constants ----
CHECK=0; [ "${1:-}" = --check ] && { CHECK=1; shift; }
[ $# -ge 1 ] && [ $# -le 2 ] || { echo "usage: bash work/cap-dec03/switch-s4.sh [--check] MANIFEST [WAITER_PID]"; exit 2; }
MANIFEST=$1; WPID=${2:-$WPID_DEFAULT}
[[ "$WPID" =~ ^[0-9]+$ ]] || { echo "usage: WAITER_PID must be a number"; exit 2; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P) || exit 2
cd "$ROOT" || exit 2
[ "$(cd "$(dirname "$0")" && pwd -P)" = "$ROOT/work/cap-dec03" ] && [ -f examples/dec03/capture/amend2/start_session.sh ] \
  || { echo "STOP: run this as work/cap-dec03/switch-s4.sh inside the repository"; exit 2; }
A3=examples/dec03/capture/amend3
exec 8>> work/cap-dec03/switch-s4.lock
flock -n 8 || { echo "STOP: another switch-s4.sh holds work/cap-dec03/switch-s4.lock"; exit 1; }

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

s=$(date -u -d "$START" +%s); e=$(date -u -d "$(date -u -d "@$s" +%F) $END" +%s); dl=$(date -u -d "$DEADLINE" +%s)
W_ARGV="bash|examples/dec03/capture/amend2/start_session.sh|$START|$END|$OUT"
G_ARGV="bash|$A3/start_session_grid.sh|$START|$END|$OUT"
LINE="waiting: loops start $(date -u -d "@$s" +%FT%TZ), end $(date -u -d "@$e" +%FT%TZ), into $OUT"
joined() { argv "$1"; local IFS='|'; echo "${A[*]}"; }
is_waiter() {  # the amendment-2 waiter for this session, started in ROOT
  [ "$(joined "$1")" = "$W_ARGV" ] && [ "$(readlink "/proc/$1/cwd")" = "$ROOT" ]
}
fails=0
check() {  # check DESCRIPTION COMMAND...
  if "${@:2}"; then echo "  ok    $1"; else echo "  FAIL  $1"; fails=$((fails + 1)); fi
}
echo "switch-s4 $([ $CHECK = 1 ] && echo '--check ')at $(date -u +%FT%TZ) in $ROOT"
echo "session: START $START, END $END, OUT $OUT; waiter PID $WPID; deadline $DEADLINE"

# (1) preflight
echo "preflight:"
check "now is before the deadline $DEADLINE" test "$(date -u +%s)" -lt "$dl"
check "the grid starter would accept START/END (same date, more than 10 minutes)" \
  test "$(date -u -d "@$e" +%F)" = "$(date -u -d "@$s" +%F)" -a "$e" -gt $((s + 600)) -a "$dl" -lt "$s"
check "this shell runs at nice $NICE_WANT (now $(nice))" test "$(nice)" = "$NICE_WANT"
check "MANIFEST $MANIFEST exists" test -s "$MANIFEST"
for f in record_loop_grid.sh start_session_grid.sh; do
  check "MANIFEST lists $A3/$f" grep -qE "^[0-9a-f]{64}  $A3/$f\$" "$MANIFEST"
done
check "every file in MANIFEST matches it (sha256sum -c)" sha256sum --quiet --strict -c "$MANIFEST"
a3_manifest() { test -s "$A3/MANIFEST.sha256" && sha256sum --quiet --strict -c "$A3/MANIFEST.sha256"; }
check "$A3/MANIFEST.sha256 exists and matches" a3_manifest
parses() { bash -n "$A3/record_loop_grid.sh" && bash -n "$A3/start_session_grid.sh"; }
check "both amend3 scripts parse (bash -n)" parses
tracked() { git ls-files --error-unmatch "$A3/record_loop_grid.sh" "$A3/start_session_grid.sh" "$A3/MANIFEST.sha256" > /dev/null 2>&1; }
check "amend3 scripts and MANIFEST are tracked by git" tracked
check "amend3 has no uncommitted or untracked change" test -z "$(git status --porcelain -- "$A3" 2>&1)"
check "amend3 is pushed (identical to the upstream branch $(git rev-parse --abbrev-ref '@{u}' 2>/dev/null))" \
  git diff --quiet '@{u}' -- "$A3"
check "PID $WPID is the amendment-2 waiter ($W_ARGV, cwd $ROOT)" is_waiter "$WPID"
fd1=$(readlink "/proc/$WPID/fd/1" 2>/dev/null)
check "PID $WPID writes to $W_LOG" test "$fd1" = "$ROOT/$W_LOG"
check "$W_LOG reads only the waiting line (no 'started')" test "$(cat "$W_LOG" 2>/dev/null)" = "$LINE"
kids=$(pgrep -P "$WPID" | tr '\n' ' ')
other_kids=0  # allowed: its 'sleep 30', its 'date -u +%s', or a fork of itself just before that exec
for k in $kids; do case "$(joined "$k")" in "sleep|30"|"date|-u|+%s"|"$W_ARGV"|"") ;; *) other_kids=$((other_kids + 1)) ;; esac; done
check "PID $WPID has no child but its 'sleep 30' (children: ${kids:-none})" test "$other_kids" = 0
check "exactly one amendment-2 waiter for $OUT (found: $(words $(frozen_waiters)))" test "$(words $(frozen_waiters))" = "$WPID"
check "no grid waiter for $OUT (found: $(words $(grid_waiters)))" test -z "$(grid_waiters)"
check "no record_loop_grid.sh loop writes into $OUT" test -z "$(grid_loops)"
check "no record_loop.sh loop writes into $OUT" test -z "$(frozen_loops)"
check "no recorder writes into $OUT" test -z "$(recorders)"
check "$OUT does not exist" test ! -e "$OUT"
for f in "$G_LOG" "$G_PIDF" "$R_LOG"; do check "$f does not exist" test ! -e "$f"; done
avail=$(df -BG --output=avail "$ROOT/work" | tail -1 | tr -dc 0-9)
echo "  info  free disk $avail GB (session 4 needs about 10 GB either way; not a switch criterion)"
if [ "$fails" -gt 0 ]; then echo "STOP: $fails preflight check(s) failed; PID $WPID was not touched"; exit 1; fi
if [ "$CHECK" = 1 ]; then echo "preflight ok (--check: nothing changed)"; exit 0; fi
echo "preflight ok"

# (2) stop the waiter by PID
is_waiter "$WPID" || { echo "STOP: PID $WPID changed since the preflight; nothing done"; exit 1; }
kill -TERM "$WPID" || { echo "STOP: kill -TERM $WPID failed; nothing launched"; exit 3; }
for i in $(seq 40); do is_waiter "$WPID" || break; sleep 0.25; done
if is_waiter "$WPID"; then echo "STOP: PID $WPID still runs 10 s after SIGTERM; nothing launched (it stays the waiter)"; exit 3; fi
echo "stopped PID $WPID at $(date -u +%FT%TZ) (its 'sleep 30' child ${kids:-none} ends by itself)"
left="$(frozen_waiters) $(grid_waiters) $(grid_loops) $(frozen_loops) $(recorders)"
if [ -n "$(words $left)" ]; then
  echo "STOP: after stopping $WPID these still run for $OUT: $(words $left); nothing launched. Resolve by hand before $START."
  exit 3
fi
[ -z "$(pgrep -f 'start_session\.sh ')" ] || echo "  info  other start_session.sh processes (other OUTDIR or tree): $(words $(pgrep -f 'start_session\.sh '))"
echo "confirmed: no start_session.sh or start_session_grid.sh waiter and no loop for $OUT"

# (3) launch the grid starter; (4) read back its waiting line
set -C
setsid nohup bash "$A3/start_session_grid.sh" "$START" "$END" "$OUT" > "$G_LOG" 2>&1 < /dev/null 8>&- &
G=$!
set +C
got=""; for i in $(seq 80); do got=$(head -n 1 "$G_LOG" 2>/dev/null); [ -n "$got" ] && break; sleep 0.25; done
sleep 2
found=$(words $(grid_waiters))
if [ "$got" = "$LINE" ] && [ "$found" = "$G" ] && [ "$(joined "$G")" = "$G_ARGV" ] && [ "$(ps -o ni= -p "$G" | tr -d ' ')" = "$NICE_WANT" ] \
   && [ "$(wc -l < "$G_LOG")" = 1 ]; then
  echo "$G" > "$G_PIDF"
  echo "grid waiter PID $G (ni $(ps -o ni= -p "$G" | tr -d ' '), session $(ps -o sid= -p "$G" | tr -d ' ')) at $(date -u +%FT%TZ): $got"
  echo "SWITCHED: the only waiter for $OUT is the grid starter PID $G (saved in $G_PIDF; log $G_LOG)"
  exit 0
fi
echo "GRID STARTER NOT OK: wanted '$LINE' from PID $G; log:"; cat "$G_LOG"; echo "grid waiters found: ${found:-none}"
[ "$(joined "$G")" = "$G_ARGV" ] && kill -TERM "$G" && echo "stopped the grid starter PID $G (launched by this script)"
sleep 1
left="$(frozen_waiters) $(grid_waiters) $(grid_loops) $(frozen_loops) $(recorders)"
if [ -n "$(words $left)" ] || [ -e "$OUT" ]; then
  echo "NO WAITER RE-ARMED: processes for $OUT: $(words $left); $OUT exists: $([ -e "$OUT" ] && echo yes || echo no). Act by hand now."
  exit 5
fi
set -C
setsid nohup bash examples/dec03/capture/amend2/start_session.sh "$START" "$END" "$OUT" > "$R_LOG" 2>&1 < /dev/null 8>&- &
R=$!
set +C
got=""; for i in $(seq 40); do got=$(head -n 1 "$R_LOG" 2>/dev/null); [ -n "$got" ] && break; sleep 0.25; done
sleep 1
if [ "$got" = "$LINE" ] && [ "$(joined "$R")" = "$W_ARGV" ]; then
  echo "RE-ARMED: the amendment-2 waiter runs again as PID $R (log $R_LOG): $got. The switch did not happen."
  exit 4
fi
echo "NO WAITER ARMED: the amendment-2 re-arm failed too; log:"; cat "$R_LOG"; exit 5
