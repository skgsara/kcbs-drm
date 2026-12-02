# Music spectral detail and phase on the November 27 programme

The fixed 12-second passage from *My Happy Country* has 600 directly received programme frames in each of the November 27 3205 and 6140 kHz IQs. The earlier waveform estimator scored 11.094 dB low-band log spectral distance. The 25% extra-erasure benchmark is 3.516 dB. Lower is better. The 12-second historical reference includes 150 text-supported and 450 inferred frames, and external recordings contributed to its reconstruction. All receiver predictions use just one frequency’s IQ. The historical waveform supplies an offline spectral comparison. [Original measurement and provenance](../music-waveform-training/README.md)

## Received-waveform results

Both independent IQ receptions gave **10.041 dB** using the coarse spectrum and the new phase-consistency renderer, compared with **11.094 dB** previously. This falls below the 75% extra-erasure benchmark of 10.488 dB, at an interpolated equivalent erasure of **72.40%**. It remains above the 25% target of 3.516 dB. The estimated passage was 0.88 dB louder than the historical reference and had zero clipped samples. The 10 ms shifted-grid score improved from 11.009 to 9.719 dB, and centered 40 ms shape distance improved from 11.051 to 10.898 dB. [Receiver comparisons and uncertainties](result.json)

| Source | Earlier waveform | New coarse renderer | New renderer with estimated detail | Shuffled detail | 25% erasure benchmark |
| --- | ---: | ---: | ---: | ---: | ---: |
| Brahms | 11.867 | 10.877 | 11.018 | 11.025 | 3.616 |
| Fishin | 12.360 | 11.408 | 11.574 | 11.585 | 3.738 |
| Vibeace | 15.588 | 14.725 | 14.918 | 14.915 | 4.248 |
| November 27, 3205 kHz | 11.094 | 10.041 | 10.224 | 10.240 | 3.516 |
| November 27, 6140 kHz | 11.094 | 10.041 | 10.224 | 10.240 | 3.516 |

The proposed fine-spectrum prediction reduced the original RF distance by 0.871 dB (paired one-second bootstrap interval 0.824–0.919 dB), but **increased** error by 0.182 dB relative to the same renderer with coarse spectra alone. Each public holdout showed the same ordering. The fine prediction beat the primary within-mode shuffle by 0.016 dB, with an interval from −0.009 to +0.047 dB. The simpler coarse renderer produced the best result on all four distinct sources. Vibeace still had a large level error of −17.01 dB. [Fitted model and waveform hashes](estimator-manifest.json) · [Independent reproduction](estimator-replay.json)

## How much each missing quantity costs

Replacing just one of the predicted quantities with target truth moved the score to 9.208 dB for exact coarse spectral level and shape, 9.513 dB for exact detail within the bands, or 9.493 dB for exact phase. The three quantities interact. Supplying exact spectral magnitudes at every bin while retaining the receiver’s original noise phase reached 7.392 dB. Supplying exact phase and exact 32-band envelopes reached 6.540 dB. Supplying true phase and within-band detail while estimating the 32-band envelope reached 6.807 dB. All three together reproduced every signed PCM sample of the twelve-second reference. The two frequencies gave identical results. [Factorial experiment](oracle.json) · [Oracle protocol](oracle-protocol.md)

Across all six orders of replacement, the mean marginal reductions were 3.74 dB for the coarse envelope, 3.46 dB for within-band detail and 3.89 dB for phase. Even with true phase and 126 known subband energies the RF result was 4.149 dB. The public controls showed larger variation. On Vibeace, true 32-band energies alone reduced the original error from 15.588 to 8.604 dB, and 126 true subbands with true phase reached its own 25% reference. These oracle substitutions are measurements on known material and require unavailable acoustic truth at inference.

## Estimating fine detail from received fields

A source-disjoint estimator predicts the log-magnitude residual at 159 frequencies from 50 through 7,950 Hz. During training it removes the fitted smooth mel-spectrum component from each true 20 ms donor spectrum. Inputs include received octet categories, cross-fitted coarse-band context and harmonic templates derived from the directly observed TCX delay bounds. At inference the estimated correction is bounded to ±log(2). A 20 ms Hann transform with 10 ms overlap and twelve Griffin–Lim iterations reconstructs the waveform. The coarse-only and timing-shuffled controls use the same transform, phase initialization and iteration count. Each held-out public clip stays out of both predictor stages. All three donors train the models used on the two independent RF receptions. [Estimator protocol](estimator-protocol.md) · [Scoring protocol](scoring-protocol.md)

The scorer checks all five prediction archives and reproduces the original signed waveform hashes before opening the historical reference. The primary score retains the existing 20 ms grid and reference activity mask. Two additional views score the uncentered 20 ms spectrum on a grid offset by 10 ms and the centered spectral shape at 40 ms. The conditional intervals resample one-second time blocks within each source.

## Reproduction

The commands use the registered previous three music donors, original IQs and frozen receiver inputs from the parent benchmark. Use a fresh output path for the estimator or scorer when repeating an existing run.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
study=examples/dec01/direct-acoustics/music-error-budget
work=work/dec02-spectrum/music-error-budget
python -B "$study/estimator.py" --output "$work/repeat-estimator"
python -B "$study/score_waveforms.py" --estimator "$work/repeat-estimator" --output "$work/repeat-estimator-score.json"
python -B "$study/oracle.py" "$work/repeat-oracle.json"
```
