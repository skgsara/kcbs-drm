# Vowel resonance measurements at broadcast syllable nuclei

**Neither vowel openness nor frontness passed the registered broadcast test.** At 128 time-matched nuclei, the pitch-treated 6140 kHz receiver achieved 0.614 balanced accuracy for relative openness. One of 199 whole-panel rotations tied that score and 20 local permutations equalled or exceeded it. Relative frontness scored 0.463 across 140 nuclei. This test produced no verified broadcast vowel labels. [All scores and temporal controls](result.json) · [Registration](protocol.md)

| Acoustic attribute | Manually labelled Korean, held balanced accuracy | AM upper/lower balanced agreement | Classified / AM consensus nuclei | Selected IQ | Untreated IQ | Rotated pitch | Strongest whole / local false assignment |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Openness, relative F1 | 0.889 | 0.836 | 128 / 187 | 0.614 | 0.597 | 0.587 | 0.614 / 0.684 |
| Frontness, relative F2 | 0.880 | 0.877 | 140 / 199 | 0.463 | 0.447 | 0.454 | 0.638 / 0.594 |

For openness, the IQ estimates agreed with 40 of 86 low-F1 and 32 of 42 high-F1 AM comparisons. For frontness, they agreed with 42 of 81 low-F2 and 24 of 59 high-F2 comparisons. Including reference nuclei with missing receiver measurements gives correct coverage of 38.5% and 33.2%, respectively. False assignments preserved the matched event times and their class counts. On the two earlier 19-second passages, openness scores were 0.625 and 0.596. Frontness scores were 0.587 and 0.390. [Complete measured resonances, receiver](forecasts.npz) · [Independent sidebands](sidebands.npz)

Eight development interviews selected an eighth-order linear-prediction model for both attributes. At each independently detected sonority peak the estimator measures the first two resonances over three 40 ms windows and converts their medians to within-recording percentile ranks. The selected thresholds were the 65th percentile for F1 and 55th for F2. The OpenSLR 113 phone labels validated the physical readings on eight new interviews totaling 32 minutes. For openness, 1,886 labeled vowels yielded sufficient measurements and 71 additional targets lacked usable resonances. For frontness, 1,522 yielded sufficient measurements and 36 lacked them. Median held-speaker balanced accuracies were 0.907 and 0.909, respectively. The combined AM reference required a timed nucleus and mutually agreeing confident spectral classifications in both separately demodulated sidebands. [Model selection](fit.json) · [Sealed source identities](seal.json) · [Native timing evidence](../README.md)

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous/syllable-timing/formants
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/predict_formants.py"
python -B "$study/compare_formants.py"
```
