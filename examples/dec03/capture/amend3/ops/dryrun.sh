#!/bin/bash
# Live dry run of the amendment-3 grid loop (consult memo C.4/C.5). Operational test, not a protocol file.
# Runs the INSTALLED examples/dec03/capture/amend3/record_loop_grid.sh (it must be byte-identical to the candidate
# copy next to this script) directly, four loops: JL1EDU and Edogawa, 5000 and 10000 kHz (time-signal channels, not
# KCBS frequencies), labels dry-*, SEG 300, ANCHOR on a round minute, into a fresh scratch directory
# work/amend3-dryrun/run-<ANCHOR>/. Induced drops, by PID only (python recorder children of its own loops):
#   cell 2, +K2 s:  SIGINT to the recorder of one loop (KILL2)          single drop: restart, sliver to the guard
#   cell 3, +K3 s:  SIGINT to both recorders of one receiver (KILL3)    joint drop: under 150 s left, both wait
# SIGINT (not SIGTERM): the real recorder then writes its receipt with error "KeyboardInterrupt" and the partial
# sample_seconds; under SIGTERM it dies with an empty receipt. A recorder still alive 5 s after SIGINT gets SIGTERM
# (logged; the checker then accepts its empty receipt).
# END: memo C.4 says END = ANCHOR + 22 min, but with SEG 300 the last cell is then 120 s, which B.2 never records
# (every loop exits at ANCHOR + 20:00). END_MIN = 23 leaves a 180 s last cell (170 s recorded) that is cut by END.
# Then it waits for the loops to exit, checks that no recorder of the run is left, runs dryrun_check.py (receipt
# status fields and file names only; predictions are written before the loops start) and deletes the WAVs unopened.
#     bash work/amend3-guard/candidate/ops/dryrun.sh --check   preflight only
#     setsid nohup bash work/amend3-guard/candidate/ops/dryrun.sh >> work/amend3-dryrun/dryrun.out 2>&1 < /dev/null &
# Run from a nice-0 shell (the session's recorders run at nice 0). Signals only processes it started.
# Exit: 0 C.5 passed; 1 C.5 failed (see check.txt); 2 refused / usage.
set -u
# ---- dry-run constants (the offline test replaces this block only) ----
OUTBASE=work/amend3-dryrun; SEG=300; END_MIN=23; K2=60; K3=200; LEAD=30; FINISH_BY=09:45; NICE_WANT=0
ORIGIN_J=https://ubersdr.jl1edu.freeddns.org; ORIGIN_E=https://7l4iou.tunnel.ubersdr.org
KILL2=dry-edo-5000; KILL3="dry-jl1edu-5000 dry-jl1edu-10000"
# ---- end of constants ----
CHECK=0
case "${1:-}" in --check) CHECK=1 ;; "") ;; *) echo "usage: dryrun.sh [--check]"; exit 2 ;; esac
HERE=$(cd "$(dirname "$0")" && pwd -P) || exit 2
ROOT=$(cd "$HERE/../../../.." && pwd -P) || exit 2
cd "$ROOT" || exit 2
LOOP=examples/dec03/capture/amend3/record_loop_grid.sh
SPECS="$ORIGIN_J 5000000 dry-jl1edu-5000|$ORIGIN_J 10000000 dry-jl1edu-10000|$ORIGIN_E 5000000 dry-edo-5000|$ORIGIN_E 10000000 dry-edo-10000"
LABELS="dry-jl1edu-5000 dry-jl1edu-10000 dry-edo-5000 dry-edo-10000"
argv() { A=(); mapfile -d '' A 2>/dev/null < "/proc/$1/cmdline"; return 0; }
seen_by() { (cd "/proc/$1/cwd" 2>/dev/null && realpath -m -- "$2"); }
now_f() { date -u +%s.%N | cut -c1-14; }
other_dry() {  # PIDs of record_loop_grid.sh loops with a dry-* label on one of our receivers (any tree)
  local p
  for p in $(pgrep -f 'record_loop_grid\.sh '); do
    argv "$p"; [ "${A[1]##*/}" = record_loop_grid.sh ] || continue
    case "${A[4]:-}" in dry-*) ;; *) continue ;; esac
    [ "${A[2]:-}" = "$ORIGIN_J" ] || [ "${A[2]:-}" = "$ORIGIN_E" ] && echo "$p"
  done
  return 0
}

