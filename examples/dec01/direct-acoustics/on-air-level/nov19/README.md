# November 19 whole-recording music level test

The receiver applied the frozen four-coefficient level estimator to **5,838 TCX frames** from the original 6140 kHz CS8 recording labelled 17:31:39. It consumed all 298,538,240 complex input pairs at 912 kHz (327.345 seconds), identified service A00002, and produced 804 native MSC rows, 3,075 CRC-valid packets, 732 CRC-valid assigned units and 235 complete groups. It supplied zero complete programme audio words. Two whole-file replays gave identical model outputs. [Source, projection and output checksums](receipt.json) · [Frozen estimator](../README.md)

The 732 accepted transport units contained 14,640 slots. Six additional partially received phases contributed directly observed octets. Across complete and partial phases the receiver supplied all 22 required octets on 14,699 slots, with full spectral context on 14,591. The same Brahms, Fishin and Vibeace recordings trained the spectral model. All November 19 predictions were complete before the historical music entered validation. [Protocol](protocol.md) · [Scorer](evaluate_nov19.py)

## Locating the historical passage

The published 8.4-second *Mother's Voice* WAV begins at **58.800 seconds** in the longer historical MP3. Its best normalized waveform correlation was 0.9989, compared with 0.0540 at the strongest position more than a second away. Each of three disjoint thirds independently recovered sample 940,800, exactly MP3 frame 2,940. The public documents identify the performance and recording, but give no starting native counter and slot for either audio file. The WAV header contains no such timestamp. [Original historical publication](https://github.com/skgsara/kcbs-drm/blob/d47857a52414478656063c6ac7a1c96e2433b247/README.md#november-19-recordings-on-6140-khz) · [Historical timing checks](receipt.json)

An independent test compared directly observed TCX lag intervals with periodicity in the MP3, excluding the entire 8.4-second passage and a two-second guard on either side. Two disjoint search sections and a separate validation section returned the same candidate frame from a search of 11,181 offsets. The first search section missed its registered 0.01 margin over distant offsets. Shuffled timing controls exceeded the observed maximum in 1 of 63 draws in that section and 7 of 63 on the validation section. The registered test therefore left the native origin unresolved. A November 19 level correlation, spectral distance or equivalent erasure cannot be reported from that timing test. [Timing protocol](alignment-protocol.md) · [Timing results](alignment.json)

An independent check counted exact ACELP subframe periods at the nominated origin. The full CS8 carried exact periods on 2,603 words. Only 11 fell within the proposed 103.2-second recording, and none fell within the previously untouched validation strips. The counts in the three registered sections were 4, 7 and 0, too few to run the confirmation against historical audio. [ACELP confirmation protocol](acelp-alignment-protocol.md) · [Counts](acelp-alignment.json)

Returns from known local EVS erasures provided an independent timing cue after MP3 compression. In six trials on three music recordings the strongest average waveform rise occurred on the exact return frame. The November 19 receiver supplied just four comparable restarts in the first proposed half and one in the second outside the guarded passage. The second half lacked enough landmarks to validate the historical origin. [Concealment and reception restart study](loss-timing/README.md)

A separate test predicted ten structural mode classes using only relative spectral shape, trained on two unrelated music recordings and evaluated on a third with known timing. The correct origin was the unique best match in five of nine held-out sections, and four sections passed all ambiguity and shuffle checks. One section selected the adjacent 20 ms frame. The controls therefore did not establish the timing precision needed to apply that method to the broadcast. [Structural mode and spectral shape study](mode-timing/README.md)

The MP3's 69.0625 ms demux start corresponds to its 1,105 encoder-skip samples at 16 kHz. This describes the encoded file's local timing. The relative WAV start of 2,940 frames is divisible by 60, so the two historical files share a position modulo 60 if they use the same frame grid. Their native position within a group still requires an independent anchor. A separately documented role-zero interpolation utility does not identify either release as one of its inputs. [Original publication](https://github.com/skgsara/kcbs-drm/commit/d47857a52414478656063c6ac7a1c96e2433b247) · [Interpolation utility and its input convention](https://github.com/skgsara/kcbs-drm/blob/d47857a52414478656063c6ac7a1c96e2433b247/scripts/interpolate_evs_audio.py#L1-L6)

## Reproduction

Using newly available signed excitation samples, all four speech controls located the correct 20 ms origin after MP3 compression. The full November 19 IQ supplied signed pulse evidence on 9, 11 and 25 distinct words in the three prior timing sections. With comparable counts, known music subjected to 50% erasure gave only 26/64 correct locations in one trial. The independent music controls did not qualify this timing method for the November 19 reference. [Measured pulse synchrony and controls](pulse-timing/README.md)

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
