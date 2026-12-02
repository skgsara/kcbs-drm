# Received endpoint categories and the 19 speech bands below 4 kHz

Combining the received midpoint and lattice categories produced **no measurable improvement over an additive lookup** on the eight held-out speech recordings. In each fold, predictions from the nonlinear tables had a negative dot product with the remaining spectral errors of unseen validation speakers. The preregistered donor-only fit therefore assigned those tables zero weight. The additive terms retained weights between 0.631 and 0.662. [Registered comparison](protocol.md) · [Validation and table coverage](training.json)

The additive correction reduced mean squared log-band error on all eight sources, by a median **0.318% on A1** and **0.442% on Seoul**. On the complete waveforms, median paired eSTOI gain over the stronger starting model was **0.00088 on A1** and **0.00018 on Seoul**. The Korean Hyun reading moved from 0.30260 to 0.30251. Each conditional 95% interval for the mean paired five-second difference included zero. The engineering threshold required +0.005 on Hyun and on each cohort median, plus a separate gain over the additive control. [Low-band errors](envelopes.json) · [PCM16 waveform results](waveforms.json)

| Held-out recording | Strong baseline eSTOI | Additive / joint eSTOI | Shuffled fields eSTOI | Low-band MSE reduction from baseline |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.30260 | 0.30251 | 0.30193 | 0.105% |
| During Music, English | 0.35513 | 0.35587 | 0.35383 | 0.365% |
| With a Flower, English | 0.35087 | 0.35188 | 0.34884 | 0.325% |
| Anticipation, English | 0.36802 | 0.36939 | 0.36659 | 0.312% |
| Seoul s02 | 0.19844 | 0.19766 | 0.19825 | 0.188% |
| Seoul s11 | 0.19093 | 0.19168 | 0.19027 | 0.352% |
| Seoul s27 | 0.27533 | 0.27748 | 0.27589 | 0.735% |
| Seoul s36 | 0.30562 | 0.30524 | 0.30482 | 0.531% |

The shuffle moved entire six-field observations within the exact same received mode and applied their corrections to each original frame’s baseline. Ordered corrections outscored this control by a median paired 0.00242 eSTOI on A1 and 0.00091 on Seoul. The A1 and Seoul median eSTOI values with the lookup were 0.35388 and 0.23757. All eight corrected waveforms preserved the complete source timeline and passed the original RMS and clipping guards. The Korean and A1 median scores remain below 0.60. [Per-source duration, amplitude, clipping and uncertainty](waveforms.json)

## Source isolation and table support

Each of twelve Korean training speakers supplied 160 seconds of material from 1:00 to 3:40 of their original recording. That interval is outside both excerpts used by the earlier neural correction, 0:00–0:48 and 4:00–8:00. The frozen model computed all spectra with the original contiguous receiver context before the middle excerpt was selected. Test recordings and test speakers stayed outside their fold’s Ridge, neural and lookup training. An independent stock decode checked all **3,072,000** donor target-band values. The scored inputs were the four A1 speech readings and the first minute of four independently demodulated authored Seoul IQ recordings. [Source and model preparation](donors.py) · [Starting speech model](../speech-donor-duration/README.md)

For each accepted GENERIC or VOICED frame, the lookup used six disjoint categorical fields from directly received octets. They describe the midpoint interpolation index, the leading lattice prefix and four smaller portions of the lattice. The additive model fit six separate tables conditional on the exact mode octet. The nonlinear increment fit the 15 pairs followed by the complete six-field tuple. A cell needed observations from at least two distinct donors. Four-way donor validation withheld three speakers at a time to estimate separate scale factors for the additive and interaction corrections. Correction was limited to the 19 coefficients centered below 4 kHz. The high 13 bands and the original pulse carrier were identical across arms. [Bit positions and audit](field-audit.json) · [Table fitting](tables.py) · [Earlier endpoint-to-LPC lookup](../endpoint-acoustics/README.md)

There were 66,036 eligible frames among the 96,000 training frames. They yielded 65,979 different complete keys across the exact modes. Only 52 complete keys met the two-speaker support rule, covering 104 training rows and **zero rows in all eight tests**. Pair tables had better coverage. The midpoint-by-prefix pair alone had 11,058 supported cells and matched 3,449 of the 4,751 eligible Hyun rows. Every one of the 66,036 held-out donor validation rows matched at least one pair and received a nonzero unshrunk prediction. All 15 pairs had support on 28,225 rows. Even with that coverage, the joint prediction failed to improve errors on the validation speakers. This result applies to these fields, training speakers and lookup estimator. [Coverage for every pair and source](training.json)

## Reproduction

Use the earlier speech donor-duration inputs, all four frozen model folds, the original first four minutes from each Seoul donor, and the four published Seoul IQ projections. Two training runs reproduced all four weights, four fit receipts and eight four-arm prediction archives byte for byte. The waveform scorer verifies every held-out prediction archive before it opens test PCM and checks each baseline PCM16 waveform against the previous result. Rescoring the second set of fitted models reproduced both the full waveform and spectral receipts byte for byte. [Fit and frozen predictions](train.py) · [Waveform scorer](waveforms.py)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
d=examples/dec01/direct-acoustics/low-band-categorical
w=$(mktemp -d)
python -B "$d/fields.py" "$w/field-audit.json"
cmp "$d/field-audit.json" "$w/field-audit.json"
python -B "$d/donors.py" --output "$w/donors"
for fold in 0 1 2 3; do
    python -B "$d/train.py" "$w" --fold "$fold"
done
python -B "$d/envelopes.py" "$w" "$w/envelopes.json"
python -B "$d/waveforms.py" "$w" "$w/waveforms.json"
cmp "$d/envelopes.json" "$w/envelopes.json"
cmp "$d/waveforms.json" "$w/waveforms.json"
```
