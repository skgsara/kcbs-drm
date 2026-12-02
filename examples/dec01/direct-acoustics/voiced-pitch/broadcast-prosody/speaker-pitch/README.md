# Absolute VOICED pitch from nearby received speech

On the two main November 28 speech passages, the speaker-local pitch estimate raised the number of signed-waveform fundamentals within one semitone of the independent AM reference from **41 to 53 of 133** and **67 to 78 of 154**. Matching the local pitch shifts to their native words mattered. Rotating those shifts among VOICED words produced 36 and 57 hits on the same denominators. The KSS reading cohort lost 0.01432 median paired eSTOI, and the second primary broadcast passage lost 0.00062. The candidate missed the registered speech-quality criteria. The receiver continues to use the earlier bounded VOICED smoother. [Registered criteria](protocol.md) · [Held speech, all panels and controls](results.json)

| November 28 interval | Current / local / rotated eSTOI | Current / local / rotated signed pitch hits | Reference-measurable words | Local signed waveform with measurable pitch |
| --- | --- | --- | ---: | ---: |
| 57–76 s | 0.30332 / 0.30667 / 0.30175 | 41 / 53 / 36 | 133 | 93 |
| 95–114 s | 0.25777 / 0.25715 / 0.25539 | 67 / 78 / 57 | 154 | 111 |
| 6–12 s | 0.27031 / 0.27142 / 0.26676 | 30 / 29 / 21 | 51 | 33 |
| 38–51 s | 0.27976 / 0.28214 / 0.27791 | 38 / 55 / 37 | 112 | 84 |
| 54–57 s | 0.31089 / 0.30816 / 0.30760 | 14 / 15 / 14 | 25 | 15 |
| 76–95 s | 0.28873 / 0.29451 / 0.28931 | 61 / 73 / 48 | 151 | 117 |

When the AM sidebands agreed on a measurable fundamental and the signed estimator abstained, the word stayed in the denominator. The first primary passage had 40 such abstentions with the candidate. The second had 43. The estimated pitch schedule itself matched 76/133 and 107/154, up from 63/133 and 92/154. Rendering that pitch into signed audio introduces another source of error. The mean eSTOI gain on the two primary passages was 0.00136 against the registered 0.002. The other four had a duration-weighted gain of 0.00339. [Word-level schedules and signed WAV hashes](seal.json)

| Independent reading cohort | Current / local / rotated median eSTOI | Median paired change | Readings improved | Current / local / rotated signed pitch hits |
| --- | --- | ---: | ---: | --- |
| KSS | 0.47720 / 0.46505 / 0.46592 | −0.01432 | 4/32 | 1,048 / 1,020 / 886 of 2,129 |
| FLEURS Korean | 0.34590 / 0.34630 / 0.34118 | −0.00004 | 12/24 | 1,455 / 1,572 / 1,306 of 3,039 |

## Training and native constraints

The regression trained on four minutes each from 16 recording-2 Seoul speakers. In a leave-one-speaker-out measurement of 40,593 VOICED words, the exact complete-codec late lag was within one semitone on 82.44% versus 79.76% for the current smoother, averaging speakers equally. Mean absolute error fell from 63.28 to 57.91 cents. Independently measured stock PCM pitch improved from 77.01% to 80.48%. The paired speaker-bootstrap 95% intervals for those two accuracy gains were 1.70–3.88 and 2.46–4.57 percentage points. All inputs to the regression came from the carried 22 octets. The complete G.192 lag labels were used only for fitting and scoring. [Speaker-wise cross-validation](selection.json) · [Frozen 2.8 kB model](weights.npz)

The model measures the nearest unambiguous GENERIC lag and nearby VOICED neighborhoods at four native radii out to four seconds. Missing native words break the context. The model adds one offset to all four baseline lags in each supported VOICED word, limited by the intersection of the observed intervals. In the November 28 IQ it shifted 3,006 of 3,086 VOICED words and preserved all 64 GENERIC estimates, all three within-word differences, all 11,690 missing or unsupported pitch positions, and every silent word. The independent production synthesizer given the candidate schedule reproduced the sealed broadcast WAV byte for byte. [Constraint and synthesis audit](audit.json)

## Reproduction

Use the parent study's frozen contextual estimates, Seoul donor archive, KSS/FLEURS single-IQ projections and original November 28 CF32 receiver output. The signed forecasts close before stock speech and independent AM data enter evaluation. The programme waveforms and a per-word schedule with four lag bounds and offsets per VOICED word are under `work/dec02-spectrum/broadcast-prosody/speaker-pitch`. [Source and timing details](../README.md)

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/speaker-pitch
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/train.py"
python -B "$study/forecast_local.py"
python -B "$study/score_local.py"
python -B "$study/audit.py"
```
