# The December 4 streams probe, 19:59–22:30 UTC (2026-12-04 to 05)

Made by `examples/dec04/streams/pack_streams.py` on branch `claude/keen-tesla-rkap43`. Development data: the
recordings behind [probe-2000.md](../../tree/main/examples/dec04/streams/probe-2000.md), which found the DRM
carrying the KCBS-3 stream's programme near-live at 22:00–22:26 UTC (07:00–07:26 KST). Nothing here is
registered, and none of it may serve as fresh data for a confirmatory test.

## What is here

- `keyed/<recording>/`: the keyed listener's output for every 6140 kHz recording on JL1EDU (Yokohama,
  `jl1edu-`) and 7L4IOU (Edogawa, `edo-`): `keyed.flac` (the 32 kHz `keyed.wav`, lossless), `keyed.192`,
  `keys.npz`, `report.json`, and the receiver's `rx/*.json` and `rx/*.log`. `rx/rf/` and `rx/transport/` are not
  packed.
- `amwav/`: the 6100 kHz AM audio from `am_line.py` on the carrier line (`-line0`) and at −55 Hz (`-line-55`), 12 kHz,
  as lossless FLAC, for every 6100 kHz recording, with all the JSON. The envelope and +88 Hz audio are not packed;
  they can be rebuilt from the I/Q where it is packed.
- `streams/`: the Koryo Front HLS captures made by `hls_record.py`: `kcbs3/` and `pyfm/` in full (`segments.csv` with
  each segment's program date-time and receipt time, and every `.ts`), `kcbs/` as `segments.csv` and its first 20
  segments, because that stream carried only an idle floor all night.
- `iq/<recording>/`: the raw I/Q of the 10 recordings (6140 and 6100 kHz, both receivers) that overlap
  22:00–22:30 UTC by at least 60 s: `part-NN.flac` (300 s parts of the signed 16-bit stereo I/Q at 48 kHz),
  `parts.json`, `receipt.json` (the recorder's receipt) and `timing.csv.gz` (packet timing). The rest of the
  probe's I/Q (5.3 GB as WAV) was not packed.
- `iq-receipts/`: every recording's receipt, packed or not, so that the whole session's timing is on record.
- `flac.json`: for every FLAC in `keyed/` and `amwav/`, the original WAV's rate, frames and PCM SHA-256.
- `restore.py` (as on `data-dec04-capture`) and `restore_probe.py`.

## Rebuilding the probe directory

```sh
python restore_probe.py OUT
```

writes `OUT/keyed/<recording>/keyed.wav`, `OUT/amwav/*.wav`, `OUT/streams/`, every recording's receipt as
`OUT/iq/<recording>.wav.json`, and `OUT/iq/<recording>.wav` with `.wav.timing.csv` for the packed I/Q, checking
every PCM SHA-256 against `flac.json` or the receipt. `session_search.py`'s AM modes find segments through
`iq/*.wav`, so on a restored directory they cover only the packed I/Q (21:50–22:30 UTC) unless that glob is
changed. `OUT` then has the
layout of `work/streams/probe-2000/` that `analyse_probe.py`, `session_search.py`, `drm_lag_cluster.py` and the
scripts in `probe-2000/checks/` read (only the line0 and −55 Hz AM audio, and I/Q for 22:00–22:30 only).
One I/Q recording alone: `python restore.py iq/<recording> <recording>.wav`.

`MANIFEST.sha256` covers every file except itself.

| recording | started (UTC) | seconds | overlap with 22:00–22:30 (s) | parts | PCM SHA-256 |
|---|---|---:|---:|---:|---|
| `iq/edo-6100-20261204T215015Z` | 2026-12-04T21:50:16.048342+00:00 | 1200.0 | 616 | 4 | `eb64c809674b56f9…` |
| `iq/edo-6100-20261204T221021Z` | 2026-12-04T22:10:21.387157+00:00 | 110.42 | 110 | 1 | `61ae08d70d79ea7a…` |
| `iq/edo-6100-20261204T221216Z` | 2026-12-04T22:12:17.055549+00:00 | 1063.2 | 1063 | 4 | `e6662c604a376ec3…` |
| `iq/edo-6140-20261204T214752Z` | 2026-12-04T21:47:52.469027+00:00 | 1200.0 | 472 | 4 | `3e73b1077531dfc6…` |
| `iq/edo-6140-20261204T220757Z` | 2026-12-04T22:07:57.286066+00:00 | 1200.0 | 1200 | 4 | `f0bbcc7ee155e804…` |
| `iq/edo-6140-20261204T222802Z` | 2026-12-04T22:28:02.902782+00:00 | 118.0 | 117 | 1 | `22bde7eb84160a66…` |
| `iq/jl1edu-6100-20261204T220059Z` | 2026-12-04T22:00:59.239283+00:00 | 573.94 | 574 | 2 | `345d5e25dc483b19…` |
| `iq/jl1edu-6100-20261204T221037Z` | 2026-12-04T22:10:37.644364+00:00 | 1163.0 | 1162 | 4 | `38d71a9e30c4d5a6…` |
| `iq/jl1edu-6140-20261204T220059Z` | 2026-12-04T22:00:59.216500+00:00 | 1200.0 | 1200 | 4 | `13c10c051f9d64cd…` |
| `iq/jl1edu-6140-20261204T222105Z` | 2026-12-04T22:21:05.694123+00:00 | 535.0 | 534 | 2 | `27be4844903e18fb…` |
