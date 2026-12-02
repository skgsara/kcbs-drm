# Restarting Dream on overlapping IQ windows

Restarting acquisition on 64-second windows added **41 CRC-valid packets and four complete groups at 3205 kHz**, and **31 packets and two complete groups at 6140 kHz**. Each frequency used only its own original IQ samples. All previously accepted packets, units and groups remained byte-identical. A second full experiment reproduced all 20 window/profile MSC dumps, signalling traces and the final transport and field exports. [Protocol](protocol.md) · [Per-window receipts and field counts](result.json)

| Recording and assembly | Assigned packet coordinates | CRC-valid data units | Complete groups |
|---|---:|---:|---:|
| 3205 kHz, original whole-file three-pass receiver | 1,578 | 389 | 121 |
| 3205 kHz, plus Wiener windows | 1,590 | 392 | 122 |
| 3205 kHz, plus Wiener and linear-time windows | **1,619** | **399** | **125** |
| 6140 kHz, original whole-file three-pass receiver | 1,859 | 453 | 131 |
| 6140 kHz, plus Wiener windows | 1,888 | 460 | 133 |
| 6140 kHz, plus Wiener and linear-time windows | **1,890** | **461** | **133** |

A fresh whole-file Wiener pass reproduced the original primary MSC and signalling for each frequency. Starting at zero but stopping the receiver after 64 seconds contributed no new packet. At 3205 kHz the new packet observations came from windows starting at 56 and 112 seconds. At 6140 kHz both estimators received the same 28 additional packet coordinates in the window starting at 224 seconds.

| Additional IQ-derived observations over the three-pass baseline | 3205 kHz | 6140 kHz |
|---|---:|---:|
| Directly carried bits | 35,864 | 27,496 |
| Slots with a known mode octet | 203 | 152 |
| Slots with an exported acoustic field | 196 | 148 |
| TCX20 slots with predictor-period bounds | 64 | 0 |
| VOICED subframes with period bounds | 96 | 211 |
| Signed nonzero excitation positions on incomplete speech tracks | 17 | 32 |
| Complete literal text blocks examined | 10 | 8 |
| Verified literal text records | 0 | 0 |

The 3205 input is the WebSDR WAV dated November 15 at 10:58 UTC. The 6140 input is `6140you.wav`, whose RF acquisition date remains unconfirmed. Starts were fixed at 0, 56, 112 and 168 seconds for 3205 and at 0, 56, 112, 168, 224 and 280 seconds for 6140. Last windows end at the actual EOF. The receipt reports half-open source sample ranges on the native 12,000 Hz or 22,050 Hz clock. The latter passes through the ordinary receiver's whole-recording zero-offset 12 kHz channel filter before window selection. Packet coordinates come from separately received counter and phase evidence. A Dream row index alone does not establish a sample timestamp.

Each window independently signalled data service A00002. Only records with accepted native packet CRCs and counter/phase evidence entered assembly. The verifier compared each packet body with each cited 182-byte native wire, verified all complete 716-byte units against the unit CRC, and compared the bytes of all 2,148-byte groups. There were zero conflicting units or failed reassembled CRCs. The new complete counters were 43004971, 43004983, 43005006 and 43005010 at 3205, and 43790563 and 43790564 at 6140. Reacquisition supplied transport and additional directly observable fields. The literal record parser accepted no text, and the experiment supplied no complete programme words. [Independent verifier](check.py)

## Replay

The normal single-command receiver includes these two window estimators under `--reacquire`. Its 3205 and 6140 kHz outputs reproduced the independent study's packet, complete unit, group, and direct-field hashes. The full November 19 raw recording yielded 238 complete groups with windows and 236 with the three whole-file passes. The raw capture gained seven accepted packets and three complete data units. Across all three original inputs the ordinary command's primary data matched 16 files from each expanded run. [Integrated receiver checks](receiver.json)

| From the integrated receiver with reacquisition | 3205 kHz | 6140 kHz | November 19 raw IQ |
| --- | ---: | ---: | ---: |
| Complete transport groups | 125 | 133 | 238 |
| Exact late GENERIC pitch changes | 1,583 | 2,874 | 3,697 |
| Additional gain-bounded 5 ms subframes | 6,233 | 13,734 | 10,628 |
| Speech frames with 16 bounded filter endpoints | 1,932 | 4,005 | 3,622 |
| Directly observed first glottal impulses | 91 | 377 | 57 |
| Noisy AUDIO frames with observable excitation | 0 | 514 | 0 |
| Verified complete programme words | 0 | 0 | 0 |

Run the first three commands on the same original file and give each a fresh directory. For a raw CS8 source, append `--sample-rate` and its complex sample rate to each receiver command. The final command checks each accepted packet against the recorded native wire and compares the acoustic exports with the physical projections.

```sh
python scripts/receive_drm_iq.py recording.wav work/primary
python scripts/receive_drm_iq.py recording.wav work/three --diversity
python scripts/receive_drm_iq.py recording.wav work/reacquired --reacquire
python examples/receiver-control/reacquisition/verify_receiver.py work/primary work/three work/reacquired
```

Supply the two original WAVs, the pinned finite-input Dream executable and the ordinary three-pass receiver outputs, including their native MSC dumps. Use a new result directory. The receiver can locate each input from its ordinary baseline report. An explicit `--source` path can select another copy with the expected hash. The receipt records the executable, inputs, baseline MSC and per-window MSC hashes.

```sh
study=examples/receiver-control/reacquisition
baselines=work/dec02-spectrum
out=work/reacquisition-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
for trial in first repeat; do
  for khz in 3205 6140; do
    python "$study/run.py" "$khz" "$baselines/$khz-diversity" "$out/$trial/$khz"
  done
done
python "$study/summarize.py" "$out" "$baselines" "$out/result.json"
cmp "$study/result.json" "$out/result.json"
```
