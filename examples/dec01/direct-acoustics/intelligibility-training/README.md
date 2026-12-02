# Training the speech envelope for intelligibility

Training the speech-spectrum estimator to preserve short-time changes across acoustic bands increased **median held-out eSTOI from 0.307 to 0.343**. On the Korean Hyun reading, the score rose **from 0.238 to 0.296**. All four A1 recordings and four independent Seoul interview excerpts improved. The roadmap requires at least 0.60 on both Korean and the four-recording median. [Registered training method](protocol.md) · [A1 waveform results](a1-waveform.json) · [Independent Seoul IQ test](seoul-waveform.json)

| Whole recording | Initial Ridge | Matched model trained on squared error | Model trained on intelligibility | Same model, bands shuffled | True bands |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.238 | 0.240 | **0.296** | 0.085 | 0.655 |
| During Music, English | 0.300 | 0.327 | **0.343** | 0.121 | 0.723 |
| With a Flower, English | 0.314 | 0.328 | **0.343** | 0.076 | 0.694 |
| Anticipation, English | 0.318 | 0.326 | **0.358** | 0.127 | 0.720 |
| **Median eSTOI** | **0.307** | **0.326** | **0.343** | **0.103** | **0.707** |

All columns use the same waveform carrier, derived from received pulses and the VOICED pitch estimate. In the true-bands diagnostic the scorer supplied the measured target band energies to that carrier. The candidate's median paired gain was **0.0243 over matched squared-error training and 0.0415 over the initial Ridge**. With the noise-phase carrier the median candidate score was 0.309. The Korean result falls at 72.6% equivalent erasure on the A1 speech calibration curve. The three English results fall between 64.1% and 66.1%. The roadmap target is 25%. [Carrier comparison and calibration](a1-waveform.json) · [Preceding waveform benchmark](../voiced-pitch/trajectory/band-fusion/README.md)

The independent test used the first uninterrupted 60 seconds from each of four authored Seoul IQ recordings. Those speakers were excluded from every part of correction fitting and level calibration. Their actual received octets supplied the initial spectrum predictor, correction features and pulse carrier. The matched original Ridge waveform reproduced the earlier complete-IQ estimate sample for sample up to the last 30 ms, where truncating the analysis changes the final overlap. [Four-speaker receipts](seoul-waveform.json) · [Original continuous IQ and verification](../korean-word-rf/waveform/README.md)

| Held-out Seoul speaker | Initial Ridge | Squared-error training | Intelligibility training | Shuffled bands | True bands |
| --- | ---: | ---: | ---: | ---: | ---: |
| s02 | 0.137 | 0.153 | **0.186** | 0.045 | 0.586 |
| s11 | 0.162 | 0.176 | **0.185** | 0.054 | 0.620 |
| s27 | 0.224 | 0.234 | **0.261** | 0.065 | 0.639 |
| s36 | 0.242 | 0.262 | **0.294** | 0.089 | 0.639 |
| **Median eSTOI** | **0.193** | **0.205** | **0.224** | **0.060** | **0.629** |

## Training and amplitude

The two models begin with the same 32-band spectrum prediction. A 96-unit correction network uses that prediction's neighbors and 315 directly observable acoustic features. The intelligibility objective rewards agreement in the timing and spectral contrast of 15 third-octave envelopes over a 400 ms window and includes a smaller squared-error term. Eight finite-difference directions checked its analytic gradient with maximum relative error 1.3 × 10⁻⁷. The initial predictor excluded both the outer test recording and the A1 donor whose training spectrum it predicted. The 12 other Seoul voices supplied 28,800 additional frames per fold. [Gradient and projection](objective.py) · [Donor splits, training history and prediction hashes](training.json)

The original candidate produced zero samples above full scale across the A1 recordings. It was 6.32, 8.06, 7.50 and 5.60 dB below the reference RMS, respectively. The first three missed the prespecified ±6 dB guard. A follow-up fit one scalar gain per fold using only the first 40 seconds of each of the 15 training donors. The gain is the median log-ratio of reference RMS to rendered RMS, converted back to linear units. It ranged from 2.375 to 2.748 across folds. Held-out speech supplies no amplitude adjustment. [Separate follow-up protocol](level-protocol.md) · [All donor ratios and reference hashes](calibration.json)

After calibration, the RMS errors across all eight sources ranged from −1.76 to +5.69 dB. Every source met the ±6 dB limit, and the highest fraction of raw samples beyond full scale was 0.0614% against the 1% limit. Linear gain preserved whole-recording eSTOI. The final PCM16 files had median eSTOI 0.3428 on A1 and 0.2236 on the four Seoul speakers. The level-corrected model passed the registered material-gain comparison. Its Korean and median scores remain below 0.60. [Amplitude limits, PCM saturation and scores](calibrated-receipt.json)

## Complete receiver on two authored IQ files

The frozen Korean-fold receiver takes one IQ recording and a 2.57 MB model. On the 60-second Hyun passage it produced a 32 kHz mono listening WAV with **0.2817 eSTOI**, up from **0.2332** on the same IQ and reference timeline with the original estimator. Its level was +1.00 dB relative to stock, and 404 of 1,920,000 PCM samples reached the delivery rails. A 20-second shift yielded −0.0007 eSTOI. Two independently modulated files differed at 32,875 filler octets and produced byte-identical WAVs. Both supplied all 66,000 observed octets. This is an authored Korean control, with an independent measurement of the recovered word projections and time alignment. [Research receiver and playback](receiver.md) · [Original RF comparison](../partial-speech-rf/README.md)

## Reproduction

Use the A1, RAVDESS and Seoul preparations from the preceding speech studies and the English-only baseline model from the partial-speech RF study. The 16 authored Seoul IQ receptions and their native projections should be available as in the original whole-waveform word assay. Set the two input paths below to those prepared directories. Large generated arrays, training checkpoints, IQ and audio files stay in `work/`. The fixed playback weights are distributed in the [receiver model directory](../../../../models/README.md). [English donors and licensing](../speech-generalization/README.md) · [Seoul Corpus preparation and attribution](../vowel-korean/README.md) · [Original English donor model](../partial-speech-rf/README.md)

```sh
d=examples/dec01/direct-acoustics/intelligibility-training
w=work/intelligibility-training-replay
seoul=work/korean-word-waveform-replay
base=work/partial-speech-rf-replay/model.npz
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p "$w"
python -B "$d/objective.py"
python -B "$d/prepare_ridge.py" "$w/ridge" --iq "$seoul"
python -B "$d/train.py" "$w" --external
for fold in 0 1 2 3; do
  python -B "$d/train.py" "$w" --fold "$fold" --seoul-iq "$seoul"
done
python -B "$d/record_training.py" "$w" "$w/training.json"
python -B "$d/render_score.py" prepare "$w/carriers" "$w/baseline.json"
python -B "$d/render_score.py" score "$w/carriers" "$w/models" "$w/result.json"
python -B "$d/score_seoul.py" "$w" "$seoul" "$base" "$w/seoul.json"
python -B "$d/calibrate.py" "$w" "$w/calibration.json"
python -B "$d/level_score.py" "$w" "$w/calibration.json" "$w/result.json" "$w/seoul.json" "$seoul" "$base" "$w/calibrated-wavs" "$w/calibrated.json"
```

The complete four-minute transmissions from the four excluded Seoul speakers also support a five-word comparison on the delivered audio. [Known-word measurements](held-out-words/README.md)
