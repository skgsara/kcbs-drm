#!/bin/bash
# Amendment-2 evaluation of hidden-role listener v3 on one recording session (addenda.md, amendment 2).
#   bash examples/dec03/capture/amend2/run_capture_eval2.sh RAW_DIR FROM_STAMP TO_STAMP OUT [RX]
# Same as ../run_capture_eval.sh (frozen) except:
#   - each candidate's 6100 partner gets the coherent KCBS-carrier reference (am_coherent.py), and a
#     candidate is kept only if that carrier stands at least 20 dB above the median bin within +-200 Hz;
#   - the alignment centre comes from the group-counter clock (counter_centre.py), not --centre-from.
# Everything else (passage rule, choice, listeners, scoring, rule) is the frozen code, unchanged.
set -euo pipefail
RAW=$1; FROM=$2; TO=$3; OUT=$4; RX=${5:-jl1edu}
cd "$(dirname "$0")/../../../.."
PY="env PYTHONDONTWRITEBYTECODE=1 work/venv311/bin/python"
CAP=examples/dec03/capture
MIN_LINE_DB=20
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
jget() { $PY -c "import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])" "$1" "$2"; }

# 1. Candidate segments: 6140 with a same-receiver 6100 partner (stamps within 10 s), both >= 140 s,
#    and the partner's KCBS carrier >= MIN_LINE_DB over the median bin.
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
  $PY $CAP/amend2/am_coherent.py "$am" "$OUT/am-$stamp.wav" > "$OUT/am-$stamp.json"
  line=$(jget "$OUT/am-$stamp.json" kcbs_line_over_median_db)
  if ! $PY -c "import sys; sys.exit(0 if float(sys.argv[1]) >= float(sys.argv[2]) else 1)" "$line" "$MIN_LINE_DB"; then
    echo "skip $stamp: KCBS carrier $line dB over median"; continue
  fi
  echo "keyed_listen $stamp ($s1 s, KCBS carrier $line dB)"
  $PY scripts/keyed_listen.py "$f" "$OUT/keyed-$stamp" > "$OUT/keyed-$stamp.log" 2>&1 &
  pids+=($!); keyed+=("$OUT/keyed-$stamp")
done
ok=()
for i in "${!pids[@]}"; do
  if wait "${pids[$i]}"; then ok+=("${keyed[$i]}"); else echo "keyed_listen failed: ${keyed[$i]} (see log)"; fi
done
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
centre=$($PY $CAP/amend2/counter_centre.py "$chosen" "$am_iq.timing.csv")
echo "$centre" > "$OUT/centre.txt"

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
$PY $CAP/score_capture.py score "$chosen" "$OUT/am.wav" "$OUT/scores.json" "${args[@]}" \
    --centre "$centre" --rule-v3 solver_p_g base shuffled_all_p_g v1_solver_p_g | tee "$OUT/scores.log"
