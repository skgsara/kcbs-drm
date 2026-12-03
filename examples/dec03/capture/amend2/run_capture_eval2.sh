#!/bin/bash
# Amendment-2 evaluation of hidden-role listener v3 on one recording session (addenda.md, amendment 2).
#   bash examples/dec03/capture/amend2/run_capture_eval2.sh RAW_DIR FROM_STAMP TO_STAMP OUT [RX]
# Same as ../run_capture_eval.sh (frozen) except:
#   - a candidate's 6100 partner must also run to within 10 s of the 6140 segment's end;
#   - each candidate's 6100 partner gets the coherent KCBS-carrier reference (am_coherent.py), and a
#     candidate is kept only if, in every 60 s block of the partner, the KCBS carrier stands at least
#     20 dB above the median bin within +-200 Hz and at least 10 dB above any other carrier there;
#   - the alignment centre comes from the group-counter clock (counter_centre.py), not --centre-from,
#     and the run gives no evaluation if that clock disagrees with the chosen 6140 recording;
#   - before any listener, ref_check.py checks the reference on keyed.wav alone: coarse peak >= 0.45,
#     the frozen runner-up rule, and every primary window >= 0.5 x the peak, else no evaluation.
# Everything else (passage rule, choice, listeners, scoring, rule) is the frozen code, unchanged.
# Also: at most 3 keyed_listen jobs at once; a partner on which am_coherent fails is screened out; after a
# scored run, the frozen envelope reference is scored as well (scores-envelope.json, descriptive only).
# Exit codes: 0 scored (the run decides); 3 no usable segment, 4 no valid passage, 5 counter clock
# inconsistent, 8 reference check failed, 7 alignment void (each: no evaluation). Any other non-zero
# exit (6: a keyed_listen job killed by a signal) is an infrastructure failure, as amendment.md says.
set -euo pipefail
RAW=$1; FROM=$2; TO=$3; OUT=$4; RX=${5:-jl1edu}
cd "$(dirname "$0")/../../../.."
PY="env PYTHONDONTWRITEBYTECODE=1 work/venv311/bin/python"
CAP=examples/dec03/capture
MIN_LINE_DB=20
MIN_OTHER_DB=10
MAX_JOBS=3
mkdir "$OUT"
partner() {  # the same receiver's 6100 segment whose stamp is within 10 s of the 6140 stamp, else nothing
  $PY -c "
import sys, pathlib, datetime as d
f = lambda s: d.datetime.strptime(s, '%Y%m%dT%H%M%SZ')
t = f(sys.argv[2]); best = None
for p in sorted(pathlib.Path(sys.argv[1]).glob(sys.argv[3] + '-6100-*.wav')):
    s = p.stem.split('-')[-1]
    dt = abs((f(s) - t).total_seconds())
    if dt <= 10 and (best is None or dt < best[0]): best = (dt, p)
print(best[1] if best else '')" "$RAW" "$1" "$RX"
}
seconds() { $PY -c "import json,sys; print(json.load(open(sys.argv[1])).get('sample_seconds', 0))" "$1" 2>/dev/null || echo 0; }
covers() {  # partner (stamp $3, $4 s) ends no more than 10 s before the 6140 segment (stamp $1, $2 s)
  $PY -c "
import sys, datetime as d
f = lambda s: d.datetime.strptime(s, '%Y%m%dT%H%M%SZ').timestamp()
sys.exit(0 if f(sys.argv[3]) + float(sys.argv[4]) >= f(sys.argv[1]) + float(sys.argv[2]) - 10 else 1)" "$@"
}
jget() { $PY -c "import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])" "$1" "$2"; }

