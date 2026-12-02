# Training-speaker calibration and independent Seoul IQ validation

The earlier waveform-trained estimator improved all eight registered speech scores. With its original gain, s36 exceeded stock by 6.87 dB and failed the ±6 dB level requirement. This follow-up kept its spectral estimates, source timing and pulse/noise carrier fixed and refitted one amplitude multiplier per original fold. The eight original recordings serve as repeat controls. Eight additional speakers supply an independent test. [Original endpoint](../results.json) · [Calibration and validation protocol](protocol.md)

## Results

The calibrated waveform estimator passed the registered eight-speaker IQ validation. All eight measured 60.0 seconds and improved over the earlier estimator, matched MSE and within-mode shuffle. The whole-waveform medians were **0.3116** for the waveform estimator, **0.2770** for the earlier estimator, **0.2599** for matched MSE and **0.2826** for the shuffle. The median paired gain against the earlier estimator was **0.0253** (95% speaker-bootstrap interval 0.0189–0.0402). The paired gains against MSE and shuffle were 0.0420 and 0.0274. [Independent eight-speaker evaluation](fresh-eight.json)

| Fresh speaker | Earlier eSTOI | Waveform eSTOI | Paired gain | Raw RMS error, dB |
| --- | ---: | ---: | ---: | ---: |
| s05 | 0.2370 | 0.2559 | +0.0189 | +1.73 |
| s10 | 0.2752 | 0.3079 | +0.0327 | -4.39 |
| s15 | 0.2787 | 0.3230 | +0.0443 | -2.68 |
| s20 | 0.3283 | 0.3480 | +0.0197 | -1.48 |
| s25 | 0.2590 | 0.2992 | +0.0402 | -3.12 |
| s30 | 0.2982 | 0.3152 | +0.0170 | -2.06 |
| s35 | 0.2658 | 0.2925 | +0.0267 | -2.75 |
| s40 | 0.3173 | 0.3411 | +0.0238 | -5.79 |

Every fresh candidate passed the ±6 dB raw and delivered RMS bounds. The largest presaturation fraction was 241 of 1,920,000 samples (0.0126%). A separate s05 replay reproduced all four signed WAVs and their eSTOI exactly. All eight remained below the 0.60 speech threshold.

In the original eight repeat controls the four-A1 median was **0.3704**, Korean Hyun **0.3227**, and the four-Seoul median **0.2556**. All eight beat the earlier receiver and both matched controls. All eight passed the duration, RMS and clipping guards after fitting the donor gain. Raw s36 loudness fell from +6.87 dB to +3.47 dB relative to stock. The largest absolute eSTOI change on the unrounded candidate due to gain alone was under 0.000000000000001. [Repeat controls](old-eight.json)

## Training material and gain

Each of the twelve previously named training speakers contributed 36 seconds from [204,240) of the original four-minute encoding. Training the waveform adapter had used [156,204). The previous spectral model had used [0,48) and [240,480). Each stock decode supplied a signed-PCM reference only for that training speaker. The complete 240-second source timeline supplied the directly observed octets, frozen spectral prediction and ordered pulse/noise carrier. The gain uses the actual candidate waveform with the receiver’s window normalization and source-local phase.

For fold \(f\), let \(q_d\) be the stock PCM on the 36-second donor interval and \(u_{fd}\) its unscaled candidate on those same samples. Define

\[
G_f=\exp\!\left(\operatorname{median}_{d=1}^{12}\log\frac{\sqrt{\operatorname{mean}(q_d^2)}}{\sqrt{\operatorname{mean}(u_{fd}^2)}}\right).
\]

This gives every donor one vote. The receiver multiplies its unscaled waveform by \(G_f\), rounds to the nearest integer and clips to ±32767. The prior spectral and matched MSE controls use their original gains. The waveform estimator and its within-mode timing shuffle use the calibrated gain.

The absolute gains for folds 0–3 are 1.6060805360296355, 1.7091649296794347, 1.6680223595164263 and 1.6943155864168824. Korean fold zero previously used 2.374780461594655. The difference is −3.3971 dB. A recalculation from the twelve independent RMS ratios per fold reproduced each stored gain. [Donor ratios, hashes and source intervals](calibration.json)

## Receiver inputs and evaluation

The fresh eight were s05, s10, s15, s20, s25, s30, s35 and s40. Each contributed a separate 60-second authored IQ transmission. The receiver independently demodulated each file, checked all 150 program ticks and recovered 3,000 words with 22 directly observed octets each. The evaluator hashed all four signed PCM waveforms for all eight speakers before opening the stock scoring references. The calibrated receiver uses its frozen fold-zero coefficients and a single IQ recording for each output. The other three fold gains are used only to test the three held-out English A1 recordings. [Fresh IQ evaluator](fresh-eight.py) · [Repeat-control evaluator](old_controls.py)

## Reproduction

Use the pinned previous donor, model and authored IQ caches from the parent study. Place repeated preparatory and scoring receipts in new work directories. Run all fresh predictions, then seal all signed waveforms, then run their stock scorer.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/waveform-speech-objective/level-calibration
work=work/dec02-spectrum/waveform-speech-objective/level-calibration
python -B "$study/fit.py" --work "$work"
python -B "$study/old_controls.py" prepare --work "$work"
python -B "$study/old_controls.py" score --work "$work" --calibration "$work/calibration.json"
python -B "$study/fresh-eight.py" infer --work "$work/fresh-eight"
python -B "$study/fresh-eight.py" seal --work "$work/fresh-eight" --calibration "$work/calibration.json"
python -B "$study/fresh-eight.py" score --work "$work/fresh-eight"
```
