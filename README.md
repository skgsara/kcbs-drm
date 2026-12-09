# KCBS-2 registered block 20261208T204500Z: four-channel I/Q recording (lossless)

Planned 2026-12-08T20:45:00Z to 2026-12-08T23:55:00Z. JL1EDU (Yokohama, `jl1edu-`) and 7L4IOU (Edogawa, `edo-`), each on 6140 and 3205 kHz,
`iq48` (signed 16-bit stereo, I on channel one and Q on channel two, 48 kHz), one file per recording cell (a cell is
at most 1,200 s on the block's clock grid; a reconnect starts a new file). Made by
`examples/dec05/m1-capture/pack_block.py`; `restore.py` is the copy in `data-dec04-capture`.

The block is a registered capture: the programme selection and the analysis are fixed by
`docs/M1-capture-plan-2026-12-05.md` and the specs next to `examples/dec05/m1-capture/`, and no window is trimmed
after the fact. `block.json` lists every cell found in the recording directory with its state, each channel's recorded
intervals and the gaps between them. Only the last commit of the branch carries the final README, `block.json` and
manifest; the small files of an earlier commit describe the stage at that moment.

Each cell folder holds `part-NN.flac` (300 s parts), `parts.json` (per-part SHA-256 and sample ranges), `receipt.json`
(the recorder's receipt), `timing.csv.gz` (packet timing) and `MANIFEST.sha256`. Rebuild and verify one WAV with

```sh
python restore.py 20261208T204500Z/<cell> <cell>.wav
gunzip -c 20261208T204500Z/<cell>/timing.csv.gz > <cell>.wav.timing.csv
cp 20261208T204500Z/<cell>/receipt.json <cell>.wav.json
```

`restore.py` refuses to write unless every part's digest and order, the reassembled PCM SHA-256 and the sample count
match the receipt. `MANIFEST.sha256` covers `restore.py`, `.gitignore`, `block.json` and every cell's
`MANIFEST.sha256`.

## Gaps between cells (more than 5 s)

A cell's interval starts at its first packet timestamp minus the sample offset (the connect time where there is no
timestamp, 1 to 3 s earlier) and lasts `sample_pairs / 48000` s. The gaps listed are those between the cells that
are on this branch; `block.json` also holds the gaps between all recorded cells (see the notes for what caused them).

- `edo-3205`: 2026-12-08T20:45:12.745530+00:00 to 2026-12-08T20:45:24.278037+00:00 (11.5 s)
- `edo-3205`: 2026-12-08T20:45:35.078037+00:00 to 2026-12-08T20:45:51.258043+00:00 (16.2 s)
- `edo-3205`: 2026-12-08T20:45:51.458043+00:00 to 2026-12-08T20:46:02.578057+00:00 (11.1 s)
- `edo-3205`: 2026-12-08T20:46:04.278057+00:00 to 2026-12-08T20:46:13.838061+00:00 (9.6 s)
- `edo-3205`: 2026-12-08T20:46:45.238061+00:00 to 2026-12-08T20:47:13.458079+00:00 (28.2 s)
- `edo-3205`: 2026-12-08T20:47:34.325579+00:00 to 2026-12-08T20:47:50.278084+00:00 (16.0 s)
- `edo-3205`: 2026-12-08T20:48:12.798084+00:00 to 2026-12-08T20:48:36.358088+00:00 (23.6 s)
- `edo-3205`: 2026-12-08T20:49:09.473088+00:00 to 2026-12-08T20:49:35.838111+00:00 (26.4 s)
- `edo-3205`: 2026-12-08T20:50:11.138111+00:00 to 2026-12-08T20:50:40.458147+00:00 (29.3 s)
- `edo-3205`: 2026-12-08T20:51:15.498147+00:00 to 2026-12-08T20:51:46.058147+00:00 (30.6 s)
- `edo-3205`: 2026-12-08T20:52:20.085647+00:00 to 2026-12-08T20:52:51.618172+00:00 (31.5 s)
- `edo-3205`: 2026-12-08T20:53:22.913172+00:00 to 2026-12-08T20:53:51.698170+00:00 (28.8 s)
- `edo-3205`: 2026-12-08T20:54:25.193170+00:00 to 2026-12-08T20:54:56.818190+00:00 (31.6 s)
- `edo-3205`: 2026-12-08T20:55:30.038190+00:00 to 2026-12-08T20:56:02.218220+00:00 (32.2 s)
- `edo-3205`: 2026-12-08T20:56:34.898220+00:00 to 2026-12-08T20:57:00.918214+00:00 (26.0 s)
- `edo-3205`: 2026-12-08T20:57:39.258214+00:00 to 2026-12-08T20:58:05.938233+00:00 (26.7 s)
- `edo-3205`: 2026-12-08T21:04:51.938233+00:00 to 2026-12-08T21:05:01.778340+00:00 (9.8 s)
- `edo-3205`: 2026-12-08T21:18:53.738340+00:00 to 2026-12-08T21:19:03.418552+00:00 (9.7 s)
- `edo-3205`: 2026-12-08T21:19:04.306052+00:00 to 2026-12-08T21:19:10.438552+00:00 (6.1 s)
- `edo-3205`: 2026-12-08T21:19:11.306052+00:00 to 2026-12-08T21:19:18.138557+00:00 (6.8 s)
- `edo-3205`: 2026-12-08T21:19:18.598557+00:00 to 2026-12-08T21:19:27.378559+00:00 (8.8 s)
- `edo-3205`: 2026-12-08T21:19:27.738559+00:00 to 2026-12-08T21:19:35.558555+00:00 (7.8 s)
- `edo-3205`: 2026-12-08T21:19:35.898555+00:00 to 2026-12-08T21:20:37.218592+00:00 (61.3 s)
- `edo-3205`: 2026-12-08T21:20:53.446092+00:00 to 2026-12-08T21:21:01.218596+00:00 (7.8 s)
- `edo-3205`: 2026-12-08T21:24:52.218596+00:00 to 2026-12-08T21:25:02.118645+00:00 (9.9 s)
- `edo-3205`: 2026-12-08T21:44:52.118645+00:00 to 2026-12-08T21:45:02.238869+00:00 (10.1 s)
- `edo-3205`: 2026-12-08T22:04:52.238869+00:00 to 2026-12-08T22:05:02.238396+00:00 (10.0 s)
- `edo-3205`: 2026-12-08T22:24:52.238396+00:00 to 2026-12-08T22:25:02.096683+00:00 (9.9 s)
- `edo-3205`: 2026-12-08T22:44:52.096683+00:00 to 2026-12-08T22:45:01.936424+00:00 (9.8 s)
- `edo-3205`: 2026-12-08T23:04:51.936424+00:00 to 2026-12-08T23:05:02.036470+00:00 (10.1 s)
- `edo-3205`: 2026-12-08T23:24:52.036470+00:00 to 2026-12-08T23:25:01.936589+00:00 (9.9 s)
- `edo-3205`: 2026-12-08T23:44:51.936589+00:00 to 2026-12-08T23:45:01.856962+00:00 (9.9 s)
- `edo-6140`: 2026-12-08T20:45:12.758030+00:00 to 2026-12-08T20:45:24.258037+00:00 (11.5 s)
- `edo-6140`: 2026-12-08T20:45:35.058037+00:00 to 2026-12-08T20:45:51.258043+00:00 (16.2 s)
- `edo-6140`: 2026-12-08T20:45:51.465543+00:00 to 2026-12-08T20:46:02.558057+00:00 (11.1 s)
- `edo-6140`: 2026-12-08T20:46:04.265557+00:00 to 2026-12-08T20:46:13.818061+00:00 (9.6 s)
- `edo-6140`: 2026-12-08T20:46:49.053061+00:00 to 2026-12-08T20:47:18.398083+00:00 (29.3 s)
- `edo-6140`: 2026-12-08T20:47:53.258083+00:00 to 2026-12-08T20:48:23.378099+00:00 (30.1 s)
- `edo-6140`: 2026-12-08T20:48:59.138099+00:00 to 2026-12-08T20:49:28.818111+00:00 (29.7 s)
- `edo-6140`: 2026-12-08T20:50:04.745611+00:00 to 2026-12-08T20:50:33.778138+00:00 (29.0 s)
- `edo-6140`: 2026-12-08T20:50:45.305638+00:00 to 2026-12-08T20:50:58.838140+00:00 (13.5 s)
- `edo-6140`: 2026-12-08T20:51:33.338140+00:00 to 2026-12-08T20:52:05.358165+00:00 (32.0 s)
- `edo-6140`: 2026-12-08T20:52:39.233165+00:00 to 2026-12-08T20:53:10.238172+00:00 (31.0 s)
- `edo-6140`: 2026-12-08T20:53:31.285672+00:00 to 2026-12-08T20:53:52.878170+00:00 (21.6 s)
- `edo-6140`: 2026-12-08T20:54:10.158170+00:00 to 2026-12-08T20:54:30.378178+00:00 (20.2 s)
- `edo-6140`: 2026-12-08T20:54:46.785678+00:00 to 2026-12-08T20:55:01.918190+00:00 (15.1 s)
- `edo-6140`: 2026-12-08T20:55:36.678190+00:00 to 2026-12-08T20:56:07.038210+00:00 (30.4 s)
- `edo-6140`: 2026-12-08T20:56:18.445710+00:00 to 2026-12-08T20:56:32.818223+00:00 (14.4 s)
- `edo-6140`: 2026-12-08T20:56:51.818223+00:00 to 2026-12-08T20:57:11.278224+00:00 (19.5 s)
- `edo-6140`: 2026-12-08T20:57:26.453224+00:00 to 2026-12-08T20:57:44.178229+00:00 (17.7 s)
- `edo-6140`: 2026-12-08T21:04:52.178229+00:00 to 2026-12-08T21:05:01.878340+00:00 (9.7 s)
- `edo-6140`: 2026-12-08T21:18:53.738340+00:00 to 2026-12-08T21:19:03.458552+00:00 (9.7 s)
- `edo-6140`: 2026-12-08T21:19:04.298552+00:00 to 2026-12-08T21:19:10.438552+00:00 (6.1 s)
- `edo-6140`: 2026-12-08T21:19:11.298552+00:00 to 2026-12-08T21:19:18.138557+00:00 (6.8 s)
- `edo-6140`: 2026-12-08T21:19:18.653557+00:00 to 2026-12-08T21:19:27.378559+00:00 (8.7 s)
- `edo-6140`: 2026-12-08T21:19:27.718559+00:00 to 2026-12-08T21:19:35.558555+00:00 (7.8 s)
- `edo-6140`: 2026-12-08T21:19:35.918555+00:00 to 2026-12-08T21:19:48.018567+00:00 (12.1 s)
- `edo-6140`: 2026-12-08T21:19:48.506067+00:00 to 2026-12-08T21:20:26.678585+00:00 (38.2 s)
- `edo-6140`: 2026-12-08T21:20:53.458585+00:00 to 2026-12-08T21:21:01.378596+00:00 (7.9 s)
- `edo-6140`: 2026-12-08T21:24:52.378596+00:00 to 2026-12-08T21:25:02.178645+00:00 (9.8 s)
- `edo-6140`: 2026-12-08T21:44:52.178645+00:00 to 2026-12-08T21:45:02.338870+00:00 (10.2 s)
- `edo-6140`: 2026-12-08T22:04:52.338870+00:00 to 2026-12-08T22:05:02.238396+00:00 (9.9 s)
- `edo-6140`: 2026-12-08T22:24:52.238396+00:00 to 2026-12-08T22:25:02.176682+00:00 (9.9 s)
- `edo-6140`: 2026-12-08T22:44:52.176682+00:00 to 2026-12-08T22:45:02.036424+00:00 (9.9 s)
- `edo-6140`: 2026-12-08T23:04:52.036424+00:00 to 2026-12-08T23:05:02.036470+00:00 (10.0 s)
- `edo-6140`: 2026-12-08T23:24:52.036470+00:00 to 2026-12-08T23:25:02.036589+00:00 (10.0 s)
- `edo-6140`: 2026-12-08T23:44:52.036589+00:00 to 2026-12-08T23:45:01.876962+00:00 (9.8 s)
- `jl1edu-3205`: 2026-12-08T20:46:09.621305+00:00 to 2026-12-08T20:46:36.711280+00:00 (27.1 s)
- `jl1edu-3205`: 2026-12-08T20:47:10.306280+00:00 to 2026-12-08T20:47:42.911271+00:00 (32.6 s)
- `jl1edu-3205`: 2026-12-08T20:48:16.458771+00:00 to 2026-12-08T20:48:48.771259+00:00 (32.3 s)
- `jl1edu-3205`: 2026-12-08T20:49:23.383759+00:00 to 2026-12-08T20:49:55.091247+00:00 (31.7 s)
- `jl1edu-3205`: 2026-12-08T20:50:28.081247+00:00 to 2026-12-08T20:51:01.071227+00:00 (33.0 s)
- `jl1edu-3205`: 2026-12-08T20:51:35.968727+00:00 to 2026-12-08T20:52:07.211212+00:00 (31.2 s)
- `jl1edu-3205`: 2026-12-08T20:52:41.848712+00:00 to 2026-12-08T20:53:13.331200+00:00 (31.5 s)
- `jl1edu-3205`: 2026-12-08T20:53:47.821200+00:00 to 2026-12-08T20:54:19.291203+00:00 (31.5 s)
- `jl1edu-3205`: 2026-12-08T20:54:55.063703+00:00 to 2026-12-08T20:56:31.431167+00:00 (96.4 s)
- `jl1edu-3205`: 2026-12-08T20:57:06.486167+00:00 to 2026-12-08T20:57:37.611157+00:00 (31.1 s)
- `jl1edu-3205`: 2026-12-08T21:02:16.271157+00:00 to 2026-12-08T21:05:01.931059+00:00 (165.7 s)
- `jl1edu-3205`: 2026-12-08T21:24:51.931059+00:00 to 2026-12-08T21:25:01.230872+00:00 (9.3 s)
- `jl1edu-3205`: 2026-12-08T21:44:51.430818+00:00 to 2026-12-08T21:45:01.830768+00:00 (10.4 s)
- `jl1edu-3205`: 2026-12-08T22:04:51.830768+00:00 to 2026-12-08T22:05:02.070665+00:00 (10.2 s)
- `jl1edu-3205`: 2026-12-08T22:24:52.070665+00:00 to 2026-12-08T22:25:01.410565+00:00 (9.3 s)
- `jl1edu-3205`: 2026-12-08T22:44:51.750524+00:00 to 2026-12-08T22:45:02.130488+00:00 (10.4 s)
- `jl1edu-3205`: 2026-12-08T23:04:52.130488+00:00 to 2026-12-08T23:05:01.470310+00:00 (9.3 s)
- `jl1edu-3205`: 2026-12-08T23:24:51.470310+00:00 to 2026-12-08T23:25:01.790142+00:00 (10.3 s)
- `jl1edu-3205`: 2026-12-08T23:44:51.570065+00:00 to 2026-12-08T23:45:01.789900+00:00 (10.2 s)
- `jl1edu-6140`: 2026-12-08T20:46:10.991304+00:00 to 2026-12-08T20:47:43.111271+00:00 (92.1 s)
- `jl1edu-6140`: 2026-12-08T20:48:16.898771+00:00 to 2026-12-08T20:48:48.891259+00:00 (32.0 s)
- `jl1edu-6140`: 2026-12-08T20:49:23.351259+00:00 to 2026-12-08T20:49:55.191247+00:00 (31.8 s)
- `jl1edu-6140`: 2026-12-08T20:50:52.643747+00:00 to 2026-12-08T20:51:41.191221+00:00 (48.5 s)
- `jl1edu-6140`: 2026-12-08T20:52:15.568721+00:00 to 2026-12-08T20:52:47.271207+00:00 (31.7 s)
- `jl1edu-6140`: 2026-12-08T20:53:21.918707+00:00 to 2026-12-08T20:53:53.351194+00:00 (31.4 s)
- `jl1edu-6140`: 2026-12-08T20:54:26.376194+00:00 to 2026-12-08T20:54:59.051183+00:00 (32.7 s)
- `jl1edu-6140`: 2026-12-08T20:55:32.706183+00:00 to 2026-12-08T20:56:04.651185+00:00 (31.9 s)
- `jl1edu-6140`: 2026-12-08T20:56:39.476185+00:00 to 2026-12-08T20:57:11.151161+00:00 (31.7 s)
- `jl1edu-6140`: 2026-12-08T21:02:10.716161+00:00 to 2026-12-08T21:05:01.991059+00:00 (171.3 s)
- `jl1edu-6140`: 2026-12-08T21:24:51.991059+00:00 to 2026-12-08T21:25:01.250872+00:00 (9.3 s)
- `jl1edu-6140`: 2026-12-08T21:44:51.430818+00:00 to 2026-12-08T21:45:01.890768+00:00 (10.5 s)
- `jl1edu-6140`: 2026-12-08T22:04:51.890768+00:00 to 2026-12-08T22:05:01.190664+00:00 (9.3 s)
- `jl1edu-6140`: 2026-12-08T22:24:51.190664+00:00 to 2026-12-08T22:25:01.490565+00:00 (10.3 s)
- `jl1edu-6140`: 2026-12-08T22:44:51.750524+00:00 to 2026-12-08T22:45:02.050488+00:00 (10.3 s)
- `jl1edu-6140`: 2026-12-08T23:04:52.050488+00:00 to 2026-12-08T23:05:01.490310+00:00 (9.4 s)
- `jl1edu-6140`: 2026-12-08T23:24:51.490310+00:00 to 2026-12-08T23:25:01.810142+00:00 (10.3 s)
- `jl1edu-6140`: 2026-12-08T23:44:51.590065+00:00 to 2026-12-08T23:45:01.829900+00:00 (10.2 s)

## Notes

- Replacement block 3 (20261208T204500Z, 20:45-23:55 UTC, 11400 s).
- 20:45-20:58Z: pure-Python pcm_v4.py saturated 2 vCPUs (~0.55x realtime), causing keepalive ping timeouts; pcm_v4_native.so (ABI 2, ka9q_ubersdr 8134b1fa) was compiled and installed at 20:57:40Z; Edogawa rolled over at 20:57:42Z/20:58:04Z, and the two pre-install JL1EDU processes were cycled via SIGINT (cleanly closed receipts) at 21:02:27Z, syncing all four channels onto native C at 21:05:00Z.
- 21:18:52Z-21:20:59Z: brief Edogawa site outage (503 / timeouts / short disconnects); recovered automatically at 21:20:59Z. JL1EDU showed hourly reconnects near 21:34:50Z, 22:34:52Z and 23:34:54Z.
- Two early JL1EDU cells (jl1edu-6140-20261208T204635Z, 34.2 s; jl1edu-3205-20261208T205523Z, 34.7 s) had a 15-line websockets keepalive stderr traceback mixed into their .wav.json receipts via 2>&1; left raw/unpacked pending owner decision.

## Cells not on this branch, or with a problem

- `jl1edu-6140-20261208T204635Z`: not closed (empty or unfinished receipt), not on this branch
- `jl1edu-3205-20261208T205523Z`: not closed (empty or unfinished receipt), not on this branch

## Cells

| cell | started (UTC) | seconds | parts | PCM SHA-256 | recorder error |
|---|---|---:|---:|---|---|
| `edo-3205-20261208T204509Z` | 2026-12-08T20:45:09.913923+00:00 | 0.4675 | 1 | `a82f5d1da2689c30…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204509Z` | 2026-12-08T20:45:09.897087+00:00 | 0.48 | 1 | `609ffcb75dd118d3…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T204509Z` | 2026-12-08T20:45:09.872779+00:00 | 58.61 | 1 | `03838d2537b340b1…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T204509Z` | 2026-12-08T20:45:09.869882+00:00 | 60.0 | 1 | `1aab98687d5689a4…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T204522Z` | 2026-12-08T20:45:23.086283+00:00 | 10.8 | 1 | `5037187e5174952f…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204522Z` | 2026-12-08T20:45:23.056193+00:00 | 10.8 | 1 | `e0b5fd10e6a85362…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T204548Z` | 2026-12-08T20:45:48.703642+00:00 | 0.2 | 1 | `f46a2ab187794a79…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204548Z` | 2026-12-08T20:45:48.622515+00:00 | 0.2075 | 1 | `337d3f1936412a95…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T204601Z` | 2026-12-08T20:46:01.393745+00:00 | 1.7 | 1 | `3101c004211650af…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204601Z` | 2026-12-08T20:46:01.393240+00:00 | 1.7075 | 1 | `085614c88f18afba…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T204612Z` | 2026-12-08T20:46:12.704418+00:00 | 31.4 | 1 | `b199ad3033a81468…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204612Z` | 2026-12-08T20:46:12.692558+00:00 | 35.235 | 1 | `71bea82b219fdd1f…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-3205-20261208T204635Z` | 2026-12-08T20:46:35.655068+00:00 | 33.595 | 1 | `ef6acd778eaeb722…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T204711Z` | 2026-12-08T20:47:12.026502+00:00 | 20.8675 | 1 | `f69062ec086dc2a8…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204716Z` | 2026-12-08T20:47:17.240135+00:00 | 34.86 | 1 | `278768e21db8e70c…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-3205-20261208T204741Z` | 2026-12-08T20:47:41.779050+00:00 | 33.5475 | 1 | `d8df2d50cd95fa0b…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T204741Z` | 2026-12-08T20:47:42.135345+00:00 | 33.7875 | 1 | `d4255c54a867dcab…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T204748Z` | 2026-12-08T20:47:48.849568+00:00 | 22.52 | 1 | `5793b97f9747aafe…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T204821Z` | 2026-12-08T20:48:21.970683+00:00 | 35.76 | 1 | `1e06ff183c655701…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T204834Z` | 2026-12-08T20:48:35.215728+00:00 | 33.115 | 1 | `0036709e362d2e47…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T204847Z` | 2026-12-08T20:48:47.705560+00:00 | 34.6125 | 1 | `99b7da21e37ffe90…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T204847Z` | 2026-12-08T20:48:47.914155+00:00 | 34.46 | 1 | `98c83a4a8f15d41e…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T204927Z` | 2026-12-08T20:49:27.348720+00:00 | 35.9275 | 1 | `9f821eb04533db50…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T204934Z` | 2026-12-08T20:49:34.585729+00:00 | 35.3 | 1 | `03e2ef791de9e44b…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-3205-20261208T204953Z` | 2026-12-08T20:49:54.071514+00:00 | 32.99 | 1 | `76ddec92a5aaa0e8…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T204953Z` | 2026-12-08T20:49:53.864095+00:00 | 57.4525 | 1 | `1624272f09cade0d…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205032Z` | 2026-12-08T20:50:32.329788+00:00 | 11.5275 | 1 | `aaf35c0c9ac9280f…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T205039Z` | 2026-12-08T20:50:39.305672+00:00 | 35.04 | 1 | `1f0f6af2e8a163e0…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205057Z` | 2026-12-08T20:50:57.753336+00:00 | 34.5 | 1 | `0a28e6611a5f649a…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-3205-20261208T205059Z` | 2026-12-08T20:50:59.894636+00:00 | 34.8975 | 1 | `797bed7d75b9e862…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T205139Z` | 2026-12-08T20:51:40.136550+00:00 | 34.3775 | 1 | `6e4e06513a082abe…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T205144Z` | 2026-12-08T20:51:44.613341+00:00 | 34.0275 | 1 | `2bfc7ec7a35e65a9…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205203Z` | 2026-12-08T20:52:04.188186+00:00 | 33.875 | 1 | `061defd07a096baa…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-3205-20261208T205205Z` | 2026-12-08T20:52:06.066518+00:00 | 34.6375 | 1 | `4579be203b85419e…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T205245Z` | 2026-12-08T20:52:46.156908+00:00 | 34.6475 | 1 | `8b172d3947b215b3…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T205249Z` | 2026-12-08T20:52:50.162572+00:00 | 31.295 | 1 | `2bc7ab05f777560c…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T205309Z` | 2026-12-08T20:53:09.182136+00:00 | 21.0475 | 1 | `dedf72ec5f373e52…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T205312Z` | 2026-12-08T20:53:12.300066+00:00 | 34.49 | 1 | `1723263527e12ab8…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T205350Z` | 2026-12-08T20:53:50.318035+00:00 | 33.495 | 1 | `eef50509b76ee1c6…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205351Z` | 2026-12-08T20:53:51.660116+00:00 | 17.28 | 1 | `ab4a2919869614b0…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261208T205352Z` | 2026-12-08T20:53:52.332633+00:00 | 33.025 | 1 | `0b986727f2d5f52c…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-3205-20261208T205418Z` | 2026-12-08T20:54:18.267784+00:00 | 35.7725 | 1 | `7fa55707d70e90c6…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205428Z` | 2026-12-08T20:54:28.844066+00:00 | 16.4075 | 1 | `5c2d79feab11936c…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T205455Z` | 2026-12-08T20:54:55.695673+00:00 | 33.22 | 1 | `0dc45b4a68f54b16…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `jl1edu-6140-20261208T205457Z` | 2026-12-08T20:54:58.015038+00:00 | 33.655 | 1 | `84b0c43fee21fac0…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205459Z` | 2026-12-08T20:55:00.421152+00:00 | 34.76 | 1 | `bc45f85deae162a1…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-3205-20261208T205600Z` | 2026-12-08T20:56:00.864924+00:00 | 32.68 | 1 | `baf99e26c787ceb6…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261208T205603Z` | 2026-12-08T20:56:03.661029+00:00 | 34.825 | 1 | `cd6a3a81003d0b01…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205605Z` | 2026-12-08T20:56:05.921403+00:00 | 11.4075 | 1 | `5b9a4c926ae51e89…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T205630Z` | 2026-12-08T20:56:30.493186+00:00 | 35.055 | 1 | `b145bb507159d549…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205631Z` | 2026-12-08T20:56:31.392485+00:00 | 19.0 | 1 | `1281ca41a8fa5e9a…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T205659Z` | 2026-12-08T20:56:59.666466+00:00 | 38.34 | 1 | `82b21f992aad6520…` | ConnectionClosedError: sent 1011 (internal error) keepalive ping timeout; no close frame received |
| `edo-6140-20261208T205709Z` | 2026-12-08T20:57:09.976454+00:00 | 15.175 | 1 | `4f33ded754b55e7e…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261208T205709Z` | 2026-12-08T20:57:10.015650+00:00 | 299.565 | 1 | `a90586b63d3fa0b7…` | KeyboardInterrupt:  |
| `jl1edu-3205-20261208T205736Z` | 2026-12-08T20:57:36.508172+00:00 | 278.66 | 1 | `eb1af8f19f943acd…` | KeyboardInterrupt:  |
| `edo-6140-20261208T205742Z` | 2026-12-08T20:57:42.703477+00:00 | 428.0 | 2 | `f0e90ef982e046e6…` |  |
| `edo-3205-20261208T205804Z` | 2026-12-08T20:58:04.861295+00:00 | 406.0 | 2 | `6778ee828ee4d971…` |  |
| `edo-3205-20261208T210500Z` | 2026-12-08T21:05:00.423010+00:00 | 831.96 | 3 | `b72db0a53129d1cf…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T210500Z` | 2026-12-08T21:05:00.717677+00:00 | 831.86 | 3 | `59a6d4ec070f1575…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T210500Z` | 2026-12-08T21:05:00.917398+00:00 | 1190.0 | 4 | `3b02e5d4ee15db72…` |  |
| `jl1edu-6140-20261208T210500Z` | 2026-12-08T21:05:00.991277+00:00 | 1190.0 | 4 | `1d0ab78431e4a5f0…` |  |
| `edo-3205-20261208T211901Z` | 2026-12-08T21:19:02.080526+00:00 | 0.8875 | 1 | `24d16227a8f11ec8…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T211901Z` | 2026-12-08T21:19:02.080017+00:00 | 0.84 | 1 | `0d1fda90fc7e2596…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T211909Z` | 2026-12-08T21:19:09.361165+00:00 | 0.8675 | 1 | `19a33c6d497f4785…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T211909Z` | 2026-12-08T21:19:09.361422+00:00 | 0.86 | 1 | `6b9551337872ae82…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T211916Z` | 2026-12-08T21:19:16.824467+00:00 | 0.46 | 1 | `68f0a3de88f2878d…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T211916Z` | 2026-12-08T21:19:16.824406+00:00 | 0.515 | 1 | `46b23a1a114381da…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T211926Z` | 2026-12-08T21:19:26.316037+00:00 | 0.36 | 1 | `e90ae7927b260551…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T211926Z` | 2026-12-08T21:19:26.310891+00:00 | 0.34 | 1 | `3d8e9f5fb4fd7a94…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T211934Z` | 2026-12-08T21:19:34.214711+00:00 | 0.34 | 1 | `50fcf9e38aa22c02…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T211934Z` | 2026-12-08T21:19:34.210782+00:00 | 0.36 | 1 | `a6c95abf8b3f5541…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T211943Z` | 2026-12-08T21:19:43.170684+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | HTTPError: HTTP Error 503: Service Unavailable |
| `edo-6140-20261208T211943Z` | 2026-12-08T21:19:43.167831+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | HTTPError: HTTP Error 503: Service Unavailable |
| `edo-3205-20261208T211946Z` | 2026-12-08T21:19:46.720528+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261208T211946Z` | 2026-12-08T21:19:46.695780+00:00 | 0.4875 | 1 | `111eabb7c4c820ee…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T211955Z` | 2026-12-08T21:19:55.871584+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | URLError: <urlopen error timed out> |
| `edo-6140-20261208T211955Z` | 2026-12-08T21:19:55.857527+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | URLError: <urlopen error timed out> |
| `edo-3205-20261208T212008Z` | 2026-12-08T21:20:09.152360+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | URLError: <urlopen error timed out> |
| `edo-6140-20261208T212008Z` | 2026-12-08T21:20:09.149084+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | URLError: <urlopen error timed out> |
| `edo-3205-20261208T212022Z` | 2026-12-08T21:20:22.623858+00:00 | 0.0 | 0 | `e3b0c44298fc1c14…` | URLError: <urlopen error timed out> |
| `edo-6140-20261208T212022Z` | 2026-12-08T21:20:22.516676+00:00 | 26.78 | 1 | `2641e90b8a7c3a8e…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T212035Z` | 2026-12-08T21:20:35.896273+00:00 | 16.2275 | 1 | `774333867163f3f8…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261208T212059Z` | 2026-12-08T21:20:59.927381+00:00 | 231.0 | 1 | `6c0e60013fb3454c…` |  |
| `edo-6140-20261208T212059Z` | 2026-12-08T21:20:59.923290+00:00 | 231.0 | 1 | `cd8f881a309785ce…` |  |
| `edo-3205-20261208T212500Z` | 2026-12-08T21:25:00.711646+00:00 | 1190.0 | 4 | `f6dbbda2ce40def5…` |  |
| `edo-6140-20261208T212500Z` | 2026-12-08T21:25:00.876715+00:00 | 1190.0 | 4 | `4ca7305ac52eb3cb…` |  |
| `jl1edu-3205-20261208T212500Z` | 2026-12-08T21:25:00.225274+00:00 | 586.86 | 2 | `09e4e4a0c09700c4…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261208T212500Z` | 2026-12-08T21:25:00.292246+00:00 | 586.84 | 2 | `54e0b5b4372dab53…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T213451Z` | 2026-12-08T21:34:51.383109+00:00 | 599.0 | 2 | `e566011860d8054c…` |  |
| `jl1edu-6140-20261208T213451Z` | 2026-12-08T21:34:51.380280+00:00 | 599.0 | 2 | `961268fb5c4f852a…` |  |
| `edo-3205-20261208T214500Z` | 2026-12-08T21:45:00.782566+00:00 | 1190.0 | 4 | `fac7e5f94aae571c…` |  |
| `edo-6140-20261208T214500Z` | 2026-12-08T21:45:00.841242+00:00 | 1190.0 | 4 | `465e4ca66293ed12…` |  |
| `jl1edu-3205-20261208T214500Z` | 2026-12-08T21:45:00.838430+00:00 | 1190.0 | 4 | `8e09c74981f9a8bd…` |  |
| `jl1edu-6140-20261208T214500Z` | 2026-12-08T21:45:00.904491+00:00 | 1190.0 | 4 | `19a3b270df4b5b22…` |  |
| `edo-3205-20261208T220500Z` | 2026-12-08T22:05:00.747562+00:00 | 1190.0 | 4 | `71bc86d928a76139…` |  |
| `edo-6140-20261208T220500Z` | 2026-12-08T22:05:00.836328+00:00 | 1190.0 | 4 | `1ba61b589f312c8f…` |  |
| `jl1edu-3205-20261208T220500Z` | 2026-12-08T22:05:01.129248+00:00 | 1190.0 | 4 | `11176ea4e4a39bf5…` |  |
| `jl1edu-6140-20261208T220500Z` | 2026-12-08T22:05:00.194118+00:00 | 1190.0 | 4 | `aff5680fcef056c3…` |  |
| `edo-3205-20261208T222500Z` | 2026-12-08T22:25:00.789689+00:00 | 1190.0 | 4 | `ee8be2377d133ede…` |  |
| `edo-6140-20261208T222500Z` | 2026-12-08T22:25:00.795784+00:00 | 1190.0 | 4 | `9f49e9ee630a5792…` |  |
| `jl1edu-3205-20261208T222500Z` | 2026-12-08T22:25:00.426905+00:00 | 589.04 | 2 | `8a7d4af93f830c06…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261208T222500Z` | 2026-12-08T22:25:00.543809+00:00 | 588.96 | 2 | `b85ef6517aab80da…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T223453Z` | 2026-12-08T22:34:53.771969+00:00 | 597.0 | 2 | `71079270576416b4…` |  |
| `jl1edu-6140-20261208T223453Z` | 2026-12-08T22:34:53.755181+00:00 | 597.0 | 2 | `d715480690f77bed…` |  |
| `edo-3205-20261208T224500Z` | 2026-12-08T22:45:00.596903+00:00 | 1190.0 | 4 | `42c32872bae6b0f3…` |  |
| `edo-6140-20261208T224500Z` | 2026-12-08T22:45:00.670208+00:00 | 1190.0 | 4 | `b90c8da5bec6841e…` |  |
| `jl1edu-3205-20261208T224500Z` | 2026-12-08T22:45:01.038794+00:00 | 1190.0 | 4 | `c4a8aacc1ef7ac00…` |  |
| `jl1edu-6140-20261208T224500Z` | 2026-12-08T22:45:01.045854+00:00 | 1190.0 | 4 | `88b45e09ae49fc09…` |  |
| `edo-3205-20261208T230500Z` | 2026-12-08T23:05:00.584131+00:00 | 1190.0 | 4 | `d95b202d8e6d1ef0…` |  |
| `edo-6140-20261208T230500Z` | 2026-12-08T23:05:00.643651+00:00 | 1190.0 | 4 | `89db6606241fa771…` |  |
| `jl1edu-3205-20261208T230500Z` | 2026-12-08T23:05:00.447490+00:00 | 1190.0 | 4 | `1ac575f31cd7bc40…` |  |
| `jl1edu-6140-20261208T230500Z` | 2026-12-08T23:05:00.388054+00:00 | 1190.0 | 4 | `0e1d974e74875aa0…` |  |
| `edo-3205-20261208T232500Z` | 2026-12-08T23:25:00.602515+00:00 | 1190.0 | 4 | `e81b3c8ee05991ff…` |  |
| `edo-6140-20261208T232500Z` | 2026-12-08T23:25:00.602491+00:00 | 1190.0 | 4 | `50299d452203ea01…` |  |
| `jl1edu-3205-20261208T232500Z` | 2026-12-08T23:25:00.811020+00:00 | 590.4 | 2 | `2a44f65ec0c7551f…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261208T232500Z` | 2026-12-08T23:25:00.814810+00:00 | 590.38 | 2 | `9ce6bdd36ea5c217…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261208T233455Z` | 2026-12-08T23:34:55.528254+00:00 | 595.0 | 2 | `5205278a73df455e…` |  |
| `jl1edu-6140-20261208T233455Z` | 2026-12-08T23:34:55.548067+00:00 | 595.0 | 2 | `5f68062f5d2e9432…` |  |
| `edo-3205-20261208T234500Z` | 2026-12-08T23:45:00.486900+00:00 | 590.0 | 2 | `d43cd8ac6dbd429b…` |  |
| `edo-6140-20261208T234500Z` | 2026-12-08T23:45:00.568688+00:00 | 590.0 | 2 | `a2ea61575a419414…` |  |
| `jl1edu-3205-20261208T234500Z` | 2026-12-08T23:45:00.843831+00:00 | 590.0 | 2 | `2d0c7bccc9b2e804…` |  |
| `jl1edu-6140-20261208T234500Z` | 2026-12-08T23:45:00.883460+00:00 | 590.0 | 2 | `ca7a444ca2bec2f5…` |  |
