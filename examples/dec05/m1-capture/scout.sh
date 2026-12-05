#!/bin/bash
# One scout round: JL1EDU and Edogawa x 6140 and 3205 kHz at once, SECS seconds each (SCOUT.md).
#   bash examples/dec05/m1-capture/scout.sh ROUND_LABEL SECS OUTDIR
set -u
ROUND=$1; SECS=$2; OUT=$3
cd "$(dirname "$0")/../../.."
mkdir -p "$OUT"
JL=https://ubersdr.jl1edu.freeddns.org; ED=https://7l4iou.tunnel.ubersdr.org
for spec in "$JL 6140000 jl1edu-6140" "$ED 6140000 edo-6140" "$JL 3205000 jl1edu-3205" "$ED 3205000 edo-3205"; do
  set -- $spec
  f="$OUT/$3-$ROUND-$(date -u +%Y%m%dT%H%M%SZ).wav"
  PYTHONDONTWRITEBYTECODE=1 nice -n 10 timeout $((SECS + 60)) work/venv-rec/bin/python scripts/record_ubersdr_iq.py "$1" \
      --frequency-hz "$2" --seconds "$SECS" --ubersdr-source work/ext/ka9q_ubersdr --out "$f" --packet-timing > "$f.json" 2> "$f.err" &
done
wait
for f in "$OUT"/*-"$ROUND"-*.wav; do [ -s "$f" ] || { echo "EMPTY $f"; rm -f "$f"; }; done
echo "round $ROUND finished $(date -u +%H:%M:%S)"