# 1. Candidate segments: 6140 with a same-receiver 6100 partner (stamps within 10 s), both >= 140 s,
#    the partner ending within 10 s of the 6140 end, and the partner's KCBS carrier, in every 60 s
#    block, >= MIN_LINE_DB over the median bin and >= MIN_OTHER_DB over any other carrier.
keyed=(); pids=()
for f in "$RAW"/"$RX"-6140-*.wav; do
  stamp=${f##*/"$RX"-6140-}; stamp=${stamp%.wav}
  [[ "$stamp" < "$FROM" || "$stamp" > "$TO" ]] && continue
  am=$(partner "$stamp")
  [ -n "$am" ] && [ -s "$am" ] || { echo "skip $stamp: no 6100 partner"; continue; }
  echo "$am" > "$OUT/partner-$stamp.txt"
  s1=$(seconds "$f.json"); s2=$(seconds "$am.json")
  if ! $PY -c "import sys; sys.exit(0 if min(float(sys.argv[1]), float(sys.argv[2])) >= 140 else 1)" "$s1" "$s2"; then
    echo "skip $stamp: $s1 s / $s2 s"; continue
  fi
  amstamp=${am##*/"$RX"-6100-}; amstamp=${amstamp%.wav}
  if ! covers "$stamp" "$s1" "$amstamp" "$s2"; then
    echo "skip $stamp: partner $amstamp ($s2 s) ends more than 10 s before the 6140 segment ($s1 s)"; continue
  fi
  if ! $PY $CAP/amend2/am_coherent.py "$am" "$OUT/am-$stamp.wav" > "$OUT/am-$stamp.json" 2> "$OUT/am-$stamp.log"; then
    echo "skip $stamp: am_coherent failed (see am-$stamp.log)"; continue
  fi
  line=$(jget "$OUT/am-$stamp.json" kcbs_min_block_over_median_db)
  other=$(jget "$OUT/am-$stamp.json" kcbs_min_block_re_other_db)
  if ! $PY -c "import sys; a = [float(v) for v in sys.argv[1:]]; sys.exit(0 if a[0] >= a[2] and a[1] >= a[3] else 1)" \
      "$line" "$other" "$MIN_LINE_DB" "$MIN_OTHER_DB"; then
    echo "skip $stamp: KCBS carrier, worst 60 s block: $line dB over median, $other dB over other carriers"; continue
  fi
  echo "keyed_listen $stamp ($s1 s, KCBS carrier worst block $line dB over median, $other dB over others)"
  while :; do
    running=0
    for p in "${pids[@]+"${pids[@]}"}"; do kill -0 "$p" 2>/dev/null && running=$((running + 1)); done
    [ "$running" -lt "$MAX_JOBS" ] && break
    sleep 5
  done
  $PY scripts/keyed_listen.py "$f" "$OUT/keyed-$stamp" > "$OUT/keyed-$stamp.log" 2>&1 &
  pids+=($!); keyed+=("$OUT/keyed-$stamp")
done
ok=(); killed=0
for i in "${!pids[@]}"; do
  st=0; wait "${pids[$i]}" || st=$?
  if [ "$st" -eq 0 ]; then ok+=("${keyed[$i]}")
  elif [ "$st" -ge 128 ]; then echo "keyed_listen killed by a signal (status $st): ${keyed[$i]}"; killed=1
  else echo "keyed_listen failed (status $st): ${keyed[$i]} (see log)"; fi
done
[ "$killed" -eq 0 ] || { echo "infrastructure failure: a keyed_listen job was killed"; exit 6; }
keyed=("${ok[@]+"${ok[@]}"}")
[ ${#keyed[@]} -gt 0 ] || { echo "no usable segment"; exit 3; }

# 2. Capture choice (transport only; frozen).
$PY $CAP/score_capture.py choose "${keyed[@]}" | tee "$OUT/choose.log"
chosen=$(awk '/^chosen /{print $2}' "$OUT/choose.log")
[ "$chosen" != "None" ] || { echo "no segment satisfies the passage rule: no evaluation"; exit 4; }
stamp=${chosen##*/keyed-}
am_iq=$(cat "$OUT/partner-$stamp.txt")
cp "$OUT/am-$stamp.wav" "$OUT/am.wav"; cp "$OUT/am-$stamp.json" "$OUT/am.json"
$PY $CAP/score_capture.py select "$chosen" --json "$OUT/selection.json" > /dev/null
f6140="$RAW/$RX-6140-$stamp.wav"
st=0
centre=$($PY $CAP/amend2/counter_centre.py "$chosen" "$am_iq.timing.csv" "$f6140") || st=$?
if [ "$st" -eq 5 ]; then echo "counter clock inconsistent with $f6140: no evaluation"; exit 5; fi
[ "$st" -eq 0 ] || { echo "counter_centre failed (status $st)"; exit "$st"; }
echo "$centre" > "$OUT/centre.txt"
st=0
$PY $CAP/amend2/ref_check.py "$chosen" "$OUT/am.wav" "$centre" "$OUT/ref_check.json" > "$OUT/ref_check.log" 2>&1 || st=$?
cat "$OUT/ref_check.log"
if [ "$st" -eq 8 ]; then echo "reference check failed: no evaluation"; exit 8; fi
[ "$st" -eq 0 ] || { echo "ref_check failed (status $st)"; exit "$st"; }

# 3. Listeners: v3 (primary solver_p_g) and v1 for comparison (frozen).
$PY examples/dec03/live-v2/hidden_listen_v2.py "$chosen" "$OUT/v3" \
    --model work/dec03-rerank/model-v3-signed-nostatic.pkl > "$OUT/v3.log" 2>&1 &
p3=$!
$PY examples/dec03/live/hidden_listen.py "$chosen" "$OUT/v1" > "$OUT/v1.log" 2>&1 &
p1=$!
wait $p3; wait $p1

# 4. Score once (frozen scorer; centre from the counter clock).
args=()
for p in base base_g solver_p_g solver_all_p_g shuffled_all_p_g; do args+=("$p=$OUT/v3/$p.wav"); done
args+=("v1_solver_p_g=$OUT/v1/solver_p_g.wav" "v1_solver_all_p_g=$OUT/v1/solver_all_p_g.wav")
st=0
$PY $CAP/score_capture.py score "$chosen" "$OUT/am.wav" "$OUT/scores.json" "${args[@]}" \
    --centre "$centre" --rule-v3 solver_p_g base shuffled_all_p_g v1_solver_p_g 2>&1 | tee "$OUT/scores.log" || st=$?
if [ "$st" -ne 0 ]; then
  if [ -s "$OUT/scores.json" ] && [ "$(jget "$OUT/scores.json" void 2>/dev/null)" = alignment ]; then
    echo "alignment void: no evaluation"; exit 7
  fi
  echo "scorer failed (status $st)"; exit "$st"
fi

# 5. Descriptive only, decides nothing: the same scoring against the frozen envelope reference.
if $PY $CAP/am_envelope.py "$am_iq" "$OUT/am-envelope.wav" > "$OUT/am-envelope.json" 2> "$OUT/am-envelope.log" &&
   $PY $CAP/score_capture.py score "$chosen" "$OUT/am-envelope.wav" "$OUT/scores-envelope.json" "${args[@]}" \
       --centre "$centre" > "$OUT/scores-envelope.log" 2>&1; then
  echo "descriptive envelope-reference scores: $OUT/scores-envelope.json"
else
  echo "descriptive envelope-reference scoring gave no scores (see scores-envelope.log)"
fi
