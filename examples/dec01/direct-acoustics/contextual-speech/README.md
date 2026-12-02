# Do features from a Korean speech recognizer improve IQ playback?

A fixed Korean speech model detected time-aligned acoustic information in the IQ-derived waveform. Using that information to predict the missing broad spectral shape reduced spectral error in every KSS and FLEURS reading, but yielded **worse speech eSTOI** on all three held-out populations and on both actual broadcast intervals. The calibrated waveform remains the released speech estimate. [Registered method](protocol.md) · [All per-utterance, radio and clipping results](results.json)

| Estimate | KSS, 32 readings | FLEURS, 24 readings | Seoul, 8 speakers | Nov 28, 57–76 s | Nov 28, 95–114 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Released IQ waveform | 0.397 | 0.322 | 0.312 | 0.261 | 0.207 |
| Contextual correction | 0.373 | 0.299 | 0.269 | 0.237 | 0.206 |
| Local spectrum correction | 0.370 | 0.304 | 0.274 | 0.239 | 0.200 |
| Context features moved two seconds | 0.349 | 0.268 | 0.261 | 0.224 | 0.191 |

The authored numbers are median eSTOI against stock EVS. None reached 0.60. On KSS the estimate corrected the coarse shape coefficients 1–11 from 2.526 to 2.212 median RMSE, and on FLEURS from 3.500 to 3.012. The predicted changes correlated with actual changes through time (0.475 and 0.404). The maximum fraction clipped across the eleven complete forecast tracks was 0.18%. Both radio scores fell towards their five-second displacement controls. [Direct spectral measurements](cepstral.json) · [All output digests](forecasts.json)

The model uses 1,024 states from the ninth attention block of the frozen Korean XLSR model, mapped to 256 channels with a fixed projection. Its input is the calibrated receiver waveform. Sixteen independent Seoul speakers supplied the fit, with 27,008 training hops and 9,008 later calibration hops. Complete donor EVS decoding supplied the spectral training targets. No transcripts, clean reference audio or AM channels enter playback inference. A matched local-only model and a control that shifts just the pretrained features isolate the contextual contribution. [Fit and strength selection](fit.json) · [Prior independent KSS and FLEURS word test](../korean-ctc/README.md)

## Reproduction

Start with the source-pinned calibrated WAVs and fixed Korean model from the readback study, the Vocos model from the neural vocoder study, and the sixteen-speaker source registry. The decoder reference is needed for offline acoustic scoring. Use ONNX 1.18.0, ONNX Runtime 1.23.2, protobuf 5.29.5, NumPy, SciPy, SoundFile, pystoi and threadpoolctl. The truncated inference graph checks that its selected output feeds the next Transformer block. The study's graph SHA-256 is `b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63`. [Korean model and source recordings](../korean-ctc/README.md) · [Vocoder setup](../neural-vocoder/README.md) · [Donor registration](../spectrum-trajectory/donor-protocol.md)

```sh
study=examples/dec01/direct-acoustics/contextual-speech
out=work/dec02-spectrum/contextual-speech
mkdir -p "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/features.py" graph
python -B "$study/features.py" extract
python -B "$study/predict.py" fit
python -B "$study/predict.py" forecast
python -B "$study/score.py"
python -B "$study/cepstral_check.py"
cmp "$out/fit.json" "$study/fit.json"
cmp "$out/results.json" "$study/results.json"
cmp "$out/cepstral.json" "$study/cepstral.json"
```
