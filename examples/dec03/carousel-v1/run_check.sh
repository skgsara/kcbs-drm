#!/bin/bash
# Registered check of carousel tool v1 against the per-group text solver (protocol.md).
#   bash examples/dec03/carousel-v1/run_check.sh P OUT   # prospective arm: session 1, 2026-12-03 (decides)
#   bash examples/dec03/carousel-v1/run_check.sh M OUT   # session M, restored by restore_sessM.py into OUT/M-iq
set -euo pipefail
ARM=$1; OUT=$2
cd "$(dirname "$0")/../../.."
PY="env PYTHONDONTWRITEBYTECODE=1 work/venv311/bin/python"
CORPUS=(contrib/kcbsdrm/reference/items_2026-11-25.json contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json)
mkdir -p "$OUT/$ARM"
seconds() { $PY -c "import json,sys; print(json.load(open(sys.argv[1])).get('sample_seconds', 0))" "$1" 2>/dev/null || echo 0; }
long_enough() { $PY -c "import sys; sys.exit(0 if float(sys.argv[1]) >= 240 else 1)" "$1"; }

v1() {  # label keyed_dir
  # B0's certified call: seedless, the two DEV items files, holdout 0.5, defaults otherwise, frozen file.
  if timeout 3600 env PYTHONDONTWRITEBYTECODE=1 python3 scripts/recover_carousel_keys.py \
       --data-units "$2/rx/transport/data_units.npz" --phrase-corpus "${CORPUS[@]}" --holdout 0.5 \
       --out "$OUT/$ARM/v1-$1" > "$OUT/$ARM/v1-$1.log" 2>&1; then
    $PY examples/dec03/carousel-v1/compare.py segment "$1" "$2" "$OUT/$ARM/v1-$1" "$OUT/$ARM/row-$1.json"
  else
    echo "v1 failed: $1 (see log)"
  fi
}

keyed=(); labels=(); pids=()
if [ "$ARM" = P ]; then
  for f in work/cap-dec03/raw/jl1edu-6140-*.wav work/cap-dec03/raw/edo-6140-*.wav; do
    stamp=${f##*-6140-}; stamp=${stamp%.wav}; rx=${f##*/}; rx=${rx%%-*}
    [[ "$stamp" < 20261203T125500Z || "$stamp" > 20261203T140300Z ]] && continue
    s=$(seconds "$f.json"); long_enough "$s" || { echo "skip $rx $stamp: $s s"; continue; }
    label="$rx-$stamp"
    if [ "$rx" = jl1edu ] && [ -s "work/cap-dec03/eval-s1/keyed-$stamp/keys.npz" ]; then
      keyed+=("work/cap-dec03/eval-s1/keyed-$stamp"); labels+=("$label")    # same default call, reused
    else
      $PY scripts/keyed_listen.py "$f" "$OUT/$ARM/keyed-$label" > "$OUT/$ARM/keyed-$label.log" 2>&1 &
      pids+=($!); keyed+=("$OUT/$ARM/keyed-$label"); labels+=("$label")
    fi
  done
else
  for f in "$OUT"/M-iq/seg*-12k.wav; do
    label=$(basename "$f" -12k.wav)
    $PY scripts/keyed_listen.py "$f" "$OUT/$ARM/keyed-$label" > "$OUT/$ARM/keyed-$label.log" 2>&1 &
    pids+=($!); keyed+=("$OUT/$ARM/keyed-$label"); labels+=("$label")
    while [ "$(jobs -rp | wc -l)" -ge 3 ]; do sleep 20; done
  done
fi
for p in "${pids[@]}"; do wait "$p" || true; done
rows=()
for i in "${!keyed[@]}"; do
  if [ -s "${keyed[$i]}/keys.npz" ]; then
    v1 "${labels[$i]}" "${keyed[$i]}"
    [ -s "$OUT/$ARM/row-${labels[$i]}.json" ] && rows+=("$OUT/$ARM/row-${labels[$i]}.json")
  else
    echo "keyed_listen failed: ${labels[$i]}"
  fi
done
[ ${#rows[@]} -gt 0 ] || { echo "no segment"; exit 3; }
$PY examples/dec03/carousel-v1/compare.py summarize "$OUT/$ARM/summary.json" "${rows[@]}"
