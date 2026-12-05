#!/bin/bash
# Session 4: read-only status check (operational, not a protocol file), for the grid loops (amendment 3) and for
# the frozen amendment-2 loops alike. Deploy as work/cap-dec03/check-s4.sh and run it as that saved file:
#     bash work/cap-dec03/check-s4.sh
# It lists processes, counts files by name and prints receipt STATUS FIELDS only (requested_seconds,
# sample_seconds, wall_seconds, error); it never opens a recording or timing file, never signals and never writes.
# Exit 0: as expected for the time of day; 1: something to act on (lines starting "ACT:").
# Restarts (memo B.8): when the waiter or all loops are gone, the ACT line names work/cap-dec03/rearm-s4.sh (grid
# starter, registered START), never the fallback; the fallback criterion is evaluated only while grid loops run.
# From END-155 s on, grid loops may exit legitimately (B.2), so missing loops are then info lines, not ACT.
set -u
# ---- session-4 constants (the offline test replaces this block only) ----
START=2026-12-04T10:25:00Z; END=13:58; OUT=work/cap-dec03/raw-s4; SEG=1200
WPID_DEFAULT=202; G_PIDF=work/cap-dec03/start-s4-grid.pid; F_PIDF=work/cap-dec03/start-s4-fallback.pid
R_SCRIPT=work/cap-dec03/run-s4.sh; EVAL=work/cap-dec03/eval-s4
NICE_WANT=0
# ---- end of constants ----
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P) || exit 2
cd "$ROOT" || exit 2
[ "$(cd "$(dirname "$0")" && pwd -P)" = "$ROOT/work/cap-dec03" ] || { echo "STOP: run this as work/cap-dec03/check-s4.sh inside the repository"; exit 2; }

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

LABELS="jl1edu-6140 jl1edu-6100 edo-6140 edo-6100"
s=$(date -u -d "$START" +%s); e=$(date -u -d "$(date -u -d "@$s" +%F) $END" +%s); now=$(date -u +%s)
hm() { date -u -d "@$1" +%T; }
ni() { ps -o ni= -p "$1" 2>/dev/null | tr -d ' '; }
act=0; ACT() { echo "ACT: $*"; act=1; }
if   [ "$now" -lt "$s" ];         then phase=before
elif [ "$now" -lt $((s + 60)) ];  then phase=starting
elif [ "$now" -lt $((e - 5)) ];   then phase=recording
elif [ "$now" -lt $((e + 90)) ];  then phase=ending
else phase=after; fi
echo "check-s4 at $(date -u +%FT%TZ): phase $phase (START $START, END $END, OUT $OUT)"

