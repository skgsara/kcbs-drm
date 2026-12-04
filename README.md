# KCBS-2 capture sessions 2 and 4: the screen-passing segment pairs (2026-12-04)

Made by `examples/dec04/capture-data/pack_dec04.py` on branch `claude/keen-tesla-rkap43`, after the registered
capture evaluation of hidden-role listener v3 ended with no evaluation
([results](../../tree/main/examples/dec03/capture/results.md), [addenda](../../tree/main/examples/dec03/capture/addenda.md)).
The recordings are development data now.

## What is here

The five 6140 kHz segments of sessions 2 and 4 that passed amendment 2's carrier screen, each with its 6100 kHz
partner, recorded from JL1EDU (Yokohama, `jl1edu-`) and 7L4IOU (Edogawa, `edo-`):

- **session 2** (2026-12-03, KST morning): JL1EDU 220232Z (screen passed; 3 eligible windows, exit 4);
  Edogawa 220040Z (screen passed; 3 eligible windows) and 222046Z (chosen; failed reference check, coarse peak
  0.093).
- **session 4** (2026-12-04, KST evening, recorded on amendment 3's clock grid): 102501Z on both receivers
  (chosen on each; failed reference check, coarse peaks 0.058 JL1EDU and 0.098 Edogawa).

These are the passages in which KCBS's own 6100 kHz carrier was isolated, yet its AM programme did not align with
the keyed DRM audio. The rest of sessions 2–4 (about 27 GB) was not packed.

Each folder holds `part-NN.flac` (300 s parts of the signed 16-bit stereo I/Q at 48 kHz), `parts.json`,
`receipt.json` (the recorder's receipt) and `timing.csv.gz` (packet timing). Rebuild and verify a WAV with

```sh
python restore.py session-4/<recording> <recording>.wav
gunzip -c session-4/<recording>/timing.csv.gz > <recording>.wav.timing.csv
cp session-4/<recording>/receipt.json <recording>.wav.json
```

The capture scripts expect `work/cap-dec03/raw-s2/` or `raw-s4/<recording>.wav` with `.wav.json` and
`.wav.timing.csv` beside it.

`eval/` holds the registered runs' small records for these segments: `ref_check.json`, `selection.json`,
`centre.txt`, `choose.log`, the partner and AM-screen JSON, the keyed listener's report and receiver JSON, and the
run logs. The large derived audio (`am-*.wav`, `keyed.wav`) is not packed.

`MANIFEST.sha256` covers every file except itself.

| recording | started (UTC) | seconds | parts | PCM SHA-256 |
|---|---|---:|---:|---|
| `session-2/jl1edu-6140-20261203T220232Z` | 2026-12-03T22:02:32.922629+00:00 | 1200.0 | 4 | `b6b70fa7b3187a72…` |
| `session-2/jl1edu-6100-20261203T220232Z` | 2026-12-03T22:02:32.921553+00:00 | 1200.0 | 4 | `3181d844089b1c00…` |
| `session-2/edo-6140-20261203T220040Z` | 2026-12-03T22:00:41.043286+00:00 | 1200.0 | 4 | `7771a57ead839608…` |
| `session-2/edo-6100-20261203T220042Z` | 2026-12-03T22:00:42.245794+00:00 | 1200.0 | 4 | `2f4f588b407d181f…` |
| `session-2/edo-6140-20261203T222046Z` | 2026-12-03T22:20:46.456505+00:00 | 1200.0 | 4 | `6732369557660bd2…` |
| `session-2/edo-6100-20261203T222047Z` | 2026-12-03T22:20:47.378365+00:00 | 1200.0 | 4 | `4d4a0ca578621d1d…` |
| `session-4/jl1edu-6140-20261204T102501Z` | 2026-12-04T10:25:01.818568+00:00 | 1189.0 | 4 | `09d59a0de404cb39…` |
| `session-4/jl1edu-6100-20261204T102501Z` | 2026-12-04T10:25:01.818577+00:00 | 1189.0 | 4 | `4a76391ee2d9e466…` |
| `session-4/edo-6140-20261204T102501Z` | 2026-12-04T10:25:01.818586+00:00 | 1189.0 | 4 | `8c5e9c75087cd24c…` |
| `session-4/edo-6100-20261204T102501Z` | 2026-12-04T10:25:01.818578+00:00 | 1189.0 | 4 | `330638b20587c056…` |
