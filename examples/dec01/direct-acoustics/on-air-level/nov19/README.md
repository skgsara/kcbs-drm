# November 19 whole-recording music level test

The receiver applied the frozen four-coefficient level estimator to **5,838 TCX frames** from the original 6140 kHz CS8 recording labelled 17:31:39. It consumed all 298,538,240 complex input pairs at 912 kHz (327.345 seconds), identified service A00002, and produced 804 native MSC rows, 3,075 CRC-valid packets, 732 CRC-valid assigned units and 235 complete groups. It supplied zero complete programme audio words. Two whole-file replays gave identical model outputs. [Source, projection and output checksums](receipt.json) · [Frozen estimator](../README.md)

The 732 accepted transport units contained 14,640 slots. Six additional partially received phases contributed directly observed octets. Across complete and partial phases the receiver supplied all 22 required octets on 14,699 slots, with full spectral context on 14,591. The same Brahms, Fishin and Vibeace recordings trained the spectral model. All November 19 predictions were complete before the historical music entered validation. [Protocol](protocol.md) · [Scorer](evaluate_nov19.py)

## Locating the historical passage

The published 8.4-second *Mother's Voice* WAV begins at **58.800 seconds** in the longer historical MP3. Its best normalized waveform correlation was 0.9989, compared with 0.0540 at the strongest position more than a second away. Each of three disjoint thirds independently recovered sample 940,800, exactly MP3 frame 2,940. The public documents identify the performance and recording, but give no starting native counter and slot for either audio file. The WAV header contains no such timestamp. [Original historical publication](https://github.com/skgsara/kcbs-drm/blob/d47857a52414478656063c6ac7a1c96e2433b247/README.md#november-19-recordings-on-6140-khz) · [Historical timing checks](receipt.json)

An independent test compared directly observed TCX lag intervals with periodicity in the MP3, excluding the entire 8.4-second passage and a two-second guard on either side. Two disjoint search sections and a separate validation section returned the same candidate frame from a search of 11,181 offsets. The first search section missed its registered 0.01 margin over distant offsets. Shuffled timing controls exceeded the observed maximum in 1 of 63 draws in that section and 7 of 63 on the validation section. The registered test therefore left the native origin unresolved. A November 19 level correlation, spectral distance or equivalent erasure cannot be reported from that timing test. [Timing protocol](alignment-protocol.md) · [Timing results](alignment.json)

An independent check counted exact ACELP subframe periods at the nominated origin. The full CS8 carried exact periods on 2,603 words. Only 11 fell within the proposed 103.2-second recording, and none fell within the previously untouched validation strips. The counts in the three registered sections were 4, 7 and 0, too few to run the confirmation against historical audio. [ACELP confirmation protocol](acelp-alignment-protocol.md) · [Counts](acelp-alignment.json)

## Reproduction

Fetch the full signed 8-bit IQ from the public release. The SHA-256 must be `0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f`. Use the same A1 music donors, stock EVS binaries and finite-input Dream build as the November 27 level study. FFmpeg supplies gapless decoding of the repository's historical MP3. Keep the receiver output to replay the separate timing test. [Original IQ](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8) · [Project setup](../../on-air-music-quality/README.md)

```sh
d=examples/dec01/direct-acoustics/on-air-level/nov19
w=work/dec01-iq/nov19-level
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/evaluate_nov19.py" \
  --iq "$w/original.cs8" --receiver "$w/receiver" --output "$w/level-replay.json"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/align.py" \
  --clip-start-sample 940800 --projection "$w/receiver/transport/direct-slots.npz" --output "$w/alignment-replay.json"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/align_acelp.py" \
  --projection "$w/receiver/transport/direct-slots.npz" --output "$w/acelp-alignment-replay.json"
cmp "$w/level-replay.json" "$d/receipt.json"
cmp "$w/alignment-replay.json" "$d/alignment.json"
cmp "$w/acelp-alignment-replay.json" "$d/acelp-alignment.json"
```
