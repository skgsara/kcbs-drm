# Predicting speech-codec states from observed radio fields

The frozen EnCodec decoder generates full waveforms from 128 acoustic values every 13.3 ms. We trained a predictor for those values using 16 minutes of authored Seoul speech from 16 donors. It takes the released waveform and directly transmitted EVS fields. A matched control takes the same released waveform, with the direct feature columns masked. Each predictor uses identical initialization, training samples and 600 updates. The model receives acoustic measurements only. [Registered comparison](protocol.md) · [16-speaker source registry](../acoustic-posterior/donor-streams.md)

The direct predictor estimates a correction to the continuous codec state of the released waveform. The pure output decodes the corrected state directly. The candidate adds the difference between corrected and uncorrected neural decoder outputs to the original signed carrier. Within-mode shuffling preserves the first observed EVS octet while breaking the timing of the predicted correction. Exactly silent native words stay silent in every arm. The stock-copy check passes known reference speech through the frozen codec to measure its synthesis limit. [Estimator](latent.py) · [Codec implementation and verification](codec-runtime.md) · [Clock and control checks](numerical.json)

## Independent IQ results

The direct EnCodec correction missed the speech-quality criterion. Dream recovered A00002 from the 6140 kHz recording with 744 MSC rows, 2,976 CRC-valid packets and 14,840 contiguous native words (296.8 seconds). The new demodulation reproduced the prior observed-word projection and the signed baseline waveform. We froze all 66 PCM forecasts before the independent scorers opened the authored references or the AM recording. No held-out ASR was run. [Forecast and RF hashes](forecasts.json) · [Full acoustic scores and gates](results.json)

| Held-out material | Released eSTOI | Pure neural synthesis | Carrier-preserving candidate | Paired candidate gain, 95% bootstrap interval | Improved |
| --- | ---: | ---: | ---: | ---: | ---: |
| 32 KSS readings | 0.3972 | 0.4012 | 0.3961 | −0.0018 [−0.0037, −0.0002] | 10/32 |
| 24 forced-SWB FLEURS readings | 0.3217 | 0.3208 | 0.3231 | −0.0013 [−0.0026, +0.0005] | 8/24 |
| Eight unseen Seoul speakers | 0.3116 | 0.3178 | 0.3120 | −0.0001 [−0.0022, +0.0030] | 3/8 |
| Nov 28, 57–76 s | 0.2613 | 0.2587 | 0.2595 | −0.0018 | 0/1 |
| Nov 28, 95–114 s | 0.2073 | 0.2073 | 0.2035 | −0.0038 | 0/1 |

Known stock speech passed through the same frozen neural codec reached median eSTOI 0.9602 across KSS and 0.9567 across FLEURS. All 56 individual stock copies exceeded 0.60. None of the six RF-based arms reached 0.60 on any of the 56 readings, eight Seoul speakers or two radio passages. The public neural decoder can preserve intelligibility when supplied with the correct latent states. This pilot did not estimate those states accurately enough from the observable fields. [All 56 stock copy scores](stock-ceiling.json) · [Independent stock-only ceiling procedure](stock_ceiling.py)

The first three rows show medians of whole-unit scores. Paired gains use the median of differences for identical readings or voices. The two radio rows use the published fixed −5.26-second offset and −326-sample fine delay at 12.8 kHz. Four-second wrong-time controls scored 0.0062 and −0.0163. Neither matched radio passage approached the roadmap's 0.60 threshold.

Against its time-shuffled control, the direct candidate improved all eight Seoul voices by a median 0.0034. Against its matched waveform-only predictor it gained a median 0.0030 on KSS and lost 0.0009 on FLEURS. These controls show some timing information in the direct fields. The resulting waveform fell below the released reference score on both radio passages. Whole-recording levels changed by −0.80 to −2.71 dB, exceeding the ±1 dB guard on nine of 11 sources. Clipping stayed below 0.1% on all eleven.

## Donor calibration

The stock-codec copy reached median eSTOI 0.9270 on 16 independent ten-second donor clips. The original released waveform scored 0.3133. The direct-field predictor reduced median latent mean-squared error to 52.9% of the uncorrected latent error, compared with 53.9% for its waveform-only control. That predicted improvement in latent distance did not transfer to audio intelligibility. Carrier-preserving eSTOI changed by −0.00234, −0.01036 and −0.06588 at doses 0.25, 0.5 and 1. The registered diagnostic selected 0.25, which improved four of the 16 donor clips. [Frozen donor fit and per-voice scores](training.json) · [Verified latent-source hashes](donor-features.json)

## Reproduction

Run from the repository root with the local scientific Python environment and the existing receiver and registered donor assets. The runtime setup fetches the pinned public model and CPU dependencies. See the [runtime instructions](codec-runtime.md). The donor feature and forecast directories are exclusive outputs and should start empty. The dose is selected on separate ten-second clips from the 16 training voices, hundreds of seconds after their fitting excerpts. The receiver's calibrated signed waveform and observable field definitions come from the existing project. All authored references and the historical AM recording are confined to the final scoring process.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
study=examples/dec01/direct-acoustics/acoustic-codec
/workspace/.venv/bin/python -B "$study/codec_setup.py"
/workspace/.venv/bin/python -B "$study/numerical_check.py"
/workspace/.venv/bin/python -B "$study/train.py" prepare
/workspace/.venv/bin/python -B "$study/train.py" fit
/workspace/.venv/bin/python -B "$study/forecast.py" forecast
/workspace/.venv/bin/python -B "$study/forecast.py" seal
/workspace/.venv/bin/python -B "$study/score.py" --output work/dec02-spectrum/acoustic-codec/scored.json
```

The research receiver can also demodulate one IQ file with no second recording at runtime.

```sh
/workspace/.venv/bin/python -B examples/dec01/direct-acoustics/acoustic-codec/forecast.py iq recording.wav output
```

The research helper currently requires one contiguous run of observed words, as on the registered November 28 IQ. It also requires the trained donor profiles, frozen public codec, project dependencies and verified Dream build. It writes the decoded transport and six research comparisons under the chosen output directory.
