# Listening to the same KCBS passage from two radio channels

The 6140 kHz programme estimate and the independently received 6100 kHz AM audio have the same timing on the passages below. Within each AM passage, comparing one sideband with the other scored **0.915–0.954 eSTOI**, depending on the interval and which sideband supplied the reference. The released DRM waveform reached **0.214–0.270** against the weighted AM. The same fixed five-second displacement moved each score close to zero. The two sidebands share an emission, receiver clock and fading. Their agreement provides a check on the quality of the comparison signal. [Registration](protocol.md) · [Measurements and SHA-256 receipts](result.json)

| DRM file time | DRM vs upper | DRM vs lower | DRM vs weighted AM | Upper vs lower, both directions | Shifted sideband checks, both directions |
|---|---:|---:|---:|---:|---:|
| 57–76 s | 0.2600 | 0.2652 | 0.2703 | 0.9301 / 0.9409 | 0.0096 / 0.0108 |
| 95–114 s | 0.2121 | 0.2122 | 0.2144 | 0.9466 / 0.9538 | −0.0115 / −0.0106 |
| 6–12 s | 0.2216 | 0.2140 | 0.2262 | 0.9154 / 0.9271 | −0.0067 / 0.0016 |

Each Korean recognizer emitted 7–31 words per sideband passage, but **zero words agreed across both recognizers and both sidebands** within one second on any passage. This experiment consequently provides no reference words for assessing the DRM transcription. It cannot distinguish an error in the DRM playback from an error in the AM transcription. [Two-recognizer procedure](compare.py) · [Earlier independent speech and timing tests](../../../korean-ctc/README.md)

## Listening exports

The mono WAV contains the signed, sample-for-sample output of the single-IQ receiver. In the stereo comparison the left channel is identical to that mono file; the right channel is an independently demodulated, level-matched 6100 kHz analogue recording. The received audio has a fixed AM-minus-DRM offset of −5.28546875 s. The comparison pipeline reproduces the complete original weighted AM array by SHA-256 before cutting the excerpts. The right-channel listening gain plays no part in demodulation, recognition or acoustic scoring.

Use the 6140 and 6100 source files and the reproducible receiver/model layout from the [AM source study](../README.md) and [Korean recognition study](../../../korean-ctc/README.md). Run from the repository root. Each pair contains 19 or six seconds at 32 kHz. The programme estimate alone can be generated without the AM signal by the regular receiver.

```sh
study=examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/listening
export PYTHONPATH=work/dec02-spectrum/vocoder-tools:work/dec02-spectrum/open-speech/python
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/compare.py" work/listening-comparison
cmp "$study/result.json" work/listening-comparison/result.json
```
