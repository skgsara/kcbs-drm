# Protected contextual speech estimate from one broadcast IQ

The experimental receiver reproduced **296.8 seconds** of the November 28 broadcast from the 6140 kHz IQ recording alone. It improved eSTOI against the independently received AM on both fixed passages, from 0.26131 to **0.27032** and from 0.20726 to **0.21459**. Both estimates still fall well below the roadmap's 0.60 speech criterion. Listen to the signed PCM exactly as rendered, including its audible artifacts. [57–76 seconds](nov28-57-76.wav) · [95–114 seconds](nov28-95-114.wav) · [Full IQ replay receipt](replay.json)

The same command also read the original headerless float32 release with `--sample-rate 12000`. All 3,600,000 complex samples yielded the same 14,840 received slots and the same 9,497,600 signed playback samples as the lossless WAV representation. [Native CF32 replay](native-cf32.json) · [Original public recording](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28)

## Run from an IQ recording

From a clean checkout, install the receiver and the optional Korean acoustic feature extractor once. Python 3.11 or newer is required. The model preparation command downloads revision `a6162331bac7e12c609ffe34c0a641b3efa6df62` of the public int8 ONNX model, verifies its SHA-256, extracts the first nine Transformer blocks, and verifies the derived graph. Alternatively, supply the original downloaded model to `prepare_model.py --source path/to/model_int8.onnx`. The 73 KiB numerical equalizer is included here. [Receiver build prerequisites](../../../../../../build/README.md) · [Original model revision and license](https://huggingface.co/XDcobra/wav2vec2-large-xlsr-53-korean-ONNX/tree/a6162331bac7e12c609ffe34c0a641b3efa6df62) · [Pinned model installer](prepare_model.py)

```sh
python -m pip install -r requirements.txt onnx==1.18.0 onnxruntime==1.23.2 protobuf==5.29.5
bash build/build.sh
study=examples/dec01/direct-acoustics/contextual-speech/waveform-objective/headroom
python -B "$study/prepare_model.py"
python -B "$study/replay_iq.py" recording.wav output
```

`output/experimental-estimate-001.wav` is the experimental estimate. `output/receiver/estimated-speech/estimate-001.wav` is the released receiver's waveform from the same IQ. `output/report.json` records both WAV fingerprints, received word ranges, native origin and duration. Use a new output directory for each run. For raw interleaved I/Q, provide `--sample-rate` and, when needed, `--offset-hz`. The optional `--reacquire` enables the receiver's additional acquisition starts. The equalizer preserves gap silence and restarts its acoustic state at each genuine received range. For an isolated single word, the model lacks a full acoustic input window and applies only the peak protection. The feature extractor uses future context within a file, so the command is an offline receiver. [Research replay code](replay_iq.py)

The November 28 run consumed all 3,600,000 sample pairs, recovered 2,976 CRC-valid packets, and covered 14,840 consecutive 20 ms words. All 9,497,600 output samples matched the forecast sealed before scoring. Every signed sample stayed within ±31,456 and there were zero missing words in this capture. An independent second replay staged only receiver code, model files, numerical libraries, Dream and the single IQ. It reproduced every WAV byte, with the original checkout blocked for Python file opens and Dream dependencies checked separately. The standalone verifier uses historical core manifest revision `4b3947a3eba0be21a0b0e27de0682ab7e0bad8a7`, which can be selected with its `--source-root` argument. The two excerpts above are unnormalized slices of that full WAV. [Reception and excerpt digests](replay.json) · [Clean replay](standalone/receipt.json) · [Staging and verification](standalone/verify.py)

## Independent voice and radio results

The protected equalizer raised whole-programme eSTOI on **seven of eight new Common Voice speakers**, with a median paired gain of **0.01001**. The paired bootstrap 95% interval was [0.00062, 0.01419]. On these eight voices it also beat the same limiter alone by 0.00995 and the equalizer with acoustic features displaced two seconds by 0.00886. Common Voice was tested using the directly received-format octets projected from each authored stream. KSS and FLEURS use authored DRM IQ and the broadcast uses the original November 28 DRM IQ. References entered only the separate offline scorer. [All per-source results](results.json) · [Registered decision rule](protocol.md)

| eSTOI | New Common Voice, 8 | KSS, 32 readings | FLEURS, 24 readings | Seoul, 8 speakers | Nov 28, 57–76 s | Nov 28, 95–114 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Released waveform | 0.29182 | 0.39723 | 0.32175 | 0.31155 | 0.26131 | 0.20726 |
| Previous contextual FIR | 0.29895 | 0.40146 | 0.32706 | 0.31734 | 0.26654 | 0.21185 |
| Limiter alone | 0.29181 | 0.39765 | 0.32157 | 0.31156 | 0.26160 | 0.20744 |
| Protected contextual FIR | 0.29831 | 0.40770 | 0.32574 | 0.31737 | 0.27032 | 0.21459 |
| Context displaced two seconds | 0.29215 | 0.40314 | 0.31716 | 0.30862 | 0.26874 | 0.20933 |
| Paired gain over released waveform | +0.01001 | +0.00486 | +0.00237 | +0.01009 | +0.00901 | +0.00733 |

For cohort results, the first five rows are medians and the last is the median of within-item differences. The protected equalizer clipped zero samples in all 19 complete programmes. Two new Common Voice speakers had levels more than 6 dB below stock, at −8.16 and −7.25 dB. None of the 72 authored observations reached 0.60. Independent scoring twice reproduced all previous released/unprotected controls, and the separately registered replication condition passed. [Individual results and gates](results.json)

An unprompted Korean Vosk recognizer found two exact ordered words out of 181 on KSS. The released baseline found zero and the earlier equalizer found one. All 31 cyclic wrong prompt assignments scored below the protected estimate. On FLEURS the protected estimate recovered zero of 345. On each broadcast passage it shared one exact word with the automatic AM hypothesis, but a half-passage displacement retained the same word count on both. The broadcast test therefore did not verify any programme words. [Recognition registration and reference controls](recognition/protocol.md) · [KSS and FLEURS](recognition/authored-result.json) · [Broadcast comparisons](recognition/broadcast-result.json)

## What changed in the waveform

The equalizer estimates nine band gains from the released receiver PCM and the fixed Korean speech model's acoustic features. An additional limiter looks ahead by up to 10 ms. Every 5 ms it finds adjacent peaks and interpolates gains small enough to keep the signed signal under 96% of full scale. It preserves durations, exact zero words and samples sufficiently far below the ceiling. Across the 19 output programmes the strongest protected peak was 31,456 signed PCM units. In the full FLEURS waveform it removed all 115,896 instances of clipping recorded for the preceding equalizer. The peak correction changed 866,422 of the 10,022,400 FLEURS samples. [Limiter and derivative](protection.py) · [Per-source waveforms, peaks and affected samples](forecasts.json)

One additional model also optimized syllabic modulations. It differentiated through the limiter, extended STOI on the signed waveform, and 1.5–8 Hz log-energy trajectories from four frequency bands on 3.2-second stretches. The model used 159 training blocks from 16 Seoul speakers. On 32 later donor blocks the prior model with the limiter averaged 0.308521 eSTOI. The strongest new fit averaged 0.308462. The registered selection therefore kept the prior weights and gain strength of 0.75, and independently repeated training reproduced the same weights and calibration result. The candidate and protected-prior WAVs are byte-identical for all 19 programmes. [Donor fit](training.json) · [Prospective experiment and thresholds](protocol.md)

Independent numerical tests used a direct Fourier projection of the four-band envelope, official PySTOI, clipped peaks and exact silence. The synthetic estimator gradients agreed with finite differences to a maximum relative error of 1.5 × 10⁻⁶. Thirty edge-case comparisons included ties and source boundaries. [Independent gradient receipt](independent-gradient.json) · [Integrated gradient check](gradient.json)

## Reproduction

Run from the repository root in a clean study output directory. Use the parent study's 16-donor inputs, pretrained model graph and frozen prior weight file, plus the eight publicly sourced Common Voice sender projections and receiver waveforms. The training and forecast commands create new files exclusively. Stock and AM waveforms enter only offline comparators. [Parent model](../README.md) · [Common Voice source provenance](../../../broadband-korean/README.md)

```sh
study=examples/dec01/direct-acoustics/contextual-speech/waveform-objective/headroom
work=work/dec02-spectrum/contextual-speech/waveform-objective/headroom
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$work"
python -B "$study/protection.py" "$work/gradient-check.json"
python -B "$study/verify_gradient.py" "$work/independent-gradient-check.json"
python -B "$study/cv_features.py"
python -B "$study/fit.py"
python -B "$study/forecast.py"
python -B "$study/score.py" --output "$work/results.json"
cmp "$work/fit.json" "$study/training.json"
cmp "$work/forecasts.json" "$study/forecasts.json"
cmp "$work/results.json" "$study/results.json"
```
