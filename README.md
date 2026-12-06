# KCBS-2 registered block 20261206T085500Z: four-channel I/Q recording (lossless)

Planned 2026-12-06T08:55:00Z to 2026-12-06T14:55:00Z. JL1EDU (Yokohama, `jl1edu-`) and 7L4IOU (Edogawa, `edo-`), each on 6140 and 3205 kHz,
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
python restore.py 20261206T085500Z/<cell> <cell>.wav
gunzip -c 20261206T085500Z/<cell>/timing.csv.gz > <cell>.wav.timing.csv
cp 20261206T085500Z/<cell>/receipt.json <cell>.wav.json
```

`restore.py` refuses to write unless every part's digest and order, the reassembled PCM SHA-256 and the sample count
match the receipt. `MANIFEST.sha256` covers `restore.py`, `.gitignore`, `block.json` and every cell's
`MANIFEST.sha256`.

## Gaps between cells (more than 5 s)

A cell's interval starts at its first packet timestamp minus the sample offset (the connect time where there is no
timestamp, 1 to 3 s earlier) and lasts `sample_pairs / 48000` s. The gaps listed are those between the cells that
are on this branch; `block.json` also holds the gaps between all recorded cells (see the notes for what caused them).

- `edo-3205`: 2026-12-06T09:14:52.744260+00:00 to 2026-12-06T09:15:02.424408+00:00 (9.7 s)
- `edo-3205`: 2026-12-06T09:30:07.751908+00:00 to 2026-12-06T09:30:23.064560+00:00 (15.3 s)
- `edo-3205`: 2026-12-06T09:30:24.519560+00:00 to 2026-12-06T09:30:33.304569+00:00 (8.8 s)
- `edo-3205`: 2026-12-06T09:30:47.299569+00:00 to 2026-12-06T09:30:56.904553+00:00 (9.6 s)
- `edo-3205`: 2026-12-06T09:34:51.904553+00:00 to 2026-12-06T09:35:02.464571+00:00 (10.6 s)
- `edo-3205`: 2026-12-06T09:54:52.464571+00:00 to 2026-12-06T09:55:02.404868+00:00 (9.9 s)
- `edo-3205`: 2026-12-06T10:04:19.224868+00:00 to 2026-12-06T10:04:24.664926+00:00 (5.4 s)
- `edo-3205`: 2026-12-06T10:14:52.664926+00:00 to 2026-12-06T10:15:02.304955+00:00 (9.6 s)
- `edo-3205`: 2026-12-06T10:34:52.304955+00:00 to 2026-12-06T10:35:03.065171+00:00 (10.8 s)
- `edo-3205`: 2026-12-06T10:54:53.065171+00:00 to 2026-12-06T10:55:02.445341+00:00 (9.4 s)
- `edo-3205`: 2026-12-06T11:14:52.445341+00:00 to 2026-12-06T11:15:03.105481+00:00 (10.7 s)
- `edo-3205`: 2026-12-06T11:24:16.625481+00:00 to 2026-12-06T11:47:31.105809+00:00 (1394.5 s)
- `edo-3205`: 2026-12-06T11:54:53.105809+00:00 to 2026-12-06T11:55:02.585874+00:00 (9.5 s)
- `edo-3205`: 2026-12-06T12:14:52.585874+00:00 to 2026-12-06T12:15:03.166066+00:00 (10.6 s)
- `edo-6140`: 2026-12-06T09:14:52.564260+00:00 to 2026-12-06T09:15:03.484408+00:00 (10.9 s)
- `edo-6140`: 2026-12-06T09:30:07.744408+00:00 to 2026-12-06T09:30:23.264560+00:00 (15.5 s)
- `edo-6140`: 2026-12-06T09:30:24.504560+00:00 to 2026-12-06T09:30:33.424569+00:00 (8.9 s)
- `edo-6140`: 2026-12-06T09:30:47.284569+00:00 to 2026-12-06T09:30:56.484553+00:00 (9.2 s)
- `edo-6140`: 2026-12-06T09:34:51.484553+00:00 to 2026-12-06T09:35:02.924570+00:00 (11.4 s)
- `edo-6140`: 2026-12-06T09:54:52.924570+00:00 to 2026-12-06T09:55:02.924868+00:00 (10.0 s)
- `edo-6140`: 2026-12-06T10:14:52.924868+00:00 to 2026-12-06T10:15:02.124955+00:00 (9.2 s)
- `edo-6140`: 2026-12-06T10:34:52.124955+00:00 to 2026-12-06T10:35:02.825171+00:00 (10.7 s)
- `edo-6140`: 2026-12-06T10:54:52.825171+00:00 to 2026-12-06T10:55:02.825341+00:00 (10.0 s)
- `edo-6140`: 2026-12-06T11:14:52.825341+00:00 to 2026-12-06T11:15:02.605481+00:00 (9.8 s)
- `edo-6140`: 2026-12-06T11:24:16.625481+00:00 to 2026-12-06T11:47:31.905809+00:00 (1395.3 s)
- `edo-6140`: 2026-12-06T11:54:53.905809+00:00 to 2026-12-06T11:55:02.585874+00:00 (8.7 s)
- `edo-6140`: 2026-12-06T12:14:52.585874+00:00 to 2026-12-06T12:15:03.626066+00:00 (11.0 s)
- `jl1edu-3205`: 2026-12-06T09:14:51.623768+00:00 to 2026-12-06T09:15:02.203511+00:00 (10.6 s)
- `jl1edu-3205`: 2026-12-06T09:32:54.343511+00:00 to 2026-12-06T09:35:01.883121+00:00 (127.5 s)
- `jl1edu-3205`: 2026-12-06T09:54:51.883121+00:00 to 2026-12-06T09:55:01.722890+00:00 (9.8 s)
- `jl1edu-3205`: 2026-12-06T10:14:51.722890+00:00 to 2026-12-06T10:15:02.442692+00:00 (10.7 s)
- `jl1edu-3205`: 2026-12-06T10:32:56.202692+00:00 to 2026-12-06T10:35:01.762391+00:00 (125.6 s)
- `jl1edu-3205`: 2026-12-06T10:54:51.762391+00:00 to 2026-12-06T10:55:02.281625+00:00 (10.5 s)
- `jl1edu-3205`: 2026-12-06T11:14:52.281625+00:00 to 2026-12-06T11:15:01.901062+00:00 (9.6 s)
- `jl1edu-3205`: 2026-12-06T11:24:16.741037+00:00 to 2026-12-06T11:47:30.641062+00:00 (1393.9 s)
- `jl1edu-3205`: 2026-12-06T11:54:52.641062+00:00 to 2026-12-06T11:55:02.161078+00:00 (9.5 s)
- `jl1edu-3205`: 2026-12-06T12:14:52.161078+00:00 to 2026-12-06T12:15:02.381230+00:00 (10.2 s)
- `jl1edu-3205`: 2026-12-06T12:33:01.161230+00:00 to 2026-12-06T12:35:01.841210+00:00 (120.7 s)
- `jl1edu-6140`: 2026-12-06T09:14:51.603768+00:00 to 2026-12-06T09:15:02.363511+00:00 (10.8 s)
- `jl1edu-6140`: 2026-12-06T09:32:54.343511+00:00 to 2026-12-06T09:35:01.883121+00:00 (127.5 s)
- `jl1edu-6140`: 2026-12-06T09:54:51.883121+00:00 to 2026-12-06T09:55:01.382890+00:00 (9.5 s)
- `jl1edu-6140`: 2026-12-06T10:14:52.362768+00:00 to 2026-12-06T10:15:02.002692+00:00 (9.6 s)
- `jl1edu-6140`: 2026-12-06T10:32:56.202692+00:00 to 2026-12-06T10:35:01.782391+00:00 (125.6 s)
- `jl1edu-6140`: 2026-12-06T10:54:51.782391+00:00 to 2026-12-06T10:55:02.421625+00:00 (10.6 s)
- `jl1edu-6140`: 2026-12-06T11:14:52.421625+00:00 to 2026-12-06T11:15:02.041062+00:00 (9.6 s)
- `jl1edu-6140`: 2026-12-06T11:24:16.741062+00:00 to 2026-12-06T11:47:30.681062+00:00 (1393.9 s)
- `jl1edu-6140`: 2026-12-06T11:54:52.681062+00:00 to 2026-12-06T11:55:02.461078+00:00 (9.8 s)
- `jl1edu-6140`: 2026-12-06T12:14:52.461078+00:00 to 2026-12-06T12:15:02.001230+00:00 (9.5 s)

## Notes

- Recording interrupted on all four channels from 2026-12-06T11:24:16Z to 11:47:28Z: the recording machine was restarted, the recorders lost their connections at 11:24:16Z and the loops were relaunched with the original START and END at 11:47:28Z.
- Receivers closed several connections earlier in the block (ConnectionClosedError in the per-cell recorder error); the loops reconnected on their own.

## Cells not on this branch, or with a problem

- `edo-3205-20261206T123500Z`: not closed (empty or unfinished receipt), not on this branch
- `edo-6140-20261206T123500Z`: not closed (empty or unfinished receipt), not on this branch
- `jl1edu-6140-20261206T123500Z`: not closed (empty or unfinished receipt), not on this branch

## Cells

| cell | started (UTC) | seconds | parts | PCM SHA-256 | recorder error |
|---|---|---:|---:|---|---|
| `edo-3205-20261206T085516Z` | 2026-12-06T08:55:16.235773+00:00 | 1174.0 | 4 | `342c20debf7a8d8c…` |  |
| `edo-6140-20261206T085516Z` | 2026-12-06T08:55:16.235773+00:00 | 1174.0 | 4 | `df67159dbf2f97c5…` |  |
| `jl1edu-3205-20261206T085516Z` | 2026-12-06T08:55:16.237109+00:00 | 1174.0 | 4 | `a641b1a7bad06de3…` |  |
| `jl1edu-6140-20261206T085516Z` | 2026-12-06T08:55:16.235776+00:00 | 1174.0 | 4 | `420e60cb4d2487ef…` |  |
| `edo-3205-20261206T091500Z` | 2026-12-06T09:15:00.187348+00:00 | 905.3275 | 4 | `f9f9a515a71e7aa9…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261206T091500Z` | 2026-12-06T09:15:00.985080+00:00 | 904.26 | 4 | `3e309797921aeac1…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261206T091500Z` | 2026-12-06T09:15:00.807424+00:00 | 1072.14 | 4 | `022a024c520b1ba6…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261206T091500Z` | 2026-12-06T09:15:00.792160+00:00 | 1071.98 | 4 | `88c3fddb90d93d50…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261206T093020Z` | 2026-12-06T09:30:20.737463+00:00 | 1.455 | 1 | `a7bd2cc5eb2a9a5d…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261206T093020Z` | 2026-12-06T09:30:20.744666+00:00 | 1.24 | 1 | `4ff1aca85776811d…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261206T093032Z` | 2026-12-06T09:30:32.076219+00:00 | 13.995 | 1 | `97d3582145bedfac…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261206T093032Z` | 2026-12-06T09:30:32.101896+00:00 | 13.86 | 1 | `7c5a0044811958e3…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261206T093055Z` | 2026-12-06T09:30:55.168529+00:00 | 235.0 | 1 | `c16b67c4764d725a…` |  |
| `edo-6140-20261206T093055Z` | 2026-12-06T09:30:55.150587+00:00 | 235.0 | 1 | `37753eb5ab02f49f…` |  |
| `edo-3205-20261206T093500Z` | 2026-12-06T09:35:00.262590+00:00 | 1190.0 | 4 | `4f635a3672e80e45…` |  |
| `edo-6140-20261206T093500Z` | 2026-12-06T09:35:00.908639+00:00 | 1190.0 | 4 | `e0bc7cb10432042a…` |  |
| `jl1edu-3205-20261206T093500Z` | 2026-12-06T09:35:00.548241+00:00 | 1190.0 | 4 | `901eca1657802814…` |  |
| `jl1edu-6140-20261206T093500Z` | 2026-12-06T09:35:00.550325+00:00 | 1190.0 | 4 | `9c614eda09525e63…` |  |
| `edo-3205-20261206T095500Z` | 2026-12-06T09:55:00.901725+00:00 | 556.82 | 2 | `5aac71f3f21f27b0…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261206T095500Z` | 2026-12-06T09:55:00.333587+00:00 | 1190.0 | 4 | `e3c1b2d3bf4481f2…` |  |
| `jl1edu-3205-20261206T095500Z` | 2026-12-06T09:55:00.075629+00:00 | 1190.0 | 4 | `f103ed34b4982047…` |  |
| `jl1edu-6140-20261206T095500Z` | 2026-12-06T09:55:00.074809+00:00 | 659.14 | 3 | `1fd5dfefb9a1f621…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261206T100422Z` | 2026-12-06T10:04:22.543046+00:00 | 628.0 | 3 | `7011da6b1904494c…` |  |
| `jl1edu-6140-20261206T100603Z` | 2026-12-06T10:06:03.716432+00:00 | 527.0 | 2 | `d4492210d1724cfd…` |  |
| `edo-3205-20261206T101500Z` | 2026-12-06T10:15:00.081575+00:00 | 1190.0 | 4 | `bd2de1a32e83ae87…` |  |
| `edo-6140-20261206T101500Z` | 2026-12-06T10:15:00.398351+00:00 | 1190.0 | 4 | `ba64a8ff5d3540c9…` |  |
| `jl1edu-3205-20261206T101500Z` | 2026-12-06T10:15:00.929808+00:00 | 1073.76 | 4 | `956f96006adcb909…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261206T101500Z` | 2026-12-06T10:15:00.575855+00:00 | 1074.2 | 4 | `b1820bf739c49f47…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261206T103500Z` | 2026-12-06T10:35:00.732230+00:00 | 1190.0 | 4 | `ee8e01dee146e9be…` |  |
| `edo-6140-20261206T103500Z` | 2026-12-06T10:35:00.574058+00:00 | 1190.0 | 4 | `5f72f8704ad82810…` |  |
| `jl1edu-3205-20261206T103500Z` | 2026-12-06T10:35:00.404100+00:00 | 1190.0 | 4 | `34121055eb1dcb32…` |  |
| `jl1edu-6140-20261206T103500Z` | 2026-12-06T10:35:00.413348+00:00 | 1190.0 | 4 | `44217d675745a774…` |  |
| `edo-3205-20261206T105500Z` | 2026-12-06T10:55:00.490482+00:00 | 1190.0 | 4 | `8a4f3f8eb8262392…` |  |
| `edo-6140-20261206T105500Z` | 2026-12-06T10:55:00.243376+00:00 | 1190.0 | 4 | `5a065bc9a4a9ba3b…` |  |
| `jl1edu-3205-20261206T105500Z` | 2026-12-06T10:55:00.983666+00:00 | 1190.0 | 4 | `11f23e3ea9228cd7…` |  |
| `jl1edu-6140-20261206T105500Z` | 2026-12-06T10:55:00.988505+00:00 | 1190.0 | 4 | `87791f7aa155f9fe…` |  |
| `edo-3205-20261206T111500Z` | 2026-12-06T11:15:00.889060+00:00 | 553.52 | 2 | `4bd0105dcb42e06a…` | ConnectionClosedError: no close frame received or sent |
| `edo-6140-20261206T111500Z` | 2026-12-06T11:15:00.255034+00:00 | 554.02 | 2 | `b5948723a6289e74…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261206T111500Z` | 2026-12-06T11:15:00.493127+00:00 | 244.02 | 1 | `728bc6b63d3a166a…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261206T111500Z` | 2026-12-06T11:15:00.658094+00:00 | 554.7 | 2 | `736ac776d851101b…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261206T111909Z` | 2026-12-06T11:19:09.123031+00:00 | 97.8 | 1 | `1c1afff45b64fdd8…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261206T112051Z` | 2026-12-06T11:20:51.736432+00:00 | 203.5 | 1 | `a16e50de7634473a…` | ConnectionClosedError: no close frame received or sent |
| `edo-3205-20261206T114728Z` | 2026-12-06T11:47:29.025091+00:00 | 442.0 | 2 | `4461e9f5de8f4d2e…` |  |
| `edo-6140-20261206T114728Z` | 2026-12-06T11:47:29.041311+00:00 | 442.0 | 2 | `60c6ba7a5fafc17d…` |  |
| `jl1edu-3205-20261206T114728Z` | 2026-12-06T11:47:29.025695+00:00 | 442.0 | 2 | `03591c5077f45c33…` |  |
| `jl1edu-6140-20261206T114728Z` | 2026-12-06T11:47:29.025084+00:00 | 442.0 | 2 | `4779dde279e2d2f3…` |  |
| `edo-3205-20261206T115500Z` | 2026-12-06T11:55:00.535404+00:00 | 1190.0 | 4 | `661b6c899a6961a7…` |  |
| `edo-6140-20261206T115500Z` | 2026-12-06T11:55:00.345386+00:00 | 1190.0 | 4 | `749382b1e356bc26…` |  |
| `jl1edu-3205-20261206T115500Z` | 2026-12-06T11:55:00.844784+00:00 | 1190.0 | 4 | `2ea0fcd2fe9a1cb2…` |  |
| `jl1edu-6140-20261206T115500Z` | 2026-12-06T11:55:00.874846+00:00 | 1190.0 | 4 | `f69b3f0f4b7701d0…` |  |
| `edo-3205-20261206T121500Z` | 2026-12-06T12:15:01.007531+00:00 | 1190.0 | 4 | `3bcddb409c8e7a97…` |  |
| `edo-6140-20261206T121500Z` | 2026-12-06T12:15:01.071839+00:00 | 1190.0 | 4 | `4554736ed0492ba8…` |  |
| `jl1edu-3205-20261206T121500Z` | 2026-12-06T12:15:00.356168+00:00 | 1078.78 | 4 | `e99e43a4c57a90b3…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-6140-20261206T121500Z` | 2026-12-06T12:15:00.667394+00:00 | 1079.16 | 4 | `eb132a3b2f51ca26…` | ConnectionClosedError: no close frame received or sent |
| `jl1edu-3205-20261206T123500Z` | 2026-12-06T12:35:00.453237+00:00 | 800.92 | 3 | `7c9af298aec60bd9…` | ConnectionClosedError: no close frame received or sent |
