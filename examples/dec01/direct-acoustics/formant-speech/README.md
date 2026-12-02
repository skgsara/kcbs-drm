# Five-millisecond modulation of the received speech estimate

A six-band envelope correction increased whole-recording eSTOI on all eight held-out Seoul IQ recordings and on both fixed November 28 broadcast passages. The median paired increase was **0.00472** over the calibrated receiver and **0.00626** over the same correction shuffled among words with the same exact mode octet. On the real 6140 kHz recording, eSTOI against independently received AM increased by **0.00314** and **0.00169**. These modest increases fell short of the registered playback criteria. [Protocol](protocol.md) · [All scores, source identities and waveform hashes](results.json)

| One-minute authored IQ | Calibrated receiver | Corrected | Shuffled | Corrected RMS vs stock, dB |
|---|---:|---:|---:|---:|
| s05 | 0.25595 | 0.26121 | 0.25525 | +1.21 |
| s10 | 0.30787 | 0.31437 | 0.30557 | −5.07 |
| s15 | 0.32304 | 0.32746 | 0.32063 | −3.22 |
| s20 | 0.34800 | 0.35258 | 0.34723 | −2.30 |
| s25 | 0.29922 | 0.30391 | 0.29750 | −3.63 |
| s30 | 0.31523 | 0.32004 | 0.31302 | −2.68 |
| s35 | 0.29252 | 0.29564 | 0.29072 | −3.26 |
| s40 | 0.34106 | 0.34580 | 0.33968 | −6.42 |

| 6140 kHz passage | Calibrated receiver | Corrected | Shuffled | Corrected, AM shifted by five seconds |
|---|---:|---:|---:|---:|
| 57–76 s | 0.26131 | 0.26445 | 0.25750 | −0.00689 |
| 95–114 s | 0.20726 | 0.20896 | 0.20752 | −0.00951 |

The registered median gain was 0.005 over each comparator, with at least six speakers improving over the calibrated receiver. The ordered correction met the speaker count and shuffle criteria. Its median improvement over the receiver was 0.00028 short. The first AM passage exceeded its 0.002 target and the second was 0.00031 short. All eight candidate recordings avoided additional clipping. Speaker s40 exceeded the ±6 dB level tolerance at −6.42 dB, compared with −5.79 dB before correction. Clipping here counts samples newly outside the rails when processing the receiver's already delivered PCM16. The program clock, source speaker identities and AM offsets were the same as in the earlier comparisons. Both AM clips come from the same original capture. [Earlier source and timing validation](../waveform-speech-objective/band-contributions/README.md)

## What changed in the audio

The calibrated receiver sets its spectral levels every 20 ms. This study adjusts amplitude every 5 ms within six bands from 80 to 4000 Hz, including bands around the first two speech resonances. The features include the prior rendered spectrum, the received EVS mode, subframe pitch gains and correction factors summarized by the public gain codebook, and the count, signed sum and energy of directly observed innovation samples. The method fits acoustic amplitudes without assigning a formant frequency, pitch, missing codec field or word. Analysis and overlap-add retain the phase of the original estimate's complex coefficients. [Envelope and physical features](envelope.py)

The sole inputs for training examples were native projections of the twelve named public Seoul IQs, their calibrated receiver estimates and source-matched stock PCM as training targets. The first 60 seconds of each donor provided 91,292 eligible subframes on 720 seconds of programme clock. At test time the model used only a receiver estimate and CRC-observed octets from the same IQ. All 27 complete output tracks were sealed before scoring against stock or AM. Corrections applied to 8,018 of 14,840 received 20 ms words across the full radio recording. The packaged baseline reproduced all eight earlier whole-recording eSTOI scores and all four fixed or shifted AM scores. A separate augmented-QR solve of the donor ridge system reproduced all fitted coefficients within 2.7 × 10⁻¹⁴. [Fit, inference and scoring](study.py)

Across eligible windows, the RMS error of the local six-band modulation against stock fell on every speaker, by a median **0.325 dB**. The aligned AM errors fell from 5.410 to 5.003 dB and from 5.383 to 4.955 dB. Errors also fell by 0.471 and 0.462 dB after a five-second reference shift, larger reductions than with correct timing. This reduction can arise from suppressing excessive modulation in the prior. The aligned absolute errors were much lower than the shifted errors, and the eSTOI changes above are separate tests of temporal association. Speech intelligibility on this broadcast remains unverified. [Secondary protocol](modulation-protocol.md) · [Per-band measurement](modulation.py) · [Modulation results](modulation.json)

## Reproduction

Use the named donor IQ and receiver archives from the [original Seoul waveform study](../korean-word-rf/waveform/README.md), the [eight authored evaluation fixtures](../waveform-speech-objective/level-calibration/README.md), the November 28 calibrated receiver and its [AM validation reference](../simulcast-validation/README.md). The fitting and scoring steps verify the published hashes. The default working directory is `work/dec02-spectrum/formant-speech/`. Start with an empty output directory; sibling source caches remain available. Per-source WAVs and donor-only weights are generated there. Run from the repository root with its Python environment.

```sh
study=examples/dec01/direct-acoustics/formant-speech
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/test_envelope.py"
python -B "$study/study.py" fit --workers 2
python -B "$study/study.py" seal --workers 2
python -B "$study/study.py" score
python -B "$study/modulation.py"
cmp "$study/results.json" work/dec02-spectrum/formant-speech/results.json
cmp "$study/modulation.json" work/dec02-spectrum/formant-speech/modulation.json
```
