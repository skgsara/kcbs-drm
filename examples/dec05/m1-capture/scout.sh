#!/bin/bash
# One scout round: JL1EDU and Edogawa x 6140 and 3205 kHz at once, until the round ends (SCOUT.md).
#   bash examples/dec05/m1-capture/scout.sh ROUND_LABEL SECS OUTDIR [END_EPOCH [CHANNEL_FILTER]]
# A dropped connection is re-opened inside the same round (a new file per connection, as the registered grid
# recorder does); the round never runs past its end. END_EPOCH defaults to now+SECS; CHANNEL_FILTER (a grep -E
# pattern on the channel label) restarts only some channels of a round already under way.
set -u
ROUND=$1; SECS=$2; OUT=$3; END=${4:-$(( $(date -u +%s) + SECS ))}; ONLY=${5:-.}
cd "$(dirname "$0")/../../.."
mkdir -p "$OUT"
JL=https://ubersdr.jl1edu.freeddns.org; ED=https://7l4iou.tunnel.ubersdr.org
chan() {   # ORIGIN FREQ_HZ LABEL
  fails=0
  while :; do
    left=$(( END - $(date -u +%s) ))
    [ "$left" -le 20 ] && break
    f="$OUT/$3-$ROUND-$(date -u +%Y%m%dT%H%M%SZ).wav"; t0=$(date -u +%s)
    PYTHONDONTWRITEBYTECODE=1 nice -n 10 timeout $(( left + 60 )) work/venv-rec/bin/python scripts/record_ubersdr_iq.py "$1" \
        --frequency-hz "$2" --seconds "$left" --ubersdr-source work/ext/ka9q_ubersdr --out "$f" --packet-timing > "$f.json" 2> "$f.err"
    [ -s "$f" ] || rm -f "$f"
    # A connection that lasted under 60 s is a failure: back off (10, 20, ... 60 s) rather than hammer a third-party server.
    if [ $(( $(date -u +%s) - t0 )) -lt 60 ]; then fails=$(( fails + 1 )); sleep $(( fails > 6 ? 60 : fails * 10 )); else fails=0; sleep 3; fi
  done
}
for spec in "$JL 6140000 jl1edu-6140" "$ED 6140000 edo-6140" "$JL 3205000 jl1edu-3205" "$ED 3205000 edo-3205"; do
  set -- $spec
  echo "$3" | grep -qE "$ONLY" && chan "$1" "$2" "$3" &
done
wait
echo "round $ROUND finished $(date -u +%H:%M:%S)"
