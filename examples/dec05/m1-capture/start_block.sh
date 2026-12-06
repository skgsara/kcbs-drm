#!/bin/bash
# M1 registered capture (docs/M1-capture-plan-2026-12-05.md): start the four grid record loops (JL1EDU and Edogawa,
# 6140 and 3205 kHz) at START_UTC, until END_HHMM. Identical to amend3/start_session_grid.sh except for the channel
# list (3205 kHz replaces the 6100 kHz AM line); the loop script it launches is amend3/record_loop_grid.sh unchanged.
#   bash examples/dec05/m1-capture/start_block.sh START_UTC END_HHMM OUTDIR
# START_UTC is a full date-time, 2026-12-04T00:25:00Z or 20261204T002500Z. END_HHMM is read by
# record_loop_grid.sh as "today HH:MM" when each loop starts, so a session must not cross midnight UTC.
# The script checks both before waiting and refuses a session that would record less than 10 minutes.
# Amendment 3: every loop gets START (epoch seconds) as its grid ANCHOR, also when it starts late or is restarted.
# It refuses, before waiting and again just before launching, while any record_loop.sh or record_loop_grid.sh
# process writes into OUTDIR, or any other start_session.sh or start_session_grid.sh waiter is armed for OUTDIR.
# Loop logs are appended to, so a restart keeps the earlier runs' logs.
# Block records (ANALYSIS-SPEC 1.6 item 6 and 4.9 item 0, stage-2 edit of 2026-12-06; the loop script is not touched):
# at block start, after the last busy/waiter check and before any loop is launched, the script writes OUTDIR/start_end.txt
# (three lines: start_utc=YYYY-MM-DDTHH:MM:SSZ, end_utc=YYYY-MM-DDTHH:MM:SSZ, end_hhmm=HH:MM; START normalised, END resolved on
# START's date) and appends one line block_id,start_utc,end_utc to examples/dec05/m1-capture/results/session/recorded-blocks.txt
# (block_id = START as YYYYMMDDTHHMMSSZ). A restart of the same block (same START, same END) rewrites nothing and adds no second
# line; a start_end.txt or a registry line for the same block_id with other values, or a registry that cannot be written, makes the
# script refuse BEFORE the wait (read-only checks, repeated at launch) and before any loop starts. The registry line is committed by explicit path by whoever starts the block.
set -euo pipefail
START=$1; END=$2; OUT=$3
cd "$(dirname "$0")/../../.."
busy() {  # PIDs of record_loop.sh / record_loop_grid.sh processes whose OUTDIR (5th argument) is OUT
  local p a
  for p in $(pgrep -f 'record_loop(_grid)?\.sh ' || true); do
    a=(); mapfile -d '' a 2>/dev/null < "/proc/$p/cmdline" || continue
    case "${a[1]:-}" in record_loop.sh|*/record_loop.sh|record_loop_grid.sh|*/record_loop_grid.sh) ;; *) continue ;; esac
    [ "${#a[@]}" -ge 7 ] && [ "$(cd "/proc/$p/cwd" 2>/dev/null && realpath -m -- "${a[6]}")" = "$(realpath -m -- "$OUT")" ] && echo "$p"
  done
  return 0
}
waiters() {  # PIDs of other start_session.sh / start_session_grid.sh processes whose OUTDIR (3rd argument) is OUT
  local p q a
  for p in $(pgrep -f 'start_session(_grid)?\.sh ' || true); do
    q=$p; while [ "${q:-0}" -gt 1 ] && [ "$q" != "$$" ]; do q=$(awk '$1 == "PPid:" {print $2}' "/proc/$q/status" 2>/dev/null); done
    [ "$q" = "$$" ] && continue  # this script or one of its own subshells
    a=(); mapfile -d '' a 2>/dev/null < "/proc/$p/cmdline" || continue
    case "${a[1]:-}" in start_session.sh|*/start_session.sh|start_session_grid.sh|*/start_session_grid.sh) ;; *) continue ;; esac
    [ "${#a[@]}" -ge 5 ] && [ "$(cd "/proc/$p/cwd" 2>/dev/null && realpath -m -- "${a[4]}")" = "$(realpath -m -- "$OUT")" ] && echo "$p"
  done
  return 0
}
if [[ "$START" =~ ^([0-9]{4})([0-9]{2})([0-9]{2})T([0-9]{2})([0-9]{2})([0-9]{2})Z$ ]]; then
  START="${BASH_REMATCH[1]}-${BASH_REMATCH[2]}-${BASH_REMATCH[3]}T${BASH_REMATCH[4]}:${BASH_REMATCH[5]}:${BASH_REMATCH[6]}Z"
