# Six additional seconds of fixed-clock DRM and AM correspondence

The packaged 6140 kHz `waveform-speech` output scored **0.226 eSTOI** against a separately received 6100 kHz AM reference over DRM seconds **6–12**. A five-second circular shift of that reference scored **0.001**. Signed excitation pulses from the DRM transmission confirmed the same fixed timing, with both family-adjusted permutation probabilities **0.0005**. This adds six target seconds outside the earlier coarse timing fit and positive windows. The result establishes timing on this recording. It gives no verified words or listening-intelligibility measurement. [Registered test](protocol.md) · [Every window and score](results.json)

| DRM seconds | Fixed pulse score | Strongest wrong delay | Adjusted p, word / sign | Packaged eSTOI, fixed / shifted | Use |
|---|---:|---:|---:|---:|---|
| 6–12 | 0.0316 | 0.0223 | 0.0005 / 0.0005 | **0.226 / 0.001** | Six additional seconds |
| 12–19 | 0.0238 | 0.0245 | 0.0005 / 0.0055 | — | Wrong delay stronger |
| 19–38 | 0.0149 | 0.0137 | 0.0005 / 0.0325 | — | Polarity test failed |
| 38–51 | 0.0355 | 0.0165 | 0.0005 / 0.0005 | 0.239 / 0.041 | Inside earlier coarse fit |
| 51–54 | — | — | — | — | First quarter had seven nonempty pulse words, below ten |
| 54–57 | 0.0558 | 0.0324 | 0.0005 / 0.0005 | 0.265 / 0.086 | Inside earlier passing 54–66 glottal interval |
| 57–76 | 0.0648 | 0.0121 | 0.0005 / 0.0005 | **0.270 / 0.001** | Known positive control |
| 76–95 | 0.0567 | 0.0137 | 0.0005 / 0.0005 | 0.241 / −0.026 | Previously timing-confirmed |
| 95–114 | 0.0419 | 0.0134 | 0.0005 / 0.0005 | **0.214 / −0.012** | Known positive control |

All four registered later negative intervals passed RF and pulse eligibility and failed the timing test. Each had a stronger wrong delay. Their adjusted probabilities were at least 0.9695 for each permutation test. None of the ten intervals from 114 through 296.8 s confirmed timing. Across the entire grid, 17 of 19 passed RF quality, and 15 also had sufficient pulse observations. Both null tests used all 15 eligible intervals to control multiple comparisons. [All 19 intervals](results.json)

## How the two recordings were compared

The AM reference receiver read only 6100 kHz IQ. It locked to the AM carrier, separated the upper and lower sidebands, and weighted them each second from the measured 3900–4800 Hz guard-band power. The median upper weight was 0.505. The middle half ranged from 0.261 to 0.707. The receiver froze its audio and RF quality checks before the scorer opened the independent 6140 pulse words and the packaged waveform. The comparison used the published AM-minus-DRM offset of −5.28546875 s throughout. At 6–12 s all four frequency bands met the cross-sideband correlation threshold and each quarter contained 45–66 observed pulse words. The two nulls shuffled whole words and pulse polarity separately within each exact mode and quarter. [RF parameters and weights](rf.json) · [Receiver](receive_am.py) · [Scorer](score.py)

Earlier work used an envelope AM reference and marked a broader 6–19 s interval as failing its RF quality gate. The earlier fixed-delay eSTOI values for the same packaged waveform were 0.261 on 57–76 s and 0.207 on 95–114 s. Their coherent-reference counterparts were 0.270 and 0.214. The DRM waveform was identical in both comparisons. These scores depend on the radio reference, and the receiver change does not imply an improvement in the DRM estimator. [Earlier envelope study](../extended/README.md) · [Packaged waveform scores](../../../../receiver-control/estimated-speech/waveform-scores.json)

## Boundary sensitivity and historical exposure

A second registration, written after the main outcome, tested only DRM seconds 6–10.5 using the first six seconds of raw AM IQ and fresh filter state. The fixed pulse score was **0.0420** versus **0.0266** at the strongest wrong delay. Each permutation probability was **0.0095** after a Bonferroni correction for all 19 intervals. Fixed eSTOI was **0.247**, compared with **0.045** at a five-second circular shift, equivalent to 0.5 s on this 4.5-second segment. This check lies entirely within the new six seconds. The original full-file reference used continuous filtering and up to 0.5 s of guard for wrong delays. [Sensitivity registration](boundary-protocol.md) · [Bounded raw-IQ result](boundary.json)

The original contributors had reported programme alignment for the first 126 seconds. Earlier interval studies also inspected this part of the archive. The present six-second DRM target is disjoint from the 12–51 s DRM calibration interval. At its accepted offset that calibration used AM starting at 6.74 s, although its exploratory ±12 s lag sweep could access samples in the first six AM seconds. The result extends fixed-clock target coverage on a previously studied recording. [Original timing fit](../../../../nov28/four-frequency/member-100239/README.md) · [Earlier glottal-impulse test](../glottal-timing/README.md)

## Reproduction

This requires the archived IQ, the frozen received pulse words and the packaged speech WAV under `work/dec02-spectrum/simulcast-validation`. The RF receiver has only the CF32 input, and playback and signed pulses enter in the second process. A second run reproduced the AM reference array, RF receipt, timing and waveform scores, and boundary sensitivity byte for byte.

```sh
p=work/dec02-spectrum/simulcast-validation
d=examples/dec01/direct-acoustics/simulcast-validation/sideband-reference
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/receive_am.py" "$p/6100-12k.cf32" "$w"
python -B "$d/score.py" "$w" "$p" "$w/results.json"
python -B "$d/boundary.py" "$p" "$w/boundary.json"
cmp "$w/rf.json" "$d/rf.json"
cmp "$w/results.json" "$d/results.json"
cmp "$w/boundary.json" "$d/boundary.json"
```
