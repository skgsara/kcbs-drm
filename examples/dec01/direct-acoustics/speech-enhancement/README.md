# Does a pretrained speech denoiser recover more of the broadcast?

The public DTLN speech-enhancement model made ordinary noisy speech clearer in the donor control. On 16 separate Korean recordings mixed with pink noise at +5 dB, mean eSTOI rose from 0.404 to 0.534. Applying the same model to the receiver’s calibrated IQ-only speech reduced eSTOI on both real broadcast passages. It is left out of the receiver. [Protocol](protocol.md) · [Calibration and noise control](calibration.json) · [DTLN source](https://github.com/breizhn/DTLN/tree/1de1f15a8b5b7e1c44905618ff2ef70ca8277fbc)

The donor fit selected a quarter of the network correction. Its median paired eSTOI gains on independently scored speech were +0.00042 on KSS (17/32 improved), +0.00265 on FLEURS (23/24) and +0.00164 on eight Seoul speakers (7/8). None reached the 0.60 criterion. The unmodified network at full strength had negative median changes on every cohort. [Per-utterance and radio measurements](score.json)

| November 28, 6140 kHz | Original receiver | Quarter correction | Full correction |
|---|---:|---:|---:|
| 57–76 s | 0.2613 | 0.2596 | 0.1993 |
| 95–114 s | 0.2073 | 0.2054 | 0.1555 |

Both control and treated waveforms were scored against the same independent AM on the fixed clock. Five-second displaced comparisons were near zero. The overlap-add unity test reproduced its input exactly and the renderer kept the 32 kHz signed sample clock through the 16 kHz network. The inputs to inference were solely already emitted receiver samples. [Sealed input and output waveforms](forecast.json) · [Enhancement and calibration](enhance.py) · [Independent scorer](score.py)

## Reproduction

Use the input waveforms and local layout documented in the [contextual speech study](../contextual-speech/README.md). Place the upstream DTLN ONNX files named `model_1.onnx` and `model_2.onnx` from the pinned revision’s `pretrained_model` directory in `work/dec02-spectrum/speech-enhancement/model/`. The renderer verifies both SHA-256 hashes. Use fresh output directories and the existing project NumPy, SciPy and pystoi environment with ONNX Runtime 1.23.2.

```sh
study=examples/dec01/direct-acoustics/speech-enhancement
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/enhance.py" calibrate
python -B "$study/enhance.py" forecast
python -B "$study/score.py"
```
