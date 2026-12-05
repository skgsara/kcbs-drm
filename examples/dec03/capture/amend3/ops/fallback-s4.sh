#!/bin/bash
# Session 4, amendment 3 clause B.8 (fallback): stop the grid loops by PID and start amend2/start_session.sh with the
# current time as START, same END and OUTDIR. Operational wrapper, not a protocol file. FOR A HUMAN-CONFIRMED
# DECISION ONLY: the clause applies when, from the process list and receipt status fields alone (check-s4.sh), the
# grid loops are not producing receipts within 5 minutes of 10:25 or of a boundary.
#     bash work/cap-dec03/fallback-s4.sh          prints the evidence and exactly what it would do; changes nothing
#     bash work/cap-dec03/fallback-s4.sh --go     does it (run as the saved file, at normal priority, never under nice)
# What --go does: stop any grid waiter and every record_loop_grid.sh loop of OUT, each by its verified PID with
# SIGTERM (an in-flight recorder is left to finish its segment and write its receipt; it ends by the time printed);
# refuse to go on unless none is left; copy the loop logs aside (the amendment-2 starter truncates them); launch the
# amendment-2 starter with setsid nohup (log start-s4-fallback.log, PID start-s4-fallback.pid); read back its lines
# and count its loops. Session 4 is then evaluated on whatever files exist (run-s4.sh waits for both loop kinds).
# It refuses while no grid loop of OUT is alive: loops that stopped (for example after a container restart) are
# restarted per B.8 first (work/cap-dec03/rearm-s4.sh, registered START); the fallback is for grid loops that run
# but do not produce receipts.
# Exit: 0 done (or dry run); 1 refused, nothing changed; 3 grid processes would not stop, nothing launched;
#       4 the amendment-2 starter did not come up as expected (see its log).
set -u
# ---- session-4 constants (the offline test replaces this block only) ----
START=2026-12-04T10:25:00Z; END=13:58; OUT=work/cap-dec03/raw-s4
F_LOG=work/cap-dec03/start-s4-fallback.log; F_PIDF=work/cap-dec03/start-s4-fallback.pid
NICE_WANT=0
# ---- end of constants ----
GO=0
case "${1:-}" in --go) GO=1 ;; "") ;; *) echo "usage: bash work/cap-dec03/fallback-s4.sh [--go]"; exit 2 ;; esac
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P) || exit 2
cd "$ROOT" || exit 2
[ "$(cd "$(dirname "$0")" && pwd -P)" = "$ROOT/work/cap-dec03" ] && [ -f examples/dec03/capture/amend2/start_session.sh ] \
  || { echo "STOP: run this as work/cap-dec03/fallback-s4.sh inside the repository"; exit 2; }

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

s=$(date -u -d "$START" +%s); e=$(date -u -d "$(date -u -d "@$s" +%F) $END" +%s); now=$(date -u +%s)
hm() { date -u -d "@$1" +%T; }
joined() { argv "$1"; local IFS='|'; echo "${A[*]}"; }
is_grid() {  # PID is a grid loop or grid waiter of OUT (re-checked right before it is signalled)
  argv "$1"
  case "${A[1]:-}" in */record_loop_grid.sh|record_loop_grid.sh|*/start_session_grid.sh|start_session_grid.sh) ;; *) return 1 ;; esac
  printf '%s\n' $(grid_loops) $(grid_waiters) | grep -qx "$1"
}
echo "fallback-s4 $([ $GO = 1 ] && echo --go || echo '(dry run: nothing is changed)') at $(date -u +%FT%TZ)"
echo "session: START $START, END $END, OUT $OUT"
GW=$(words $(grid_waiters)); GL=$(words $(grid_loops)); FW=$(words $(frozen_waiters)); FL=$(words $(frozen_loops)); REC=$(recorders)

echo "evidence (process list and receipt status fields; run check-s4.sh for the full picture):"
echo "  grid waiters: ${GW:-none}; grid loops: ${GL:-none}; amendment-2 waiters: ${FW:-none}; amendment-2 loops: ${FL:-none}"
for p in $GW $GL; do argv "$p"; echo "    $p: ${A[*]}"; done
echo "$REC" | awk 'NF {print $2}' | sort -u | while read -r f; do
  p=$(echo "$REC" | awk -v f="$f" '$2 == f {print $1; exit}'); argv "$p"
  sec=""; for i in "${!A[@]}"; do [ "${A[$i]}" = --seconds ] && sec=${A[$((i + 1))]}; done
  st=$(date -u -d "$(ps -o lstart= -p "$p")" +%s 2>/dev/null || echo 0)
  echo "  in-flight recorder ${f##*/}: --seconds $sec, started $(hm "$st"), ends by about $(hm $((st + ${sec:-0} + 60)))"
done
if [ -d "$OUT" ]; then
  for l in jl1edu-6140 jl1edu-6100 edo-6140 edo-6100; do
    j=$(ls "$OUT" | grep "^$l-[0-9TZ]*\.wav\.json\$" | sort | tail -n 1)
    if [ -z "$j" ]; then echo "  $l: no receipt file"; continue; fi
    python3 -I -c '
