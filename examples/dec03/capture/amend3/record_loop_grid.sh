#!/bin/bash
# Record one UberSDR iq48 stream in segments until END_UTC (HH:MM), restarting after a drop.
#   bash examples/dec03/capture/amend3/record_loop_grid.sh ORIGIN FREQ_HZ LABEL END_UTC OUTDIR ANCHOR_EPOCH [SEGMENT_S]
# Amendment 3: ../record_loop.sh except where segments are cut. Boundaries are ANCHOR + k*SEGMENT_S, ANCHOR being
# the registered START in epoch seconds (also after a late start or a restart). A segment is stamped with the `now`
# that sizes it and stops GUARD s before the next boundary (or END). If that leaves under MIN s, the loop sleeps
# to the boundary instead, or exits if the stop is END.
set -u
ORIGIN=$1; FREQ=$2; LABEL=$3; END=$4; OUT=$5; ANCHOR=$6; SEG=${7:-1200}
GUARD=10; MIN=140
cd "$(dirname "$0")/../../../.."
end_s=$(date -u -d "today $END" +%s)
mkdir -p "$OUT"
while :; do
  now=$(date -u +%s); left=$(( end_s - now ))
  [ "$left" -le 5 ] && break
  stop=$(( now + SEG - ((now - ANCHOR) % SEG + SEG) % SEG ))  # first boundary ANCHOR + k*SEG after now
  [ "$stop" -gt "$end_s" ] && stop=$end_s
  dur=$(( stop - now - GUARD ))
  if [ "$dur" -lt "$MIN" ]; then
    [ "$stop" -ge "$end_s" ] && break
    sleep $(( stop - now )); continue
  fi
  stamp=$(date -u -d "@$now" +%Y%m%dT%H%M%SZ)
  f="$OUT/${LABEL}-${stamp}.wav"
  PYTHONDONTWRITEBYTECODE=1 timeout $(( dur + 60 )) work/venv-rec/bin/python scripts/record_ubersdr_iq.py "$ORIGIN" \
      --frequency-hz "$FREQ" --seconds "$dur" --ubersdr-source work/ext/ka9q_ubersdr --out "$f" --packet-timing > "$f.json" 2>&1
  [ -s "$f" ] || rm -f "$f"
  sleep 3
done
