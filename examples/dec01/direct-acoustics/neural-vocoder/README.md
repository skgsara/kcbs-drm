# Korean speech recognition after Vocos reconstruction

The public Vocos neural speech synthesizer preserved **54 of the 55 recognized words** in the stock-decoded KSS Korean control. When driven by the calibrated IQ-only waveform, it yielded **one of 181 words**. Six incorrectly paired transcript rotations matched or exceeded that single word. The two fixed November 28 broadcast windows produced zero and one exact AM words, respectively. Shifting the second passage retained its one match. [Recognition results and repeats](recognition/README.md)

| Source | Packaged eSTOI | Sample-rate conversion alone | Vocos |
| --- | ---: | ---: | ---: |
| 32 same-speaker authored Korean readings, median | 0.39723 | 0.39720 | 0.39853 |
| Eight independent Seoul voices, median | 0.31155 | 0.31153 | 0.31252 |
| November 28, 57–76 s | 0.26131 | 0.26130 | 0.26094 |
| November 28, 95–114 s | 0.20726 | 0.20729 | 0.20736 |

The median *paired* eSTOI changes against rate conversion were −0.00331 on KSS and −0.00120 on Seoul. A different speaker or reading can occupy the median in each column. Vocoding the known complete KSS stock decode gave 0.96947 median eSTOI. This checks the neural synthesis stage independently. The input spectrum remains a limiting factor for recovering words. [Acoustic scores and level checks](results.json) · [Registration](protocol.md)

The experiment used the published MIT-licensed 24 kHz, 100-mel Vocos model by Hubert Siuzdak and its ONNX export by wetdog. The receiver supplied the same signed PCM as the released single-IQ command, with one whole broadcast and nine complete authored programmes. It gave the vocoder no text or reference audio. The signed STFT/inverse test had maximum absolute error 1.67 × 10⁻¹⁶. Block and whole-utterance neural synthesis returned identical samples on the registered authored signal. [Forecast fingerprints](forecasts.json) · [Original Vocos](https://huggingface.co/charactr/vocos-mel-24khz/tree/0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21) · [CPU export](https://huggingface.co/wetdog/vocos-mel-24khz-onnx/tree/0c0dc6e946e96f8bd6b69c74a9367e596cafa283)

From the repository root, use Python with ONNX Runtime 1.23.2 and the fixtures described in the linked studies. Download the model to a fresh output directory. Only the forecast stage reads the receiver outputs. The other stages read the complete stock EVS and independent AM reference for evaluation.

```sh
study=examples/dec01/direct-acoustics/neural-vocoder
out=work/dec02-spectrum/neural-vocoder
mkdir -p "$out"
curl -fL https://huggingface.co/wetdog/vocos-mel-24khz-onnx/resolve/0c0dc6e946e96f8bd6b69c74a9367e596cafa283/mel_spec_24khz.onnx -o "$out/vocos.onnx"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/render.py" forecast
python -B "$study/render.py" stock
python -B "$study/score.py"
```
