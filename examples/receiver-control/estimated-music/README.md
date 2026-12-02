# Estimate programme music from one captured IQ

```sh
python scripts/receive_drm_iq.py capture.wav work/listen-music --estimate-music
```

Play `work/listen-music/estimated-music/estimate-001.wav`. The input is one stereo IQ recording. Finite-input Dream, NumPy, SciPy, SoundFile and threadpoolctl must be available in the receiver environment. The bundled 1.65 MB model contains the frozen open-donor coefficients. For raw signed CS8, specify its complex-pair sample rate, for example `--sample-rate 912000`. Add `--reacquire` to combine overlapping receiver passes from the same IQ. Add `--waveform-speech` to render a separate speech estimate in the same invocation. [Model provenance](../../../models/kcbs-music-estimator-v1.json)

On the fixed 12 seconds of November 27 music the packaged estimator scored **10.041 dB** low-band log spectral distance, against the earlier waveform estimator’s 11.094 dB. The 25% extra-erasure target is 3.516 dB and 75% is 10.488 dB. Its interpolated equivalent erasure is **72.40%**. The separate 3205 and 6140 kHz files gave byte-identical estimates across all 600 scored frames. The published historical reconstruction supplied only the score and contained 150 text-supported and 450 historically inferred frames. [Scoring method and evidence](../../dec01/direct-acoustics/music-error-budget/README.md)

## Coverage

| Source | Estimated words | Estimated seconds | Preserved silence, seconds |
| --- | ---: | ---: | ---: |
| Supplied 3205 kHz | 8,087 | 161.74 | 35.06 |
| Supplied 6140 kHz | 9,437 | 188.74 | 124.86 |
| November 19 CS8 | 14,794 | 295.88 | 29.72 |
| November 27, 3205 kHz | 1,320 | 26.40 | 0 |
| November 27, 6140 kHz | 1,340 | 26.80 | 0 |
| November 28, 6140 kHz | 14,840 | 296.80 | 0 |

All six runs consumed their complete IQ inputs. The two supplied files covered 80.91% and 59.63% of original capture time. Every missing sample inside a playback file was zero, and no candidate PCM sample reached an integer rail. The simultaneous November 28 run reproduced both the original speech-only WAV and the music-only WAV exactly. [Full receiver and gap checks](replays.json)

These durations count words with all 22 received octets. The music estimator processes every such word on the native timeline. Coverage alone does not identify musical content or establish its listening quality. The WAV is mono, signed-16-bit PCM at 32 kHz. A missing word inside a file occupies 640 samples of silence. Large discontinuities or 30-minute file limits start a new WAV. The receiver report records the first tick, first native slot, exact received word ranges, silence, PCM rail samples and WAV digest.

An experimental seven-donor profile is available through `--refine-music`. Its fixed November 27 spectral distance was 9.624 dB. [Playback, source-disjoint tests and limits](refinement/README.md)

## DSP and verification

The estimator first predicts 32 coarse spectral bands using a model fitted to Brahms, Fishin and Vibeace. Phase initialization uses the absolute native word coordinate. A 20 ms Hann analysis, 10 ms hop and twelve Griffin–Lim consistency iterations reconstruct the waveform. The selected model uses the coarse spectrum. The additional fine-detail predictor evaluated in the music study gave higher error. [Study](../../dec01/direct-acoustics/music-error-budget/result.json)

The DSP works in 512-word blocks with 20 genuine context words per side and resets at discontinuities in reception. The WAV writer can split files independently of the estimation blocks. Tests with 73-, 256- and 512-word blocks reproduced all samples from both full November 27 runs. A cut on a 30-minute file boundary and a separate singleton and unused-column test reproduced the expected PCM. [Partition and phase checks](../../dec01/direct-acoustics/music-error-budget/portable-receiver.json)

The clean-stage November 27 receiver used one 3205 kHz IQ, the production manifests, bundled model and finite-input Dream. Its complete waveform and all 600 scored native words matched the benchmark hashes. The stage excluded research data and the programme reference. [Clean staged replay](standalone.json) · [Runtime files and hashes](runtime-files.json)

The complete IQ replays and an optional simultaneous speech run can be repeated from the repository root with the registered original captures.

```sh
study=examples/receiver-control/estimated-music
for case in nov27-3205 nov27-6140 3205 6140 nov19 nov28 nov28-both; do
    python -B "$study/replay.py" "$case" --root work/music-reproduction
done
python -B "$study/verify.py" work/music-reproduction/results.json --root work/music-reproduction
```
