#!/bin/bash
# Start the 20:00-22:30 UTC development probe (examples/dec04/streams/PLAN.md): 6140 and 6100 kHz IQ on
# JL1EDU and Edogawa, and the three Koryo Front HLS streams. Waits until START (HH:MM:SS UTC) first.
#   nohup bash examples/dec04/streams/start_probe.sh 19:59:30 22:30 work/streams/probe-2000 > LOG 2>&1 &
set -u
START=$1; END=$2; OUT=$3
cd "$(dirname "$0")/../../.."
mkdir -p "$OUT"
while [ "$(date -u +%s)" -lt "$(date -u -d "today $START" +%s)" ]; do sleep 5; done
JL=https://ubersdr.jl1edu.freeddns.org; ED=https://7l4iou.tunnel.ubersdr.org
for spec in "$JL 6140000 jl1edu-6140" "$ED 6140000 edo-6140" "$JL 6100000 jl1edu-6100" "$ED 6100000 edo-6100"; do
  set -- $spec
  nohup nice -n 10 bash examples/dec03/capture/record_loop.sh "$1" "$2" "$3" "$END" "$OUT/iq" 1200 > "$OUT/$3.log" 2>&1 &
done
END_ISO="$(date -u -d "today $END" +%Y-%m-%dT%H:%M:%SZ)"
nohup nice -n 10 python3 -I examples/dec04/streams/hls_record.py "$OUT/streams" "$END_ISO" \
  kcbs=https://live.koryocdn.org/kcbs/index.m3u8 kcbs3=https://live.koryocdn.org/kcbs3/index.m3u8 \
  pyfm=https://live.koryocdn.org/pyfm/index.m3u8 > "$OUT/streams.log" 2>&1 &
echo "started $(date -u +%H:%M:%S) until $END"
