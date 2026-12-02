# Partial-word sound against the complete stock Korean waveform

A partial-word estimate can approximate the energy in a missing word and still miss its signed pressure samples. In two independent authored-IQ cohorts, the single-recording estimator reduced the eight-band level error by **11.0 and 14.7 dB** on words with usable physical cues. Signed squared error was essentially equal to silence on KSS and 0.26% worse on FLEURS. Neither cohort reached the 5% signed-error improvement criterion. The ordinary receiver keeps complete-word gaps silent. [Prospective comparison](protocol.md) · [Stock and displaced scores](results.json) · [Independent radio comparison](../README.md)

| Held Korean signal | Simulated partial words | Words with active physical cues | Signed correlation | Signed error, silence = 1 | Band-level error, silence → estimate |
| --- | ---: | ---: | ---: | ---: | ---: |
| KSS | 1,280 | 1,154 | 0.022 | 1.0000 | 27.73 → 16.70 dB |
| FLEURS | 1,280 | 1,132 | 0.025 | 1.0026 | 32.14 → 17.44 dB |

The comparison used the five distinct mode and received-octet patterns that actually occurred among the eight Edogawa partial words with active excitation, pitch or three-band energy. For each authored IQ, fully received first-half words and their signed receiver waveform fitted the same three-input filter used in the real-radio experiment. Later words supplied only those octets retained by one of the authentic packet geometries. All predictions were sealed before opening the intact 3GPP decoder recording. One sample at a time, the separate batched predictor reproduced the one-word filter to floating-point precision on a test word for each geometry. The authored partial losses were applied after RF demodulation. The original signed training WAV used the complete authored reception.

A second version trained only on the Edogawa listening waveform. Its held signed errors were 1.0407 and 1.0206 times silence, even though its eight-band errors decreased to 12.14 and 11.08 dB. All four tests did better at the native word than at either one-word displacement. Band energy, phase and whole-word coverage measure different properties. [Forecast and input hashes](seal.json) · [Validator](validate.py)

With the KSS and FLEURS authored-IQ fixtures, the saved Edogawa single-IQ delivery, and the parent experiment's sealed Edogawa partial words, run from this directory.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B validate.py forecast
python -B validate.py score
```
