#!/bin/bash
# Start the four frozen record loops (JL1EDU and Edogawa, 6140 and 6100 kHz) at START_UTC, until END_HHMM.
#   bash examples/dec03/capture/amend2/start_session.sh START_UTC END_HHMM OUTDIR
# START_UTC is a full date-time, 2026-12-04T00:25:00Z or 20261204T002500Z. END_HHMM is read by
# record_loop.sh as "today HH:MM" when each loop starts, so a session must not cross midnight UTC.
# The script checks both before waiting and refuses a session that would record less than 10 minutes.
set -euo pipefail
START=$1; END=$2; OUT=$3
cd "$(dirname "$0")/../../../.."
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
echo "waiting: loops start $(date -u -d "@$from" +%FT%TZ), end $(date -u -d "@$end" +%FT%TZ), into $OUT"
while [ "$(date -u +%s)" -lt "$start" ]; do sleep 30; done
mkdir -p "$OUT"
for spec in "https://ubersdr.jl1edu.freeddns.org 6140000 jl1edu-6140" "https://ubersdr.jl1edu.freeddns.org 6100000 jl1edu-6100" \
            "https://7l4iou.tunnel.ubersdr.org 6140000 edo-6140" "https://7l4iou.tunnel.ubersdr.org 6100000 edo-6100"; do
  set -- $spec
  setsid nohup bash examples/dec03/capture/record_loop.sh "$1" "$2" "$3" "$END" "$OUT" > "$OUT/$3.loop.log" 2>&1 &
done
echo "started $(date -u +%FT%TZ)"
