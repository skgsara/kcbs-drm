#!/bin/bash
# Copy the pinned runtime files back under work/ of a kcbs-drm checkout and verify their hashes.
#   bash artifacts/restore_artifacts.sh /path/to/kcbs-drm
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$1
while read -r hash rel; do
  case "$rel" in
    *.tar) tar -xf "$HERE/$rel" -C "$REPO" ;;
    *) mkdir -p "$REPO/$(dirname "$rel")"; cp -p "$HERE/$rel" "$REPO/$rel" ;;
  esac
  echo "$hash  $HERE/$rel" | sha256sum -c --quiet -
done < "$HERE/MANIFEST.sha256"
chmod +x "$REPO"/work/evs_gcc_independent/EVS_dec "$REPO"/work/evs_gcc_independent/EVS_cod \
         "$REPO"/work/dec03-lsf/EVS_dec_lsfsweep "$REPO"/work/evs_traced/EVS_dec_traced
echo "restored and verified $(wc -l < "$HERE/MANIFEST.sha256") entries into $REPO/work"
