# Music waveform correction on the 10 ms sampling grid

The corrected single-IQ waveform lowered the historical *My Happy Country* spectral error from **9.101 to 8.928 dB**. Its equivalent stock frame loss fell from **66.94% to 65.93%**. On a fresh run, the receiver consumed all 360,000 complex samples from the November 27 3205 kHz IQ and produced 26.40 seconds of music. All 844,800 signed output samples matched the sealed forecast. The listening excerpt contains the twelve seconds used for the historical comparison. [Listen to the corrected IQ excerpt](my-happy-country-iq-12s.flac) · [Previous signed excerpt](../bass/3205-augmented-bass.wav) · [Native replay and hashes](verification.json)

| Fixed comparison | Earlier 119-artist bass waveform | Corrected waveform | Renderer control | Correction shifted by 2 s |
| --- | ---: | ---: | ---: | ---: |
| November 27, 12 s historical KCBS EVS | 9.101 | **8.928** | 9.116 | 9.034 |
| November 27, same 12 s against independent CD | 10.703 | **10.518** | 10.992 | 10.619 |
| November 27, next 12 s against CD | 15.749 | **15.657** | 16.078 | 15.721 |
| November 19, 6 s *Longing Is My Happiness* against public master | 9.537 | **9.373** | 9.856 | 9.476 |
| November 19, 110 s *Mother’s Voice* against public master, including RF silence | 16.833 | **16.614** | 17.161 | 16.746 |
| Same solo performance, 101.08 s of received slots | 12.099 | **11.861** | 12.456 | 12.004 |

Scores are mean 50–7950 Hz log-spectral error in dB, with lower values indicating closer agreement. All four arms used the same native coordinates, archive clock, reference gain and RF mask. The two independently received November 27 frequencies agreed bit for bit on the selected 1,320-word timeline. Resampling paired one-second blocks gave a 95% interval of **0.140–0.207 dB** for the historical gain. The corresponding intervals were 0.128–0.242 dB on the first CD passage and −0.003 to +0.180 dB on the second. The half-hop correction improved 13 of 16 held-out FMA artists, with a median gain of **0.164 dB** and an artist-resampled interval of 0.023–0.361 dB. All 16 scored better than their own displaced correction. These were the existing held-out artists used in earlier experiments. [Selection and gates](score-protocol.md) · [Every signed-waveform score, confidence interval and control](waveform-scores.json)

The two supplementary historical intervals each improved. Their pooled 96 words scored **10.049 dB**, down from 10.104 dB, against their own 3.632 dB target. Of these words, 23 had text support and 73 were inferred in the historical reference. [Both additional spans and controls](additional-spans.json)

We reran the earlier standard Chromaprint catalogue searches on all three complete revised listening WAVs, preserving their original query windows and RF gaps. The 40-second duet still identified *Longing Is My Happiness* at 3.962 seconds. The 110-second solo and its two separate halves still identified *Mother's Voice* at their expected clocks. Both full primary matches beat all 99 block-order controls. The adjacent 15-second solo query missed its clock by 1.802 seconds. The 26.4-second November 27 query returned track 17, with 32 placements beating the expected track and time. Its two 12-second subqueries also missed. All eight telephone-band positive controls passed. [Frozen corrected queries](fingerprint-queries.json) · [Catalogue results and independent direct-bit recounts](fingerprint-results.json)

### Stock erasure quality

The roadmap requires 3.516 dB on the 12-second historical reference, the measured distance at 25% frame erasure. In the independently archived comparisons, the scores below use an intact stock EVS encode of each master and the matching loss curve. Full-waveform agreement, coding and mastering can differ between a public release and the transmission. [Matched curves, thresholds and all arms](erasure.json) · [Historical calibration](../../../on-air-music-quality/receipt.json)

| Fixed intact-stock target | Earlier error | Corrected error | Local 25% threshold | Equivalent loss, earlier → corrected |
| --- | ---: | ---: | ---: | ---: |
| November 27 CD, first 12 s | 10.776 | 10.552 | 3.713 | 76.32% → 75.98% |
| Same CD, next 12 s | 16.727 | 16.614 | 4.410 | 87.77% → 87.53% |
| November 19 duet, 6 s | 10.501 | 10.324 | 3.757 | 75.47% → 75.26% |
| November 19 solo, full 110 s chronology | 17.024 | 16.802 | 3.953 | 86.21% → 85.83% |
| November 19 solo, received words only | 12.459 | 12.218 | 3.944 | 78.46% → 78.05% |

### How the correction works

The previous 119-artist renderer first estimates a spectrum from the 22 carried octets of each EVS word, reconstructs phase, and synthesizes bass from the received repeat-rate fields. We trained the correction on the **actual signed output of that complete renderer**. It learns the discrepancy with a stock decode at the beginning of each word and again 10 ms later. The two grids contributed 83,812 and 83,876 active training windows from 112 unrelated artists. One regularized linear fit per grid predicts coarse spectral errors from nearby received fields, signed spectra and the previous regression's estimates. A separate per-frequency linear filter estimates how much fine spectral variation survives synthesis. The renderer control retains those per-frequency adjustments and the unconditional mean coarse shift. [Registered design](protocol.md) · [Input identities and clocks](training.json)

The eight development artists selected full correction strength, with a median improvement of 0.496 dB before the final fit. The stored 137 KiB of weights carry numeric coefficients. The receiver starts from its own signed phase, updates the magnitudes on overlapping Hann windows and performs three phase-consistency iterations. A 450 Hz high-pass on the added difference protects the established bass. The production implementation uses bounded spectral blocks, carries their required context, and resets at real RF gaps. Its only radio input is the IQ recording. The comparison recordings enter the offline scorer. [Fit and fixed strength](fit.json) · [Forecasts made before scoring](forecasts.json) · [Production renderer](half_hop_runtime.py)

### Reproduce

Use the parent study’s registered FMA stock streams and held-out native inputs for training and scoring. The dedicated music receiver needs the fixed receiver assets, scientific Python dependencies and the same finite-input Dream setup as the main receiver. Its output directory must be fresh.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop
python -B "$study/receive.py" recording.wav work/half-hop-listening --reacquire
```

For the full study, use the original November 27 3205 kHz IQ. Prepare the parent FMA registry, directly received words and offline reference assets before running the following commands in a fresh study workspace. The field verification uses the named `bounded-3205` directory.

```sh
work=work/dec02-spectrum/music-artist-diversity/half-hop
python -B "$study/prepare.py"
python -B "$study/fit.py"
python -B "$study/forecast.py"
python -B "$study/evaluate.py" score
python -B "$study/erasure.py"
python -B "$study/test_runtime.py"
python -B "$study/receive.py" work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav "$work/bounded-3205"
python -B "$study/verify.py"
```
