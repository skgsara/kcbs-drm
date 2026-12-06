#!/bin/bash
# Capture watcher (docs/M1-capture-plan-2026-12-05.md §9).  Run with run_in_background so the container stays busy.
#   bash examples/dec05/m1-capture/watch.sh RECDIR END_EPOCH [STATUS_FILE] [--once]
# Every 60 s it looks at RECDIR/*.wav and, every 5th pass, appends one status line to STATUS_FILE (default RECDIR/watch.log):
#   cells and bytes per channel, age of the newest write, free disk, recorder processes.
# It EXITS (and so wakes the session) with a line starting ALERT or DONE when:
#   ALERT silent    a channel has written nothing for STALE_S (900 s) while the capture should still be running;
#   ALERT disk      free disk under MIN_FREE_GB (10);
#   ALERT recorders no recorder process is left before END_EPOCH;
#   DONE            END_EPOCH has passed and no recorder is left.
# The channel names are inside this file on purpose, not on its command line: a status or run wrapper that greps
# for them must not mistake the watcher for a recorder.
set -u
DIR=$1; END=$2; LOG=${3:-$DIR/watch.log}; ONCE=${4:-}
CHANNELS="jl1edu-6140 edo-6140 jl1edu-3205 edo-3205"
STALE_S=900; MIN_FREE_GB=10; GRACE_S=300
START=$(date -u +%s); pass=0
status() {
  local now line="" ch n b newest age
  now=$(date -u +%s)
  for ch in $CHANNELS; do
    n=$(ls "$DIR"/"$ch"-*.wav 2>/dev/null | wc -l)
    b=$(du -cb "$DIR"/"$ch"-*.wav 2>/dev/null | tail -1 | cut -f1); b=${b:-0}
    newest=$(ls -t "$DIR"/"$ch"-*.wav 2>/dev/null | head -1)
    # A file written after $now was read gives -1 (the recorder wrote during this pass): that is age 0, not "no file".
    if [ -n "$newest" ]; then age=$(( now - $(stat -c %Y "$newest") )); [ "$age" -lt 0 ] && age=0; else age=-1; fi
    line="$line $ch:${n}f/$(( b / 1048576 ))MB/age${age}s"
    eval "AGE_$(echo "$ch" | tr - _)=$age"
  done
  FREE_GB=$(df -BG --output=avail "$DIR" | tail -1 | tr -dc 0-9)
  # Between two grid cells (about 8 s at each 20-minute boundary) no record_ubersdr_iq.py runs, but the four record_loop_grid.sh
  # loops are alive and start the next cell: count both, or the boundary gives a false "ALERT recorders none running".
  RECS=$(pgrep -f "[r]ecord_ubersdr_iq.py|[r]ecord_loop_grid.sh" | wc -l)
  echo "$(date -u +%FT%TZ)${line} free=${FREE_GB}G recorders=${RECS}"
}
while :; do
  now=$(date -u +%s)
  if [ $(( pass % 5 )) -eq 0 ] || [ -n "$ONCE" ]; then status | tee -a "$LOG"; else status > /dev/null; fi
  [ -n "$ONCE" ] && exit 0
  if [ "$now" -ge "$END" ] && [ "$RECS" -eq 0 ]; then echo "DONE capture finished $(date -u +%T)"; exit 0; fi
  if [ "${FREE_GB:-999}" -lt "$MIN_FREE_GB" ]; then echo "ALERT disk ${FREE_GB}G free"; exit 1; fi
  if [ "$now" -lt "$END" ] && [ $(( now - START )) -gt "$GRACE_S" ]; then
    [ "$RECS" -eq 0 ] && { echo "ALERT recorders none running before the end"; exit 1; }
    for ch in $CHANNELS; do
      v="AGE_$(echo "$ch" | tr - _)"; a=${!v}
      if [ "$a" -lt 0 ] || [ "$a" -gt "$STALE_S" ]; then echo "ALERT silent $ch (newest write ${a}s ago)"; exit 1; fi
    done
  fi
  pass=$(( pass + 1 )); sleep 60
done
