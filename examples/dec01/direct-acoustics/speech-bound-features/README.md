# Received speech parameters and spectral-envelope accuracy

Adding both GENERIC pitch alternatives, subframe gain bounds, 16 absolute LSF intervals and exact residual fields reduced speech-band prediction error on seven of eight held-out recordings. The median reduction was **0.621% on the four A1 recordings and 0.209% on the four independent Seoul IQ tests**. On the Korean A1 reading, Hyun, error rose by 0.133%. The registered criterion required at least a 0.5% median reduction on each cohort and a positive reduction on Hyun. The result therefore fell short of the threshold for waveform retraining. [Frozen protocol](protocol.md) · [Results](results.json)

The starting model predicted 32 log-mel magnitudes from the directly received octets. The matched baseline and candidate both learned a linear correction using 315 physical and binary features and 224 neighboring band values from this starting model. Only the candidate received the 95 extra acoustic measurements and availability indicators. Each fold held out one whole A1 recording. Twelve other Seoul speakers supplied training material in every fold. Four further Seoul speakers each supplied 60 seconds of test inputs from separately demodulated authored IQ. The Korean-fold model predicted all four. [Training and input checks](inputs.py) · [Matched fitting code](model.py)

| Test recording | Initial Ridge MSE | Matched baseline MSE | With extra fields MSE | Reduction from matched baseline, 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 1.3788 | 1.4560 | 1.4580 | −0.133% (−0.360 to +0.075) |
| During Music, English | 1.0743 | 0.9236 | 0.9157 | +0.858% (+0.627 to +1.092) |
| With a Flower, English | 0.8499 | 0.6291 | 0.6252 | +0.618% (+0.271 to +0.942) |
| Anticipation, English | 1.1621 | 1.1550 | 1.1477 | +0.624% (+0.379 to +0.871) |
| Seoul s02 | 1.3002 | 0.5455 | 0.5409 | +0.838% (+0.533 to +1.123) |
| Seoul s11 | 1.4533 | 0.8180 | 0.8168 | +0.151% (−0.119 to +0.435) |
| Seoul s27 | 1.3433 | 0.6704 | 0.6694 | +0.155% (−0.255 to +0.552) |
| Seoul s36 | 1.2512 | 0.6546 | 0.6529 | +0.264% (−0.204 to +0.779) |

MSE is the mean squared error in natural-log band magnitude, averaged over all frames and bands. Intervals resample paired, contiguous one-second blocks 10,000 times within each recording. Hyun had the largest adverse transfer. Both correction models made its absolute band predictions worse than the initial Ridge. Centered spectral-shape MSE, which subtracts each frame’s mean log-band error, improved with the extra fields on all eight sources, by 0.269% to 0.972%. Shuffling all extra features within exact received modes also raised error relative to ordered fields. The median ordered advantage was 1.185% on A1 and 1.416% on Seoul. These measurements establish modest time-aligned envelope information. The experiment measured no new waveform eSTOI or broadcast listening quality. [Per-mode errors, shape and timing controls](results.json)

## Marginal contribution by field family

| Family added alone | Columns | Median A1 MSE reduction | Median Seoul MSE reduction |
| --- | ---: | ---: | ---: |
| GENERIC pitch alternatives and exact subframe change | 10 | +0.017% | +0.127% |
| Subframe gain ranges, means and visible-bit counts | 28 | +0.022% | +0.022% |
| Absolute endpoint LSF centers, widths and origins | 35 | +0.340% | +0.110% |
| Exact low-subvector scale, squared norm, leader and signs | 22 | +0.312% | +0.097% |

All 95 columns derive from the same 22 received octets as the original 315. Gain bounds and LSF intervals retain their width. Both pitch alternatives remain present where the projection permits them. The additional numerical features describe nonlinear acoustic functions of those bits and, for some endpoint estimates, the preceding consecutive direct words. On the 2,284-word *During Music* control, 2,008 subframes supplied exact gain pairs and 2,946 supplied partial pairs. The endpoint reader produced all 16 absolute intervals on 992 frames. Extracting the two sides of a reception gap separately reproduced the result from a gapped timeline. [Feature definitions](fields.py) · [Audit and prior stock checks](field-audit.json)

## Reproduction

Use the A1, Seoul, native IQ projections and nested Ridge caches from the previous registered speech study. Run from the repository root with the project's scientific Python environment active. The loader checks the recorded source and model hashes. Each fold writes its full test predictions before the scorer opens the held-out reference bands. The weights and prediction files go to a fresh scratch directory. [Input preparation](../intelligibility-training/README.md) · [Held-out reference generation](labels.py) · [Scoring](score.py)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
d=examples/dec01/direct-acoustics/speech-bound-features
w=$(mktemp -d)
python -B "$d/fields.py" "$w/field-audit.json"
cmp "$d/field-audit.json" "$w/field-audit.json"
for f in 0 1 2 3; do
    python -B "$d/model.py" "$w" --fold "$f"
done
python -B "$d/score.py" "$w" "$w/results.json"
cmp "$d/results.json" "$w/results.json"
```

A fresh replay reproduced the full scoring receipt and every input-derived field cache, fitted weight matrix, fit receipt and source prediction byte for byte (37 files in total).
