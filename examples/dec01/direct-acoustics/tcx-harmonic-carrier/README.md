# Rendering music with the received TCX period bounds

On the November 27 broadcast, using the received long-term prediction (LTP) period bounds reduced low-band log spectral distance by **0.00270 dB** from the noise baseline. Shuffling the period bounds changed the result by only **0.00014 dB**. Both differences fell below the predeclared 0.10 dB threshold. The new renderer remained above the **75% equivalent-erasure** endpoint of the historical calibration. [Protocol](protocol.md) · [Broadcast results](receipt.json)

| IQ recording | Noise baseline (dB) | Ordered bounds (dB) | Shuffled bounds (dB) | Historical 25% erasure (dB) | Historical 75% erasure (dB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3205 kHz, primary | 11.53517 | 11.53247 | 11.53261 | 3.51596 | 10.48801 |
| 6140 kHz, independent replay | 11.53517 | 11.53247 | 11.53261 | 3.51596 | 10.48801 |

Both original 06:17:22 UTC IQ WAVs independently supplied all 600 frames in the fixed 5.20–17.20 s excerpt. In each recording, **236 frames** supplied two possible lag intervals. Their median outer span was 7.39 semitones. Their median combined admissible width, excluding gaps between intervals, was 5.51 semitones. Frame overlap propagated changes into 304 output frames. Shuffling among eligible frames with the same exact first octet changed the interval pair on 155 of the 236. The ordered render's frame-RMS rank correlation with the reference was −0.014, compared with −0.011 for the noise baseline. [Direct interval validation](../tcx-ltp-pitch/on-air/README.md) · [Per-mode counts, interval endpoints and output hashes](receipt.json)

The renderer starts with the earlier 32-band model trained on Brahms, Fishin and Vibeace. In each eligible frame, a filter adds three decaying echoes to the noise carrier. It averages each echo continuously over the entire union of the two lag intervals and preserves predicted power in each FFT band before overlap-add. The fixed echo weights belong to the renderer. This leaves the unknown transmitted gain, the actual lag and the overlap layout unresolved. The reference enters only after both independent IQ predictions are complete. Its 12-second comparison waveform combines 150 historically text-supported and 450 historically inferred programme frames. [Spectral baseline and reference provenance](../on-air-music-quality/README.md) · [Carrier implementation](carrier.py)

## Held-out known music

Each A1 recording was also held out in turn while the other two trained the spectral model. The median paired reduction was **0.00053 dB** versus noise and **0.00090 dB** versus within-mode shuffling. All three ordered renders exceeded the 75% endpoint of their own erasure calibration. [Secondary protocol](holdout-protocol.md) · [Per-recording results](holdout-result.json)

## Replay

Use the original two IQ WAVs, the three A1 donors, the finite-input Dream build and stock EVS binaries from the preceding benchmark. The broadcast scorer demodulates each original IQ into its own temporary directory, and verifies each fresh projection hash. It recomputes the original noise waveform and every full-history calibration draw before accepting the results. Both scorers keep candidate waveforms in memory. [Inputs and setup](../on-air-music-quality/README.md)

```sh
d=examples/dec01/direct-acoustics/tcx-harmonic-carrier
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/evaluate_carrier.py" --output work/dec01-iq/tcx-carrier-replay.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/holdout.py" --output work/dec01-iq/tcx-carrier-holdout.json
cmp "$d/receipt.json" work/dec01-iq/tcx-carrier-replay.json
cmp "$d/holdout-result.json" work/dec01-iq/tcx-carrier-holdout.json
```