GW=$(words $(grid_waiters)); FW=$(words $(frozen_waiters)); GL=$(words $(grid_loops)); FL=$(words $(frozen_loops))
REC=$(recorders)
echo "waiters: grid ${GW:-none}; amendment-2 ${FW:-none}"
for p in $GW $FW; do argv "$p"; echo "  $p ni $(ni "$p"): ${A[*]}"; done
argv "$WPID_DEFAULT"; echo "PID $WPID_DEFAULT: ${A[*]:-gone}"
pidf() {  # pidf FILE PATTERN: the PID in FILE counts as running only if its joined argv matches PATTERN and its cwd is ROOT
  local p j; [ -s "$1" ] || return 0; p=$(head -n 1 "$1"); argv "$p"; j=$(IFS='|'; echo "${A[*]}")
  if [ ${#A[@]} -eq 0 ]; then echo "$1: $p, exited"
  elif [[ "$j" == $2 ]] && [ "$(readlink "/proc/$p/cwd")" = "$ROOT" ]; then echo "$1: $p, running: ${A[*]}"
  else echo "$1: $p, exited (PID $p is now another process: ${A[*]})"; fi
}
pidf "$G_PIDF" "bash|examples/dec03/capture/amend3/start_session_grid.sh|$START|$END|$OUT"
pidf "$F_PIDF" "bash|examples/dec03/capture/amend2/start_session.sh|*|$END|$OUT"
run_s4() {  # PIDs of run-s4.sh started from ROOT (and its subshells)
  local p
  for p in $(pgrep -f 'run-s4\.sh'); do
    argv "$p"; [ "${A[0]:-}" = bash ] && [ "$(seen_by "$p" "${A[1]:-/nonexistent}")" = "$ROOT/$R_SCRIPT" ] && echo "$p"
  done
  return 0
}
RS=$(words $(run_s4))
echo "run-s4.sh: ${RS:-not running}"
echo "loops: grid $(words $GL | wc -w); amendment-2 $(words $FL | wc -w)"
for p in $GL $FL; do
  argv "$p"; echo "  $p ni $(ni "$p") ${A[1]##*/} ${A[4]} anchor ${A[7]:--}"
  [ "$(ni "$p")" = "$NICE_WANT" ] || ACT "loop $p runs at nice $(ni "$p"), not $NICE_WANT"
  [ "${A[1]##*/}" = record_loop_grid.sh ] && [ "${A[7]:-}" != "$s" ] && ACT "grid loop $p has anchor ${A[7]:-none}, not START $s"
done
echo "recorders in flight: $(echo "$REC" | awk 'NF {print $2}' | sort -u | grep -c .)"
echo "$REC" | awk 'NF {print $2}' | sort -u | while read -r f; do
  p=$(echo "$REC" | awk -v f="$f" '$2 == f {print $1; exit}'); argv "$p"
  sec=""; for i in "${!A[@]}"; do [ "${A[$i]}" = --seconds ] && sec=${A[$((i + 1))]}; done
  st=$(date -u -d "$(ps -o lstart= -p "$p")" +%s 2>/dev/null || echo 0)
  echo "  ${f##*/} --seconds $sec, started $(hm "$st"), planned end about $(hm $((st + ${sec:-0})))"
done

# files by name and receipt status fields
echo "files in $OUT (names only):"
if [ -d "$OUT" ]; then
  for l in $LABELS; do
    nw=$(ls "$OUT" | grep -c "^$l-[0-9TZ]*\.wav\$"); nj=$(ls "$OUT" | grep -c "^$l-[0-9TZ]*\.wav\.json\$")
    echo "  $l: $nw wav, $nj receipts; last 3 receipts (stamp requested sample wall error):"
    for j in $(ls "$OUT" | grep "^$l-[0-9TZ]*\.wav\.json\$" | sort | tail -n 3); do
      python3 -I -c '
import json, sys
p = sys.argv[1]; name = p.rsplit("/", 1)[-1]
try:
    with open(p) as fh: txt = fh.read()
except OSError as x: print("   ", name, "unreadable:", x); sys.exit()
if not txt.strip(): print("   ", name, "(empty: segment in progress or killed)"); sys.exit()
try: r = json.loads(txt)
except ValueError: print("   ", name, "(not JSON: recorder error output)"); sys.exit()
print("   ", name, r.get("requested_seconds"), r.get("sample_seconds"), r.get("wall_seconds"), r.get("error") or "-")' "$OUT/$j"
    done
  done
else
  echo "  $OUT does not exist"
fi

# expected state for the time of day
nw=$(words $GW $FW | wc -w); ng=$(words $GL | wc -w); nf=$(words $FL | wc -w)
REARM="restart per B.8 with the registered START: bash work/cap-dec03/rearm-s4.sh (it refuses if amendment 3 is not registered)"
RUNS4="setsid nohup bash $R_SCRIPT >> work/cap-dec03/run-s4.log 2>&1 < /dev/null &"
switched=0; [ -e "$G_PIDF" ] && switched=1  # the switch (or a B.8 re-arm) to amendment 3 was made
case $phase in
  starting|recording|ending) [ -n "$RS" ] || ACT "run-s4.sh is not running: the session-4 evaluation will not start. Relaunch: $RUNS4" ;;
  after) [ -n "$RS" ] || [ -e "$EVAL" ] || ACT "run-s4.sh is not running and $EVAL does not exist. Relaunch: $RUNS4" ;;
  before) [ -n "$RS" ] || echo "info: run-s4.sh is not running yet (launch it before END: $RUNS4)" ;;
esac
if [ "$nf" -gt 0 ] && [ "$switched" = 1 ] && [ ! -e "$F_PIDF" ]; then
  ACT "amendment-2 loops write into $OUT although amendment 3 was switched in ($G_PIDF) and no fallback was declared ($F_PIDF absent): human decision; start no second set"
