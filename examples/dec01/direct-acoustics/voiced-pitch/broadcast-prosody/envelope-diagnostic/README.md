# Which parts of the received speech need more accurate spectral levels?

The signed IQ speech carrier has enough structure to reach the 0.60 eSTOI criterion on the main broadcast intervals **when given 15 time-aligned band levels from the upper AM sideband**. This offline diagnostic deliberately uses a second recording. Production speech continues to score 0.303 and 0.258 against the project’s usual reference.

The test altered only the receiver waveform’s spectral magnitude from 100 to 3,400 Hz, preserving its complex phase. It scored against the independently demodulated lower sideband of the same AM recording. That choice gives slightly different baseline values than the project’s ordinary AM demodulator.

| November 28 DRM time | IQ baseline | Guide only on pitched words | Guide on remaining words | All words guided | Guide shifted five seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 57–76 s | .308 | .407 | .479 | **.656** | .184 |
| 95–114 s | .260 | .346 | .429 | **.601** | .165 |

Applying the correct levels across all words produced 0.633–0.692 on the four additional intervals. Restricting the levels to either class alone fell below 0.60. The receipt includes all headroom factors, PCM peaks and zero rail counts. The larger gain on words outside the current harmonic treatment motivates estimating their low-frequency spectral levels from the same IQ. No reference-guided WAV enters a listener or the listening examples. [Registration](protocol.md) · [Six-interval results](results.json) · [Diagnostic code](diagnose.py)

A subsequent IQ-only estimator learned these gains from eight studio speakers. It improved 54 of 56 held-out readings, but its two main broadcast changes averaged only +0.0011 eSTOI. [Native features, studio scores and radio comparison](estimator/README.md)

Testing the true corrections at different resolutions put a number on the missing detail. Even with eight independent frequency corrections every 10 ms, the harder passage scored only 0.513–0.516. Giving all fifteen at 20 ms scored 0.563. At fifteen every 10 ms the two directions of the sideband comparison scored 0.60081 and 0.59959. [Full resolution grid and wrong-time controls](resolution/README.md)

Using 28 sixth-octave bands from the independent guide produced at least 0.634 on every passage in both directions with 10 ms updates. At 5 ms the range was 0.639–0.763. These scores quantify the benefit that a single-IQ estimator could gain by predicting finer spectral levels. [Band definitions and tests against both sidebands](fine-resolution/README.md)
