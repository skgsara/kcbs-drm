#!/bin/bash
# Descriptive (development-evidence) real-broadcast run of listener v3 on one session-M segment, with the
# frozen capture harness (examples/dec03/capture) unchanged. Session M is opened: nothing here can pass or
# fail v3 or meet the speech milestone.
#   bash examples/dec03/sessM-desc/run.sh LABEL RECORDING
# LABEL is a carousel-v1 arm-M label (seg01, ...) whose keyed_listen output is work/carousel-v1/M/keyed-LABEL;
# RECORDING is its data-branch path (work/carousel-v1/M-iq/segments.json).
set -euo pipefail
LABEL=$1; REC=$2
cd "$(dirname "$0")/../../.."
PY="env PYTHONDONTWRITEBYTECODE=1 work/venv311/bin/python"
KEYED=work/carousel-v1/M/keyed-$LABEL
OUT=work/sessM-desc/$LABEL
[ -s "$KEYED/keys.npz" ] || { echo "no keyed output for $LABEL"; exit 2; }
mkdir -p work/sessM-desc; mkdir "$OUT"
$PY examples/dec03/capture/score_capture.py select "$KEYED" --json "$OUT/selection.json" | tail -1
$PY -I -B examples/dec03/sessM-desc/am_channel.py "$REC" "$OUT/am-src" > "$OUT/am-src.json"
$PY examples/dec03/capture/am_envelope.py "$OUT/am-src/am-48k.wav" "$OUT/am.wav" > "$OUT/am.json"
rm -f "$OUT/am-src/am-48k.wav"
$PY examples/dec03/live-v2/hidden_listen_v2.py "$KEYED" "$OUT/v3" \
    --model work/dec03-rerank/model-v3-signed-nostatic.pkl > "$OUT/v3.log" 2>&1 &
p3=$!
$PY examples/dec03/live/hidden_listen.py "$KEYED" "$OUT/v1" > "$OUT/v1.log" 2>&1 &
p1=$!
wait $p3; wait $p1
args=()
for p in base base_g solver_p_g solver_all_p_g shuffled_all_p_g; do args+=("$p=$OUT/v3/$p.wav"); done
args+=("v1_solver_p_g=$OUT/v1/solver_p_g.wav" "v1_solver_all_p_g=$OUT/v1/solver_all_p_g.wav")
$PY examples/dec03/capture/score_capture.py score "$KEYED" "$OUT/am.wav" "$OUT/scores.json" "${args[@]}" \
    --centre 0 --rule-v3 solver_p_g base shuffled_all_p_g v1_solver_p_g | tee "$OUT/scores.log"
