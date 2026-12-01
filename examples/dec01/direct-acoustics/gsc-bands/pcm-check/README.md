# Eight directly signalled GSC excitation bands and the decoded speech spectrum

The relative excitation profile was a poor proxy for the decoded PCM spectrum in the tested noisy-AUDIO frames. Its average within-frame band correlation was negative in all three open speech cohorts. Matching the transmitted excitation to the correct PCM frame improved the correlation by 0.040 to 0.059 over shuffling the excitation within the same recording. The reduction in mean shape error was 0.08 to 0.15 dB. The 6140 kHz recording has no independent PCM comparator here. [Frozen protocol](protocol.md) · [Detailed scores and support](receipt.json)

| Open speech source | Paired frames | Mean band r, aligned / shuffled | Mean shape RMSE in dB, aligned / shuffled | Total observed time | Longest observed run |
| --- | ---: | ---: | ---: | ---: | ---: |
| A1 development | 559 | −0.463 / −0.503 | 7.17 / 7.25 | 11.18 s | 0.26 s |
| RAVDESS training | 196 | −0.367 / −0.418 | 8.04 / 8.15 | 3.96 s | 0.50 s |
| Korean FLEURS training | 2,279 | −0.390 / −0.449 | 8.33 / 8.49 | 45.60 s | 0.62 s |

The A1 result comes entirely from the Korean reading. The three English A1 readings contain zero eligible frames. RAVDESS and FLEURS each contain isolated single-frame observations in recordings that cannot form a within-recording shuffle. The table counts these in observed time and excludes them from paired scores. The receipt gives the support count for each statistic.

In the three-pass 6140 kHz IQ projection, all eight low bands were directly observed for 511 frames in 102 runs. The median run was two frames (40 ms). Its 1.58 s longest run extends from counter 43790530, phase 0, slot 0 through counter 43790531, phase 0, slot 18 (zero-based slots in each data unit). The 101 interior gaps ranged from 20 ms to 33.84 s, with a median of 0.54 s. Across these gaps the target eight-band observation is unavailable.

The stock decoder shapes its excitation in the DCT domain and applies further synthesis and filtering to produce PCM. The check compares dequantized log-amplitude shapes to the aligned PCM's eight-band log spectral shape, after subtracting each frame's own eight-band mean. A directly known excitation shape does not by itself establish the speech spectrum, its absolute level, or an intelligible audio result.

Run from the repository root after preparing the four A1 sources, both open speech manifests and the 6140 kHz projection. All inputs are local; paths can be overridden with the options in `--help`.

```sh
python examples/dec01/direct-acoustics/gsc-bands/pcm-check/check.py work/gsc-pcm-shape.json
cmp work/gsc-pcm-shape.json examples/dec01/direct-acoustics/gsc-bands/pcm-check/receipt.json
```
