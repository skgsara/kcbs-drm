# Waveform-trained speech estimates on the November 28 broadcast

The waveform-trained model improved eSTOI over both the previous duration-trained baseline and the matched spectral-error model on each previously timed 19-second passage. Its fixed-delay scores were **0.2607 and 0.2080**. Both remain below the roadmap’s 0.60 speech-quality target. [Registered protocol](protocol.md) · [Scores and file hashes](result.json)

| DRM seconds | Baseline, fixed / shifted | Spectral-MSE training, fixed / shifted | Waveform training, fixed / shifted |
|---|---:|---:|---:|
| 57–76 | 0.251680 / −0.011379 | 0.227737 / −0.009907 | 0.260722 / −0.008264 |
| 95–114 | 0.199367 / −0.016056 | 0.178988 / −0.012323 | 0.208014 / −0.010421 |
| 57–75, overlapping secondary check | 0.254576 / −0.001706 | 0.230008 / −0.000850 | 0.263198 / 0.005331 |

The two primary intervals cover 38 seconds. The separate AM recording supplied the comparison signal at the previously fixed −5.28546875 s offset. Each shifted score uses a five-second circular shift of those same AM samples. [Earlier timing measurements](../pulse-timing/README.md)

The receiver replayed the full 300-second 6140 kHz stereo IQ and recovered 14,840 consecutive words carrying 22 known octets each. All three estimates cover the same 296.8-second timeline and use the original donor gain of 2.374780461594655. The baseline reproduced the published duration-candidate WAV byte for byte. Of 9,497,600 samples, symmetric PCM16 delivery saturated 1,297 baseline samples, 1,905 spectral-MSE samples, and 9,568 waveform-trained samples (0.1007%). [Prior baseline comparison](../donor-duration/protocol.md)

## Reproduce

From the project root, pass the 6140 kHz IQ WAV and a fresh output directory to the receiver. It uses the bundled speech model, the archived fold-zero duration and waveform-objective weights, and the finite Dream binary. Its only recording input is the IQ file. The freeze receipt accompanies the complete `baseline.wav`, `mse.wav`, and `waveform.wav` outputs. The separate scoring command reads these WAVs and the AM recording. [Receiver](receive.py) · [Offline scorer](score.py)

```sh
study=examples/dec01/direct-acoustics/simulcast-validation/waveform-objective
rf=work/dec02-spectrum/simulcast-validation
out=work/simulcast-validation/waveform-objective-replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/receive.py" "$rf/6140-iq.wav" "$out"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/score.py" "$out" "$rf/comparison/6100.wav" "$out/result.json"
```
