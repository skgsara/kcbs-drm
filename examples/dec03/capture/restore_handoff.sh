#!/bin/bash
# Restore branch data-dec03-handoff into a kcbs-drm checkout (a new container continuing the capture work):
#   - the pinned runtime files under work/ (v3 re-ranker model, DEV densities, EVS binaries), hash-checked;
#   - capture session 1's recordings into work/cap-dec03/raw (WAV + .wav.json receipt + .wav.timing.csv),
#     each PCM checked against its recorder receipt by restore.py;
#   - then every work/ hash that the frozen live-v3 and capture manifests pin and that the capture
#     evaluation needs is verified.
#   bash examples/dec03/capture/restore_handoff.sh [DEST_ROOT]     (default DEST_ROOT: this checkout)
# Needs work/venv311 (soundfile). The branch is cloned once into DEST_ROOT/work/data-dec03-handoff.
set -euo pipefail
cd "$(dirname "$0")/../../.."
REPO=$PWD; DEST=${1:-$REPO}
PYBIN=${PYBIN:-$REPO/work/venv311/bin/python}
SRC=$DEST/work/data-dec03-handoff
mkdir -p "$DEST/work"
[ -d "$SRC" ] || git clone -q --depth 1 --single-branch --branch data-dec03-handoff "$(git remote get-url origin)" "$SRC"
bash "$SRC/artifacts/restore_artifacts.sh" "$DEST"
RAW=$DEST/work/cap-dec03/raw
mkdir -p "$RAW"
n=0
for d in "$SRC"/session-1/*/; do
  r=$(basename "$d")
  if [ -e "$RAW/$r.wav" ]; then echo "exists, skipped: $RAW/$r.wav"; continue; fi
  (cd "$SRC" && PYTHONDONTWRITEBYTECODE=1 "$PYBIN" -I restore.py "session-1/$r" "$RAW/$r.wav") > /dev/null
  cp "$d/receipt.json" "$RAW/$r.wav.json"
  if [ -f "$d/timing.csv.gz" ]; then gunzip -c "$d/timing.csv.gz" > "$RAW/$r.wav.timing.csv"; fi
  n=$((n + 1))
done
echo "restored $n session-1 recordings into $RAW"
cd "$DEST"
grep -h " work/" "$REPO/examples/dec03/live-v3/MANIFEST.sha256" "$REPO/examples/dec03/capture/MANIFEST.sha256" \
  | grep -v -e " work/syn/" -e " work/dec03-rerank/cands-" -e " work/dec03-rerank/joint-" | sort -u | sha256sum -c -
