#!/bin/bash
# Start the four frozen record loops (JL1EDU and Edogawa, 6140 and 6100 kHz) at START_UTC, until END_UTC.
#   bash examples/dec03/capture/amend2/start_session.sh START_UTC END_HHMM OUTDIR
# START_UTC is a full date-time (e.g. 2026-12-04T00:25:00Z); END_HHMM is read by record_loop.sh as
# "today HH:MM" at each loop start, so a session must not cross midnight UTC.
set -u
START=$1; END=$2; OUT=$3
cd "$(dirname "$0")/../../../.."
start=$(date -u -d "$START" +%s)
while [ "$(date -u +%s)" -lt "$start" ]; do sleep 30; done
mkdir -p "$OUT"
for spec in "https://ubersdr.jl1edu.freeddns.org 6140000 jl1edu-6140" "https://ubersdr.jl1edu.freeddns.org 6100000 jl1edu-6100" \
            "https://7l4iou.tunnel.ubersdr.org 6140000 edo-6140" "https://7l4iou.tunnel.ubersdr.org 6100000 edo-6100"; do
  set -- $spec
  setsid nohup bash examples/dec03/capture/record_loop.sh "$1" "$2" "$3" "$END" "$OUT" > "$OUT/$3.loop.log" 2>&1 &
done
echo "started $(date -u +%FT%TZ)"