# ---- plan ----
now=$(date -u +%s)
ANCHOR=$(( (now + LEAD + 59) / 60 * 60 ))
END_S=$(( ANCHOR + END_MIN * 60 )); ENDHM=$(date -u -d "@$END_S" +%H:%M)
STAMP=$(date -u -d "@$ANCHOR" +%Y%m%dT%H%M%SZ)
RUN=$OUTBASE/run-$STAMP
fin=$(date -u -d "$(date -u -d "@$now" +%F) $FINISH_BY" +%s)
fails=0
check() { if "${@:2}"; then echo "  ok    $1"; else echo "  FAIL  $1"; fails=$((fails + 1)); fi; }
echo "dryrun $([ $CHECK = 1 ] && echo '--check ')at $(date -u +%FT%TZ) in $ROOT"
echo "plan: ANCHOR $(date -u -d "@$ANCHOR" +%FT%TZ) ($ANCHOR), END $ENDHM (ANCHOR + $END_MIN min), SEG $SEG, run dir $RUN"
echo "      kill $KILL2 at $(date -u -d "@$((ANCHOR + SEG + K2))" +%T) (cell 2 + $K2 s); kill $KILL3 at $(date -u -d "@$((ANCHOR + 2 * SEG + K3))" +%T) (cell 3 + $K3 s)"
echo "preflight:"
check "installed $LOOP exists" test -f "$LOOP"
check "installed $LOOP is byte-identical to the candidate copy (sha256 $(sha256sum < "$LOOP" 2>/dev/null | cut -c1-16))" \
  cmp -s "$LOOP" "$HERE/../examples/dec03/capture/amend3/record_loop_grid.sh"
check "recorder, venv python and ka9q source exist" test -f scripts/record_ubersdr_iq.py -a -x work/venv-rec/bin/python -a -d work/ext/ka9q_ubersdr
check "checker exists ($HERE/dryrun_check.py)" test -f "$HERE/dryrun_check.py"
check "this shell runs at nice $NICE_WANT (now $(nice))" test "$(nice)" = "$NICE_WANT"
check "END $ENDHM + 2 min is not after $FINISH_BY and on the same day" test $((END_S + 120)) -le "$fin" -a "$(date -u -d "@$END_S" +%F)" = "$(date -u -d "@$now" +%F)"
check "no other dry-* loop uses these receivers (found: $(other_dry | xargs))" test -z "$(other_dry)"
check "run dir $RUN does not exist" test ! -e "$RUN"
if [ "$fails" -gt 0 ]; then echo "REFUSED: $fails preflight check(s) failed"; exit 2; fi
if [ "$CHECK" = 1 ]; then echo "preflight ok (--check: nothing started)"; exit 0; fi

mkdir -p "$RUN" || exit 2
exec > >(tee -a "$RUN/dryrun.log") 2>&1
EV=$RUN/events.jsonl
ev() { echo "{$1}" >> "$EV"; }
printf '{"anchor": %s, "end": %s, "seg": %s, "guard": 10, "min": 140, "k2": %s, "k3": %s, "kill2": ["%s"], "kill3": ["%s"],
 "receivers": {"jl1edu": ["dry-jl1edu-5000", "dry-jl1edu-10000"], "edo": ["dry-edo-5000", "dry-edo-10000"]},
 "roles": "first label of each receiver plays 6140 (candidate), second 6100 (partner)", "loop_sha256": "%s"}\n' \
  "$ANCHOR" "$END_S" "$SEG" "$K2" "$K3" "$KILL2" "$(echo $KILL3 | sed 's/ /", "/g')" "$(sha256sum < "$LOOP" | cut -d' ' -f1)" > "$RUN/plan.json"
python3 -I "$HERE/dryrun_check.py" --predict "$RUN" > "$RUN/PREDICTIONS.txt" || { echo "STOP: prediction failed"; exit 2; }
echo "predictions written before the loops start ($RUN/PREDICTIONS.txt):"; sed 's/^/  /' "$RUN/PREDICTIONS.txt"

# ---- launch the four loops (directly, as the starter does) ----
declare -A P
IFS='|' read -r -a SP <<< "$SPECS"
for spec in "${SP[@]}"; do
  set -- $spec
  setsid nohup bash "$LOOP" "$1" "$2" "$3" "$ENDHM" "$RUN" "$ANCHOR" "$SEG" >> "$RUN/$3.loop.log" 2>&1 < /dev/null &
done
sleep 2
find_loop() {  # PID of our loop with label $1 writing into RUN
  local p
  for p in $(pgrep -f 'record_loop_grid\.sh '); do
    argv "$p"; [ "${A[1]:-}" = "$LOOP" ] && [ "${A[4]:-}" = "$1" ] && [ "$(seen_by "$p" "${A[6]:-}")" = "$ROOT/$RUN" ] && echo "$p"
  done | head -n 1
}
for l in $LABELS; do
  P[$l]=$(find_loop "$l")
  argv "${P[$l]:-0}"; echo "loop $l PID ${P[$l]:-NONE} ni $(ps -o ni= -p "${P[$l]:-0}" | tr -d ' '): ${A[*]}"
  ev "\"ev\": \"launch\", \"label\": \"$l\", \"pid\": ${P[$l]:-0}, \"t\": $(now_f)"
done
echo "${P[*]}" > "$RUN/loop.pids"

