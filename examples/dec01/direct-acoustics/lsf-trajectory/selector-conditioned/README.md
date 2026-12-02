# Speech-filter motion from observed EVS selector bits

Matching the observed EVS selector bits to acoustic endpoint motion on other speakers carried measurable information. The first experiment beat displaced selectors on eight of eight unseen Korean speakers, but beat the existing ordered estimator on only two. A second experiment removed the motion shared with unconditioned donors and improved all four further speakers. Pooled error fell from 152.54 to 152.30 Hz, a 0.157% decrease against the registered 3% threshold. [First experiment](results.json) · [Second experiment](contrast-results.json)

| Comparison | Held speakers | Eligible 20 ms words | Pooled 16-coordinate endpoint RMSE |
| --- | ---: | ---: | ---: |
| Ordered model | 8 | 14,462 | 147.26 Hz |
| Matched donor motion | 8 | 14,462 | 147.56 Hz |
| Same motion using predictor layout alone | 8 | 14,462 | 147.91 Hz |
| Same motion with displaced selectors | 8 | 14,462 | 149.38 Hz |
| Ordered model | 4 additional | 6,494 | 152.54 Hz |
| Matched donor motion minus layout-only motion | 4 additional | 6,494 | 152.30 Hz |
| Same contrast with displaced selectors | 4 additional | 6,494 | 152.84 Hz |

The stock decoder adds a dequantized residual to its predictor, sorts the resulting 16 line spectral frequencies, and enforces 70 Hz spacing. GENERIC uses a mode mean plus one third of the preceding moving-average memory. VOICED safety-net uses the mode mean. VOICED autoregression also uses the prior endpoint displacement with a public coefficient for each coordinate. The prior project estimated trajectories with a regression for adjacent changes. Here its preceding endpoint and current independent estimate determine which donor movements to compare. [Previous trajectory model and stock decoder equations](../README.md) · [Coarse and lattice codebook layout](../../lsf-codebook-intervals/README.md)

Sixteen donor voices supplied 28,739 pairs of contiguous authored speech frames. Matching required the same current layout, the available leading regular-stage prefix (two GENERIC bits or one VOICED bit), and the two highest lattice-ordinal bits under the stock limb order. The 12 nearest qualifying donor pairs were selected by acoustic distance. Their mean displacement updated 13,077 of the 14,462 first-test endpoints. Candidates retained stock minimum spacing and available absolute intervals. The estimates describe acoustic endpoints. Many full codewords remain compatible with each prefix. [Frozen selection and controls](protocol.md) · [Forecast and scoring](fit.py)

The follow-up subtracted the movement estimated from neighbours of the same layout without its selector bits. Four internal training voices supplied a single least-squares weight of 0.1931. All 16 training voices then supplied the donor library for four further, disjoint IQ transmissions. Low-eight-coordinate error fell from 163.716 to 163.296 Hz. Held s02, s11, s27 and s36 gained 0.098, 0.431, 0.375 and 0.027 Hz respectively on the full endpoint. The prediction hashes were written before the four evaluation endpoint files became available and reproduced on the scoring run. [Follow-up registration](contrast-protocol.md) · [Per-speaker errors and hashes](contrast-results.json)

Independent and instrumented stock decoders produced identical PCM in all 28 one-minute encodings. On 960 held receiver words, randomizing all 10,560 unavailable octets changed 10,515 values and preserved the complete physical input features, selector classes, ranges and anchors. An authored synthetic test recovered four known displacement directions and distinguished the control that used only layout. [Stock PCM checks](trace-checks.json) · [Unavailable-octet control](invariance.json)

## Sensitivity of the November 28 station waveform

A separate descriptive check applied the four-speaker-tested correction to the released IQ-only station waveform. Both already timed passages improved relative to their signed baseline on full-channel and lower-sideband AM. The gains ranged from **0.00009 to 0.00103 eSTOI**. The matched correction exceeded its displaced control on three of the four readings. All measurements remained below 0.60. Each pair of reference definitions describes the same broadcast interval. [Sensitivity registration](broadcast-sensitivity.md) · [Signed forecasts](broadcast-forecasts.json) · [Scores and reference hashes](broadcast-scores.json)

| AM reference | DRM interval | Released baseline | Matched endpoint motion | Displaced selectors |
| --- | ---: | ---: | ---: | ---: |
| Full | 57–76 s | 0.30673 | 0.30683 | 0.30683 |
| Full | 95–114 s | 0.26918 | 0.27000 | 0.26887 |
| Lower sideband | 57–76 s | 0.30980 | 0.31017 | 0.30979 |
| Lower sideband | 95–114 s | 0.27288 | 0.27391 | 0.27254 |

The six 19-second signed forecasts were sealed before opening the AM references. Over 608,000 samples per excerpt, 347,951 and 324,075 samples respectively changed under the matched estimate, with zero new rail samples. The original filter-ratio taper preserved the released waveform's zero samples.

## Replay

Run from the repository root with the existing EVS stock source, Seoul speaker-diversity inputs, four original Seoul IQ projections, and November 28 station study. The trace step compares each full minute of stock PCM. The waveform forecast stage uses the IQ-only station output and the signed native projection. The last stage opens the two independent AM definitions.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/open-speech/python
study=examples/dec01/direct-acoustics/lsf-trajectory/selector-conditioned
python -B "$study/trace.py"
python -B "$study/verify.py"
python -B "$study/fit.py"
python -B "$study/contrast.py"
python -B "$study/broadcast.py" forecast
python -B "$study/broadcast.py" score
```