fi
[[ "$START" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T ]] || { echo "START must include the date: $START" >&2; exit 2; }
[[ "$END" =~ ^[0-9]{2}:[0-9]{2}$ ]] || { echo "END must be HH:MM: $END" >&2; exit 2; }
start=$(date -u -d "$START" +%s) || { echo "cannot parse START: $START" >&2; exit 2; }
end=$(date -u -d "$(date -u -d "@$start" +%F) $END" +%s)
now=$(date -u +%s)
from=$(( start > now ? start : now ))
if [ "$(date -u -d "@$from" +%F)" != "$(date -u -d "@$start" +%F)" ] || [ "$end" -le $(( from + 600 )) ]; then
  echo "refused: loops would start $(date -u -d "@$from" +%FT%TZ) and end $(date -u -d "@$end" +%FT%TZ)" >&2; exit 2
fi
[ -z "$(busy)" ] || { echo "refused: record loops already write into $OUT: PID $(busy | tr '\n' ' ')" >&2; exit 2; }
[ -z "$(waiters)" ] || { echo "refused: another waiter is armed for $OUT: PID $(waiters | tr '\n' ' ')" >&2; exit 2; }
block_id=$(date -u -d "@$start" +%Y%m%dT%H%M%SZ)
start_iso=$(date -u -d "@$start" +%FT%TZ); end_iso=$(date -u -d "@$end" +%FT%TZ)
se=$(printf 'start_utc=%s\nend_utc=%s\nend_hhmm=%s\n' "$start_iso" "$end_iso" "$END")
reg=examples/dec05/m1-capture/results/session/recorded-blocks.txt
records_ok() {  # read-only checks of the block records; run before the wait and again at launch (exit 2 on a conflict)
  if [ -e "$OUT/start_end.txt" ]; then
    [ "$(cat "$OUT/start_end.txt")" = "$se" ] || { echo "refused: $OUT/start_end.txt belongs to another block (START/END differ); restart with the original START and END or use a new OUTDIR" >&2; exit 2; }
  fi
  if grep -q "^$block_id," "$reg" 2>/dev/null; then
    grep -qxF "$block_id,$start_iso,$end_iso" "$reg" || { echo "refused: $reg already holds block $block_id with other START/END" >&2; exit 2; }
  fi
}
records_ok
{ mkdir -p "$(dirname "$reg")" && [ -w "$(dirname "$reg")" ] && { [ ! -e "$reg" ] || [ -w "$reg" ]; }; } || { echo "refused: cannot write $reg" >&2; exit 2; }
echo "waiting: loops start $(date -u -d "@$from" +%FT%TZ), end $(date -u -d "@$end" +%FT%TZ), into $OUT"
while [ "$(date -u +%s)" -lt "$start" ]; do sleep 30; done
[ -z "$(busy)" ] || { echo "refused at $(date -u +%FT%TZ): record loops already write into $OUT: PID $(busy | tr '\n' ' ')" >&2; exit 2; }
[ -z "$(waiters)" ] || { echo "refused at $(date -u +%FT%TZ): another waiter is armed for $OUT: PID $(waiters | tr '\n' ' ')" >&2; exit 2; }
mkdir -p "$OUT"
records_ok
[ -e "$OUT/start_end.txt" ] || printf '%s\n' "$se" > "$OUT/start_end.txt"
if ! grep -q "^$block_id," "$reg" 2>/dev/null; then
  [ ! -s "$reg" ] || [ -z "$(tail -c1 "$reg")" ] || echo >> "$reg"  # a registry without a final newline gets one first
  printf '%s,%s,%s\n' "$block_id" "$start_iso" "$end_iso" >> "$reg"
fi
for spec in "https://ubersdr.jl1edu.freeddns.org 6140000 jl1edu-6140" "https://ubersdr.jl1edu.freeddns.org 3205000 jl1edu-3205" \
            "https://7l4iou.tunnel.ubersdr.org 6140000 edo-6140" "https://7l4iou.tunnel.ubersdr.org 3205000 edo-3205"; do
  set -- $spec
  setsid nohup bash examples/dec03/capture/amend3/record_loop_grid.sh "$1" "$2" "$3" "$END" "$OUT" "$start" >> "$OUT/$3.loop.log" 2>&1 &
done
echo "started $(date -u +%FT%TZ) block $block_id (registry line in $reg: commit it by explicit path)"
