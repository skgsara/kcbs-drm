# Can time-varying equalization improve the released speech waveform?

The equalizer improved eSTOI on all eight unseen Seoul speakers and on both measured November 28 broadcast passages. The two broadcast scores rose from 0.26131 to 0.26654 and from 0.20726 to 0.21185. Gains on the two authored reading collections were smaller and their paired bootstrap intervals include zero. None of the 64 authored observations reached the 0.60 benchmark. The registered criteria for a receiver release were unmet. [Full scores](results.json) · [Registered method and thresholds](protocol.md)

| eSTOI comparison | KSS, 32 readings | FLEURS, 24 readings | Seoul, 8 speakers | Nov 28, 57–76 s | Nov 28, 95–114 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Released IQ waveform | 0.39723 | 0.32175 | 0.31155 | 0.26131 | 0.20726 |
| Local spectrum equalizer | 0.39195 | 0.32417 | 0.31562 | 0.25805 | 0.20410 |
| Equalizer with Korean acoustic features | 0.40146 | 0.32706 | 0.31734 | 0.26654 | 0.21185 |
| Acoustic features displaced 2 seconds | 0.39868 | 0.31714 | 0.30859 | 0.26526 | 0.20653 |
| Paired improvement over released audio | +0.00246 | +0.00384 | +0.00987 | +0.00523 | +0.00459 |

The first four rows give median scores within each authored cohort and individual scores for the fixed radio passages. The final row measures change within the same reading, speaker or passage before taking the median. The 95% paired bootstrap intervals were [−0.00102, +0.00770] for KSS, [−0.00048, +0.01057] for FLEURS and [+0.00561, +0.01198] for Seoul. Twenty of 32 KSS readings and 16 of 24 FLEURS readings improved. Both radio scores exceeded the five-second displacement control (−0.01117 and −0.01313). The same independently received AM waveform supplied only the fixed offline broadcast reference. [Independent evaluator](score.py) · [Per-item levels, scores and intervals](results.json)

Acoustic features at the correct times outperformed both the local-only and displaced-feature controls on the paired medians of all three cohorts. The registered material criterion required +0.010 on each authored cohort and +0.005 on each radio passage. All eight Seoul levels fell within 6 dB of stock. On the complete FLEURS programme, 115,896 samples clipped, or 1.156% of the waveform, above the 1% limit. The experiment therefore stopped after the acoustic test. [Decision and level measurements](results.json)

## Training and verification

The model retains each signed receiver sample and adds a correction from nine fixed FIR bands through 5 kHz. Every 20 ms it predicts bounded gains from the local spectrum and the frozen Korean Wav2Vec2 states of that same receiver waveform. Five candidate strengths were tested on later donor time intervals after fitting. Across the 16 training speakers, calibration eSTOI averaged 0.29751 on the released waveform, 0.30281 with local features and 0.30855 with acoustic features. This fixed contextual strength at 0.75 before any held-out waveform was rendered. The fitting objective differentiated extended STOI through signed waveform filtering, band-gain interpolation and saturation. Stock EVS audio was used for donor supervision and offline scoring. [Fit and calibration](training.json) · [Audio features and provenance](../README.md)

An independent implementation agreed with official PySTOI to numerical precision, and seven finite differences matched the complete analytical gradient to a maximum relative error of 1.13 × 10⁻⁷. It checked 442 saturated samples, three all-zero words and exact signed PCM agreement between whole-stream and partitioned rendering. A second check covered a separate synthetic source. All source and rendered WAV hashes were recorded before references were opened. A fresh fit reproduced the weight archive and donor receipt byte-for-byte, and a second render reproduced all 33 new WAVs exactly. [Independent test](independent-gradient.json) · [Second gradient test](gradient.json) · [Frozen forecasts](forecasts.json) · [Repeat fit and 33 forecast checks](reproduction.json)

## Reproduction

From the repository root, use the pinned donor and evaluation waveforms, acoustic feature files and Python dependencies from the parent contextual speech study. The fitting and forecasting commands create new files exclusively. The feature caches can be regenerated using the parent study's graph and extraction commands. [Feature preparation](../README.md)

```sh
study=examples/dec01/direct-acoustics/contextual-speech/waveform-objective
work=work/dec02-spectrum/contextual-speech/waveform-objective
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$work"
python -B "$study/equalize.py" "$work/gradient-check.json"
python -B "$study/verify_gradient.py" "$work/independent-gradient-check.json"
cmp "$work/gradient-check.json" "$study/gradient.json"
cmp "$work/independent-gradient-check.json" "$study/independent-gradient.json"
python -B "$study/model.py" fit
python -B "$study/model.py" forecast
python -B "$study/score.py" --output "$work/results.json"
cmp "$work/fit.json" "$study/training.json"
cmp "$work/forecasts.json" "$study/forecasts.json"
cmp "$work/results.json" "$study/results.json"
```