fi
case $phase in
  before)
    if [ "$nw" = 0 ]; then ACT "0 waiters for $OUT (expected exactly 1): $REARM"
    elif [ "$nw" != 1 ]; then ACT "$nw waiters for $OUT (expected exactly 1): the grid starter refuses to launch while another waiter is armed; keep one (stop the other by its PID; human decision)"; fi
    [ $((ng + nf)) = 0 ] || ACT "loops already write into $OUT before START"
    [ "$switched" = 1 ] && [ -n "$FW" ] && ACT "an amendment-2 waiter ($FW) is armed although amendment 3 was switched in ($G_PIDF): stop it by its PID and use rearm-s4.sh (human decision)"
    [ -n "$GW" ] && echo "mode: grid (amendment 3)"; [ -n "$FW" ] && echo "mode: amendment-2 (frozen loops)" ;;
  starting)
    [ "$nw" -le 1 ] || ACT "$nw waiters for $OUT"
    [ "$ng" -eq 0 ] || [ "$nf" -eq 0 ] || ACT "grid and frozen loops both write into $OUT"
    [ $((ng + nf)) -le 4 ] || ACT "$((ng + nf)) loops write into $OUT"
    [ "$nw" -gt 0 ] || [ $((ng + nf)) -gt 0 ] || ACT "no waiter and no loop for $OUT: $REARM" ;;
  recording)
    [ "$nw" = 0 ] || ACT "a waiter is still armed for $OUT after START: $GW $FW"
    [ "$ng" -eq 0 ] || [ "$nf" -eq 0 ] || ACT "grid and frozen loops both write into $OUT (two loop sets): stop one set by PID (human decision)"
    late=0; [ "$ng" -gt 0 ] && [ "$now" -ge $((e - 155)) ] && late=1  # grid loops may exit by B.2 from END-150 on
    if [ $((ng + nf)) = 0 ]; then
      if [ "$now" -lt $((e - 600)) ]; then ACT "no loop writes into $OUT: $REARM (not the fallback)"
      else echo "info: no loop writes into $OUT; under 10 minutes to END: grid loops may have exited by B.2, and a restart would be refused"; fi
    else
      if [ $((ng + nf)) -lt 4 ] && [ "$late" = 1 ]; then echo "info: $((ng + nf)) loops write into $OUT (grid loops may exit from END-150 s on, B.2)"
      elif [ $((ng + nf)) != 4 ]; then ACT "$((ng + nf)) loops write into $OUT (expected 4)"; fi
      for l in $LABELS; do
        n=0; for p in $GL $FL; do argv "$p"; [ "${A[4]}" = "$l" ] && n=$((n + 1)); done
        if [ "$n" = 1 ]; then :
        elif [ "$n" = 0 ] && [ "$late" = 1 ]; then echo "info: label $l has no loop (grid loops may exit from END-150 s on, B.2)"
        else ACT "label $l has $n loops"; fi
      done
    fi
    if [ "$ng" -gt 0 ]; then  # grid loops run: memo B.8 fallback criterion, from file names alone
      b=$(( s + (now - s) / SEG * SEG )); since=$((now - b))
      echo "fallback criterion (B.8): a segment file stamped at or after boundary $(hm "$b") minus 10 s, $since s ago"
      for l in $LABELS; do
        bs=$(date -u -d "@$((b - 10))" +%Y%m%dT%H%M%SZ)
        last=$( [ -d "$OUT" ] && ls "$OUT" | grep "^$l-[0-9TZ]*\.wav\.json\$" | sort | tail -n 1)
        stamp=${last#"$l"-}; stamp=${stamp%.wav.json}
        if [ -n "$stamp" ] && [[ ! "$stamp" < "$bs" ]]; then echo "  $l: ok (latest $stamp)"
        elif [ "$since" -lt 300 ]; then echo "  $l: none yet (latest ${stamp:-none}); under 5 minutes since the boundary"
        else ACT "B.8 fallback criterion met for $l: no segment since $(hm "$b") ($since s; latest ${stamp:-none}). Human decision: bash work/cap-dec03/fallback-s4.sh"; fi
      done
    fi ;;
  ending)
    [ $((ng + nf)) -le 4 ] || ACT "$((ng + nf)) loops write into $OUT" ;;
  after)
    [ $((ng + nf)) = 0 ] || ACT "loops still write into $OUT after END + 90 s: $GL $FL"
    [ -z "$REC" ] || ACT "recorders still write into $OUT after END + 90 s" ;;
esac
echo "load: $(cut -d' ' -f1-3 /proc/loadavg) on $(nproc) cores; disk: $(df -h --output=avail,pcent "$ROOT/work" | tail -1 | xargs) free/used"
[ "$act" = 0 ] && echo "OK" || echo "NOT OK"
exit $act