recorder_of() {  # PID of the python recorder under our loop $1 (descendant whose argv[0] is not timeout), else empty
  local q c todo=$1
  while [ -n "$todo" ]; do
    set -- $todo; q=$1; shift; todo="$*"
    for c in $(pgrep -P "$q"); do
      argv "$c"
      if [ "${A[0]##*/}" != timeout ] && printf '%s\n' "${A[@]}" | grep -q 'scripts/record_ubersdr_iq\.py$'; then echo "$c"; return 0; fi
      todo="$todo $c"
    done
  done
}
outfile() { argv "$1"; local i; for i in "${!A[@]}"; do [ "${A[$i]}" = --out ] && echo "${A[$((i + 1))]}"; done; }
until_t() { while [ "$(date -u +%s)" -lt "$1" ]; do sleep 0.2; done; }
kill_recorders() {  # kill_recorders CELL LABEL...  (SIGINT, then SIGTERM after 5 s if still alive)
  local cell=$1 l r f t; shift
  declare -A R=()
  for l in "$@"; do
    r=$(recorder_of "${P[$l]}")
    if [ -z "$r" ]; then echo "cell $cell: no recorder running under loop $l (${P[$l]}); nothing killed"; ev "\"ev\": \"nokill\", \"cell\": $cell, \"label\": \"$l\", \"t\": $(now_f)"; continue; fi
    R[$l]=$r
  done
  for l in "${!R[@]}"; do
    r=${R[$l]}; f=$(outfile "$r"); t=$(now_f)
    kill -INT "$r" && echo "cell $cell: SIGINT to recorder $r of $l (${f##*/}) at $(date -u +%T)"
    ev "\"ev\": \"kill\", \"cell\": $cell, \"label\": \"$l\", \"pid\": $r, \"file\": \"${f##*/}\", \"sig\": \"INT\", \"t\": $t"
  done
  for l in "${!R[@]}"; do
    r=${R[$l]}; for i in $(seq 25); do [ -e "/proc/$r" ] || break; sleep 0.2; done
    if [ -e "/proc/$r" ] && [ "$(outfile "$r")" != "" ]; then
      kill -TERM "$r" && echo "cell $cell: recorder $r of $l still alive 5 s after SIGINT: SIGTERM"; ev "\"ev\": \"escalate\", \"cell\": $cell, \"label\": \"$l\", \"pid\": $r, \"t\": $(now_f)"
    fi
  done
}
until_t $((ANCHOR + SEG + K2)); kill_recorders 2 $KILL2
until_t $((ANCHOR + 2 * SEG + K3)); kill_recorders 3 $KILL3

# ---- wait for the loops to exit (deadline END + 90 s), then for recorders ----
declare -A X=()
while :; do
  for l in $LABELS; do
    [ -n "${X[$l]:-}" ] && continue
    argv "${P[$l]:-0}"
    if [ "${A[1]:-}" != "$LOOP" ]; then X[$l]=$(now_f); echo "loop $l exited at $(date -u +%T)"; ev "\"ev\": \"exit\", \"label\": \"$l\", \"t\": ${X[$l]}"; fi
  done
  [ "${#X[@]}" = 4 ] && break
  if [ "$(date -u +%s)" -ge $((END_S + 90)) ]; then
    for l in $LABELS; do
      [ -n "${X[$l]:-}" ] && continue
      r=$(recorder_of "${P[$l]}")
      echo "FAIL: loop $l (${P[$l]}) still runs at END + 90 s: SIGTERM to it${r:+ and its recorder $r}"
      ev "\"ev\": \"overrun\", \"label\": \"$l\", \"t\": $(now_f)"; kill -TERM "${P[$l]}" $r
    done
    sleep 2; break
  fi
  sleep 1
done
left() { local p; for p in $(pgrep -f 'record_ubersdr_iq\.py '); do o=$(outfile "$p"); [ -n "$o" ] && [ "$(seen_by "$p" "$(dirname -- "$o")")" = "$ROOT/$RUN" ] && echo "$p"; done; }
n=$(left | wc -w); ev "\"ev\": \"recorders_left\", \"n\": $n, \"t\": $(now_f)"
echo "recorders of this run left after the loops exited: $n"
if [ "$n" -gt 0 ]; then sleep 60; for p in $(left); do argv "$p"; echo "SIGTERM to leftover recorder $p: ${A[*]}"; kill -TERM "$p"; done; fi

# ---- check (receipts' status fields and file names only), then delete the WAVs unopened ----
python3 -I "$HERE/dryrun_check.py" "$RUN" > "$RUN/check.txt" 2>&1; rc=$?
cat "$RUN/check.txt"
find "$RUN" -maxdepth 1 -type f -name '*.wav' -delete
echo "WAVs deleted unopened; receipts, timing files and logs kept in $RUN. dryrun exit $rc at $(date -u +%FT%TZ)"
exit $rc