import json, sys
p = sys.argv[1]; name = p.rsplit("/", 1)[-1]
txt = open(p).read()
if not txt.strip(): print("  ", sys.argv[2] + ":", "latest", name, "(empty: in progress)"); sys.exit()
try: r = json.loads(txt)
except ValueError: print("  ", sys.argv[2] + ":", "latest", name, "(not JSON)"); sys.exit()
print("  ", sys.argv[2] + ":", "latest", name, "requested", r.get("requested_seconds"), "sample", r.get("sample_seconds"),
      "wall", r.get("wall_seconds"), "error", r.get("error") or "-")' "$OUT/$j" "$l"
  done
else
  echo "  $OUT does not exist"
fi

refuse=""; no() { refuse="$refuse
  - $*"; }
[ "$now" -ge "$s" ] || no "before START $START: B.8 applies only from START (the grid waiter is still due to start the loops)"
[ "$e" -gt $((now + 600)) ] || no "under 10 minutes to END: the amendment-2 starter would refuse"
[ -n "$GL" ] || no "no grid loop of $OUT is alive: the loops stopped; use the B.8 restart first: bash work/cap-dec03/rearm-s4.sh"
[ -z "$FW$FL" ] || no "amendment-2 waiters or loops already exist for $OUT ($FW $FL): no second set"
[ ! -e "$F_LOG" ] && [ ! -e "$F_PIDF" ] || no "$F_LOG or $F_PIDF exists: a fallback was already launched"
[ "$(nice)" = "$NICE_WANT" ] || no "this shell runs at nice $(nice), not $NICE_WANT: the loops would inherit it"
COPY=${OUT%/}-grid-loop-logs.$(date -u +%Y%m%dT%H%M%SZ)
echo "plan:"
for p in $GW; do echo "  stop grid waiter PID $p with SIGTERM"; done
for p in $GL; do argv "$p"; echo "  stop grid loop PID $p (${A[4]}) with SIGTERM"; done
[ -n "$GW$GL" ] || echo "  (no grid waiter or loop to stop)"
echo "  check that no grid waiter or loop remains for $OUT, else stop without launching"
echo "  copy $OUT/*.loop.log to $COPY/ (cp -p)"
echo "  launch: setsid nohup bash examples/dec03/capture/amend2/start_session.sh <now, e.g. $(date -u +%FT%TZ)> $END $OUT > $F_LOG 2>&1 < /dev/null &"
echo "  read back its 'waiting' and 'started' lines; save its PID in $F_PIDF; count 4 amendment-2 loops"
if [ -n "$refuse" ]; then echo "REFUSED:$refuse"; exit 1; fi
if [ "$GO" = 0 ]; then echo "DRY RUN: nothing changed. Only on a human-confirmed decision: bash work/cap-dec03/fallback-s4.sh --go"; exit 0; fi

# --go
for p in $GW $GL; do
  if is_grid "$p"; then kill -TERM "$p" && echo "sent SIGTERM to $p ($(date -u +%T))"; else echo "  $p is gone or changed; not signalled"; fi
done
for i in $(seq 40); do [ -z "$(grid_loops)$(grid_waiters)" ] && break; sleep 0.25; done
left=$(words $(grid_loops) $(grid_waiters))
[ -z "$left" ] || { echo "STOP: grid processes still running for $OUT: $left; nothing launched"; exit 3; }
[ -z "$(frozen_waiters)$(frozen_loops)" ] || { echo "STOP: amendment-2 processes appeared for $OUT; nothing launched"; exit 3; }
echo "no grid waiter or loop remains for $OUT ($(date -u +%T))"
mkdir -p "$COPY"
for f in "$OUT"/*.loop.log; do [ -e "$f" ] && cp -p "$f" "$COPY/"; done
echo "loop logs copied to $COPY: $(ls "$COPY" 2>/dev/null | tr '\n' ' ')"
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
set -C
setsid nohup bash examples/dec03/capture/amend2/start_session.sh "$NOW" "$END" "$OUT" > "$F_LOG" 2>&1 < /dev/null &
F=$!
set +C
echo "$F" > "$F_PIDF"
for i in $(seq 40); do grep -q '^started ' "$F_LOG" 2>/dev/null && break; sleep 0.25; done
sleep 2
echo "starter PID $F log:"; sed 's/^/  /' "$F_LOG"
FL=$(words $(frozen_loops)); n=$(words $FL | wc -w)
for p in $FL; do argv "$p"; echo "  amendment-2 loop $p ni $(ps -o ni= -p "$p" | tr -d ' '): ${A[4]}"; done
if head -n 1 "$F_LOG" | grep -q "^waiting: loops start .*, end $(date -u -d "@$e" +%FT%TZ), into $OUT\$" \
   && grep -q '^started ' "$F_LOG" && [ "$n" = 4 ] && [ -z "$(grid_loops)" ]; then
  echo "FALLBACK DONE at $(date -u +%FT%TZ): 4 amendment-2 loops write into $OUT (START $NOW); record this in the addenda"
  exit 0
fi
echo "FALLBACK NOT AS EXPECTED: $n amendment-2 loops; grid loops: $(words $(grid_loops)); see $F_LOG"; exit 4
