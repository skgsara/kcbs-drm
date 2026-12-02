# Paired spectral changes through the EVS encoder

A receiver could distinguish which of two versions of the same one-second speech segment had a +3 dB boost versus a −3 dB cut. On previously unseen speakers, accuracy was **91.7% for 500–1,500 Hz** and **92.1% for 1,500–4,000 Hz**. Training with the changed encodings gave a smaller improvement on unmodified speech. Against an otherwise identical model trained on the original donor speech, the augmentation reduced median spectral error by **0.636% on A1** and **0.460% on Seoul**. It increased error on Korean A1 Hyun by **0.626%**. The augmentation did not meet its registered threshold for waveform testing. [Protocol](protocol.md) · [Transfer scores](results.json)

## What the received octets distinguish

The stock EVS encoder and decoder reproduced the complete, published 240-second stream and reference waveform for each of twelve Seoul training speakers. We then encoded four variants of each unchanged recording with the same initial codec history, giving 62 matched, one-second windows per speaker and spectral region. Each evaluation speaker was excluded from fitting the direction classifier. The intervals below resample speakers. [Preparation](prepare.py) · [Direction classifier](direction.py) · [Direction results](direction-result.json)

| Region changed | All 22 octets, accuracy (95% interval) | Mode octet only | Other 21 octets |
|---|---:|---:|---:|
| 500–1,500 Hz | 682/744, 91.67% (90.59–92.74%) | 91.80% | 67.61% |
| 1,500–4,000 Hz | 685/744, 92.07% (89.38–94.76%) | 81.59% | 83.47% |

The mode octet alone carried most of the directional evidence at 500–1,500 Hz. At 1,500–4,000 Hz the full projection exceeded both the mode-only and other-octet classifiers. Across donors, the measured mean stock-decoded spectral change was +2.91/−2.85 dB in the lower region and +3.12/−3.05 dB in the upper region. The upper-region boost and cut also shifted the lower region by +0.50/−0.46 dB. An independent implementation reproduced every one of the 4,464 pair decisions and all six confidence intervals. [Verification](checks.json)

## Transfer to unmodified speech

The receiver estimated fourteen log-magnitude bands spanning both changed regions. The two corrections had the same parameter count, regularization and total weight per donor time. One used the twelve unchanged recordings. The other put half of that weight on the unchanged recording and divided the rest among its four altered encodings. Each used the previous duration model's source-disjoint initial spectra and only the current word's 22 received octets as additional observations. All eight test spectra were frozen before the scorer opened the stock reference labels. The Seoul test words came from four independently received, authored IQ recordings. [Estimator](transfer.py) · [Held-out scorer](score.py)

| Held-out source | Augmented error reduction vs previous model | Augmented error reduction vs clean-only correction |
|---|---:|---:|
| Korean Hyun | 6.024% | −0.626% |
| During Music | 8.506% | 0.540% |
| With a Flower | 7.715% | 0.731% |
| Anticipation | 2.914% | 1.032% |
| Seoul s02 | 15.848% | 0.517% |
| Seoul s11 | 13.382% | 0.546% |
| Seoul s27 | 12.880% | 0.402% |
| Seoul s36 | 13.543% | 0.038% |

The paired 95% block interval for Hyun's change against the clean-only correction was −0.817% to −0.421%. Both methods lowered spectral error versus the previous duration model on all eight sources. The protocol required the augmentation to improve on its clean-only control for Hyun and by a median of at least 0.5% in each cohort. The Seoul median and Hyun missed those conditions. These are known-source spectral measurements. Broadcast audio and open-word intelligibility remain unverified by this experiment. [Detailed scores](results.json)

## Reproduction

Run from the repository root with the previous twelve [Seoul stock streams](../seoul-temporal/README.md), the registered [duration models](../speech-donor-duration/README.md), and the [unchanged donor projections](../low-band-categorical/donors.py) available under `work/`. Use a single CPU thread per numerical process. `prepare.py` checks the complete unchanged stock replay before generating the variants.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
study=examples/dec01/direct-acoustics/paired-spectral-encoding
run=work/dec02-spectrum/paired-spectral-encoding
python -B "$study/prepare.py" baseline
python -B "$study/prepare.py" variants
python -B "$study/direction.py" --output "$run/direction.json" --compact "$run/direction-compact.json"
python -B "$study/transfer.py"
python -B "$study/score.py" "$run" "$run/transfer-results.json" --compact "$run/transfer-compact.json"
```

The four repeated fits produced byte-identical parameters, fit receipts and eight held-out prediction archives. The scorer also checked all 18 unchanged band columns and the previous model’s whole-spectrum error against the earlier receipt. [Input and replay hashes](checks.json)
