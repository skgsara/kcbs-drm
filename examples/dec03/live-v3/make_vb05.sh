#!/bin/bash
# Build the v3 held-out source vb05 (protocol.md): VOA Korean "VOA 뉴스 브리핑", the five most recent episodes in the
# podcast feed (zoneId 8419) as fetched on 2026-12-03, 60-180 s of each, joined in feed order (600 s).
# The rule was fixed before any of this audio was downloaded. Downloads go to work/syn/dl-voa and are read by ffmpeg only.
#   bash examples/dec03/live-v3/make_vb05.sh
set -euo pipefail
cd "$(dirname "$0")/../../.."
DL=work/syn/dl-voa; OUT=work/syn/vb05
mkdir -p "$DL" "$OUT"
URLS=(
  https://voa-audio-ns.akamaized.net/vko/2026/12/02/7014062c-1328-47e1-98bc-08df3efe2be5_original.mp3
  https://voa-audio-ns.akamaized.net/vko/2026/12/01/1d4a86af-f844-401f-0d1f-08df3efe32e2_original.mp3
  https://voa-audio-ns.akamaized.net/vko/2026/11/30/7e93723c-557d-4f31-9870-08df3efe2be5_original.mp3
  https://voa-audio-ns.akamaized.net/vko/2026/11/27/8b1d8a3e-9122-431c-0cc4-08df3efe32e2_original.mp3
  https://voa-audio-ns.akamaized.net/vko/2026/11/26/603ad638-bc54-4a7c-e525-08df3f2283ee_original.mp3
)
: > "$OUT/list.txt"
i=0
for u in "${URLS[@]}"; do
  f="$DL/ep$i.mp3"
  [ -s "$f" ] || curl -sSfL --retry 4 --max-time 600 -o "$f" "$u"
  ffmpeg -nostdin -loglevel error -y -ss 60 -t 120 -i "$f" -ac 1 -ar 48000 -c:a pcm_s16le "$OUT/seg$i.wav"
  echo "file 'seg$i.wav'" >> "$OUT/list.txt"
  i=$((i+1))
done
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i "$OUT/list.txt" -c copy "$OUT/src.wav"
sha256sum "$DL"/ep*.mp3 "$OUT"/seg*.wav "$OUT/src.wav"
for f in "$DL"/ep*.mp3; do ffprobe -v error -show_entries stream=sample_rate,bit_rate,channels:format=duration -of compact "$f"; done
