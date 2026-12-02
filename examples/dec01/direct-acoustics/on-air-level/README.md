# Relative music level from the November 27 IQ

The received TCX20 gain ranges tracked changes in the music level over the 12-second November 27 passage. Among the **527 frames with gain ranges**, predicted relative level had a Spearman rank correlation of **0.704** with the historical stock-decoded frame RMS on each frequency independently. Applying these levels to all eligible frames raised the synthesized waveform's correlation over the whole passage from **−0.011 to 0.488** on 3205 kHz and **0.487** on 6140 kHz. Both passed the predeclared level threshold of 0.40 and beat their shuffled controls by over 0.45. [Protocol](protocol.md) · [Measurements, hashes and calibration](receipt.json)

| Single-IQ input | Unadjusted RMS correlation | Adjusted | Shuffled gain estimates | Unadjusted spectral error | Adjusted | Shuffled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3205 kHz | −0.011 | 0.488 | 0.032 | 11.535 dB | 11.678 dB | 11.762 dB |
| 6140 kHz | −0.011 | 0.487 | 0.030 | 11.535 dB | 11.680 dB | 11.775 dB |

![Frame RMS across the historical passage and the 3205 kHz estimate before and after the gain adjustment](received-level.png)

The plot shows unsmoothed 20 ms RMS values relative to each series' median over the passage. The correlation and spectral error in the table use the rendered and quantized waveforms with their original levels. The two original recordings carried the same transmission. The estimated gains can depend on the extent of contiguous reception outside the excerpt, which differs between the recordings.

Three unrelated music recordings supplied the training targets. A linear model predicts relative frame level from the midpoint and width of each directly received gain pair and their local averages. The procedure retains both possible gain indices. The waveform level changes by up to 12 dB at a frame center, with interpolation between centers. The original spectral predictions and phases are common to all arms. Source code computes both single-IQ waveforms in memory before opening the historical reference. [Receiver and environment setup](../on-air-music-quality/README.md) · [Scorer](evaluate_level.py)

The ordinary IQ receiver now exports the underlying relative TCX levels via `estimated_tcx_music_level.file` in `report.json`. Each CSV row gives the native tick, slot, inclusive run endpoints, and `predicted_relative_level_db`. The model uses fixed coefficients, so inference requires only the IQ recording. It reports a value for TCX slots with all 22 directly observable octets. A one-frame run is necessarily at its own mean. On the two supplied recordings the three-estimator assembly produced 2,700 and four estimates. A separate refit reproduced every exported level on both complete November 27 receptions, across 1,015 and 1,023 frames respectively. [Production implementation](../../../../scripts/tcx_music_level.py) · [Independent refit and export comparison](receiver-validation.json) · [Verification code](receiver-validation.py)

Improved level tracking slightly increased the spectral error on both recordings. The corresponding calibration gives 3.516 dB at 25% and 10.488 dB at 75% random frame loss. The historical reference uses 150 text-supported and 450 previously inferred broadcast frames in this passage. External comparison recordings contributed to the latter. The comparison establishes recoverable loudness variation against that reference. The music-quality target remains open. [Programme provenance](../../../../docs/november-2026.md)

On the full November 19 *Mother's Voice* recording, the same receiver produced 5,838 TCX level estimates in its primary pass. The published 8.4-second comparison WAV could be placed to the sample within the longer historical MP3. Its position in the original IQ remained uncertain after independent timing controls, leaving the level correlation on that programme unverified. [Second programme and timing controls](nov19/README.md) · [Full default and diversity replays](../../../receiver-control/cs8-entry/README.md#complete-november-19-recording)

From the repository root, prepare the three A1 donors, the two original IQ projections and stock EVS codec as in the adjacent broadcast music experiment. Then run

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -B \
  examples/dec01/direct-acoustics/on-air-level/evaluate_level.py work/level-replay.json --plot work/level-replay.png
cmp work/level-replay.json examples/dec01/direct-acoustics/on-air-level/receipt.json
```
