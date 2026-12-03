#!/bin/bash
# Registered check of carousel tool v1 against the per-group text solver (protocol.md).
#   bash examples/dec03/carousel-v1/run_check.sh P OUT   # prospective arm: capture sessions 1 and 2 (decides)
#   bash examples/dec03/carousel-v1/run_check.sh M OUT   # session M, restored by restore_sessM.py into OUT/M-iq
set -euo pipefail
ARM=$1; OUT=$2
cd "$(dirname "$0")/../../.."
PY="env PYTHONDONTWRITEBYTECODE=1 work/venv311/bin/python"
CORPUS=(contrib/kcbsdrm/reference/items_2026-11-25.json contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json)
MIN_S=481   # two nominal carousel passes at P ~ 601 blocks (601 x 0.4 s = 240.4 s each)

pins() {   # the frozen files must be unchanged: this check's manifest and B0's v1 blobs
  sha256sum --quiet -c examples/dec03/carousel-v1/MANIFEST.sha256 || { echo "manifest mismatch"; exit 5; }
  [ "$(git hash-object scripts/recover_carousel_keys.py)" = eb5e60d4b96526d2bf410758fe2441a4b28ce48d ] &&
  [ "$(git hash-object scripts/parse_text_records.py)" = 9a8a451c32cc00110a5151bbaebb0f76801897ea ] &&
  [ "$(git hash-object scripts/tail_fill_audit.py)" = c3d63a4100e30919c7ed10f6754ee1d948a2ce37 ] ||
    { echo "v1 differs from B0's certified blobs"; exit 5; }
}
pins
[ "$ARM" = P ] || [ "$ARM" = M ] || { echo "arm must be P or M"; exit 2; }
mkdir -p "$OUT"
mkdir "$OUT/$ARM" || { echo "refusing: $OUT/$ARM exists"; exit 4; }
python3 -c 'import sys,numpy; print("v1 interpreter", sys.version.split()[0], "numpy", numpy.__version__)' | tee "$OUT/$ARM/env.txt"

# 1. Eligible segments, written before any tool runs.
if [ "$ARM" = P ]; then
  $PY - "$OUT/$ARM/eligible.json" "$MIN_S" <<'EOF'
import json, sys
from pathlib import Path
import soundfile as sf
out, min_s = Path(sys.argv[1]), float(sys.argv[2])
sessions = [('s1', 'work/cap-dec03/raw', '20261203T125500Z', '20261203T140300Z', 'work/cap-dec03/eval-s1'),
            ('s2', 'work/cap-dec03/raw-s2', '20261203T195500Z', '20261203T233500Z', 'work/cap-dec03/eval-s2')]
rows = []
for sess, raw, lo, hi, ev in sessions:
    for rx in ('jl1edu', 'edo'):
        for f in sorted(Path(raw).glob(f'{rx}-6140-*.wav')):
            stamp = f.stem.split('-')[-1]
            if not lo <= stamp <= hi:
                continue
            try:
                secs, source = float(json.loads(Path(f'{f}.json').read_text())['sample_seconds']), 'receipt'
            except Exception:
                secs, source = (sf.info(str(f)).frames/48000 if f.stat().st_size > 44 else 0.0), 'wav header'
            evdir = Path(ev + ('' if rx == 'jl1edu' else '-edo'))/f'keyed-{stamp}'
            rows.append(dict(label=f'{rx}-{stamp}', session=sess, recording=str(f), seconds=round(secs, 3),
                             seconds_source=source, eligible=secs >= min_s,
                             reuse=str(evdir) if (evdir/'keys.npz').exists() else None))
out.write_text(json.dumps(rows, indent=1) + '\n')
print(sum(r['eligible'] for r in rows), 'eligible of', len(rows))
EOF
else
  $PY - "$OUT/$ARM/eligible.json" "$OUT/M-iq" <<'EOF'
import json, sys
from hashlib import sha256
from pathlib import Path
out, iq = Path(sys.argv[1]), Path(sys.argv[2])
if not (iq/'restore_done.json').exists():
    raise SystemExit('restore incomplete: no restore_done.json')
rows = []
for s in json.loads((iq/'segments.json').read_text()):
    f = iq/f"{s['label']}-12k.wav"
    h = sha256()
    with open(f, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    if h.hexdigest() != s['wav12_sha256']:
        raise SystemExit(f'{f}: hash differs from segments.json')
    rows.append(dict(label=s['label'], session='M', recording=str(f), source_recording=s['recording'],
                     seconds=s['seconds'], seconds_source='data README', eligible=True, reuse=None))
out.write_text(json.dumps(rows, indent=1) + '\n')
print(len(rows), 'eligible')
EOF
fi

# 2. Solver: reuse the capture evaluation's keyed_listen output where it exists, else run it (3 at a time).
mapfile -t ROWS < <($PY -c "
import json,sys
for r in json.load(open(sys.argv[1])):
    if r['eligible']: print(r['label'], r['recording'], r['reuse'] or '-')" "$OUT/$ARM/eligible.json")
labels=(); keyed=()
for row in "${ROWS[@]}"; do
  read -r label rec reuse <<< "$row"
  labels+=("$label")
  if [ "$reuse" != - ]; then keyed+=("$reuse"); continue; fi
  keyed+=("$OUT/$ARM/keyed-$label")
  $PY scripts/keyed_listen.py "$rec" "$OUT/$ARM/keyed-$label" > "$OUT/$ARM/keyed-$label.log" 2>&1 &
  while [ "$(jobs -rp | wc -l)" -ge 3 ]; do sleep 10; done
done
wait || true

# 3. v1 (B0's arm-R command, seedless, both DEV items files), one retry on failure; then the comparison.
v1() {  # label keyed_dir out_dir
  pins
  timeout 3600 env PYTHONDONTWRITEBYTECODE=1 python3 scripts/recover_carousel_keys.py \
    --data-units "$2/rx/transport/data_units.npz" --phrase-corpus "${CORPUS[@]}" --holdout 0.5 \
    --out "$3" > "$3.log" 2>&1
}
rows=()
for i in "${!labels[@]}"; do
  label=${labels[$i]}; k=${keyed[$i]}
  [ -s "$k/keys.npz" ] || { echo "solver failed: $label"; continue; }
  out="$OUT/$ARM/v1-$label"
  if ! v1 "$label" "$k" "$out"; then
    echo "v1 failed once: $label"; out="$OUT/$ARM/v1-$label-retry"
    v1 "$label" "$k" "$out" || { echo "v1 failed twice: $label"; continue; }
  fi
  if $PY examples/dec03/carousel-v1/compare.py segment "$label" "$k" "$out" "$OUT/$ARM/row-$label.json"; then
    rows+=("$OUT/$ARM/row-$label.json")
  else
    echo "comparison failed: $label"
  fi
done
$PY examples/dec03/carousel-v1/compare.py summarize "$ARM" "$OUT/$ARM/eligible.json" "$OUT/$ARM/summary.json" "${rows[@]}"
