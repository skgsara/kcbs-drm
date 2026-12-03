#!/bin/bash
# Record one UberSDR iq48 stream in segments until END_UTC (HH:MM), restarting after a drop.
#   bash examples/dec03/capture/record_loop.sh ORIGIN FREQ_HZ LABEL END_UTC OUTDIR [SEGMENT_S]
set -u
ORIGIN=$1; FREQ=$2; LABEL=$3; END=$4; OUT=$5; SEG=${6:-1200}
cd "$(dirname "$0")/../../.."
end_s=$(date -u -d "today $END" +%s)
mkdir -p "$OUT"
while :; do
  now=$(date -u +%s); left=$(( end_s - now ))
  [ "$left" -le 5 ] && break
  dur=$(( left < SEG ? left : SEG ))
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  f="$OUT/${LABEL}-${stamp}.wav"
  PYTHONDONTWRITEBYTECODE=1 timeout $(( dur + 60 )) work/venv-rec/bin/python scripts/record_ubersdr_iq.py "$ORIGIN" \
      --frequency-hz "$FREQ" --seconds "$dur" --ubersdr-source work/ext/ka9q_ubersdr --out "$f" --packet-timing > "$f.json" 2>&1
  [ -s "$f" ] || rm -f "$f"
  sleep 3
done
