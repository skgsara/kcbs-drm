# Original 6140 kHz pilot spacing and additional programme coverage

Adjusting the 12 kHz IQ by its measured within-symbol pilot spacing recovered **245 additional complete 22-octet observations** from the original 316.53-second recording. Programme coverage rose from **190.24 to 195.14 seconds**. Both new receiver configurations identified the A00002 service. Verification covered the transmitted packet and data-unit checks and the complete native bodies. The adjustment filled eleven separate gaps or parts of gaps. The two longest additions each last 1.20 seconds. [Signed 12-second music passage including one of the additions](../delivery/original-6140/6140-restored-music-12s.flac) · [Complete native and signed-music reference](../delivery/original-6140/reference.json)

| Whole-recording receiver union | Placed packets | Complete units | Complete groups | Complete 22-octet words |
| --- | ---: | ---: | ---: | ---: |
| Previous normal narrow-line receiver | 1,904 | 465 | 134 | 9,512 |
| Plus measured −450.945 ppm | 1,953 | 477 | 136 | 9,757 |
| Plus inverted +450.945 ppm alone | 1,911 | 467 | 134 | 9,549 |

The two new groups had counters 43,790,613 and 43,790,628. Each signed rate was tried in the same Wiener and linear-time receiver configurations. All four fresh repetitions reproduced the full MSC and FAC hashes. The nominal run reproduced its two earlier hashes. Both adjusted IQ conversions preserved sample zero and clipped zero components. Every packet added by the inverted sign was also recovered at the measured sign. Combining both signs reproduced all four transport archive hashes from the measured sign. No previously accepted packet, unit, group or directly observed octet changed. These counts concern reception of the transmitted observations. [Fixed native protocol](pilot-native.md) · [Per-arm wire coordinates and native receipts](pilot-native.json)

## Two distinct clock measurements

The frequency spacing between the DRM pilots at 750, 2250 and 3000 Hz measured −450.94 ppm in the early half and −452.70 ppm in the late half. The clock measured from the OFDM symbol repetition disagreed. A separate 40-second delayed-product measurement found a consistent cluster of at least three harmonics in windows starting at 0, 80 and 240 seconds. Their reported scales were −1165.80, −959.42 and −1430.40 ppm. The other four windows failed the agreement check. A fixed sample-rate model therefore leaves some of this file's timing unexplained. Dream's symbol synchronizer can reacquire boundaries while the rate-adjusted FFT input supplies additional valid packets. [Field spectra and displaced-lag controls](broadcast.json) · [Independent pilot survey](../wide/results.json)

Authored continuous signals with injected rates of +450, −450 and zero ppm reproduced their expected direction and magnitude. A varying second propagation path yielded −448.54 ppm for a −450 ppm source. Artificial 32-sample time jumps every two seconds changed the measured elapsed clock to +883.09 ppm. Requiring a unique cluster of at least three harmonics handled a fourth-harmonic outlier in the authored multipath example. The first run and the clarification are retained. [Registered spectral procedure](protocol.md) · [Controls](controls.json) · [First-run discrepancy](consensus.md)

The original signed stereo file contained no variable block repeated exactly back-to-back at lengths 8–1,024 complex samples, and no constant run lasting at least 16 samples. The detector agreed with exhaustive enumeration on three authored repeats, including a chunk-boundary repeat. This leaves other possible causes of the irregular symbol timing open. [Exact duplicate test](repeated-samples.md) · [All 6,979,584 original pairs checked](repeated-samples.json)

From the repository root, use the project Python environment and a temporary filesystem with space for the receiver passes.

```sh
study=examples/receiver-control/fade-recovery/sample-clock
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/guard-harmonics/measure.py" controls
python -B "$study/guard-harmonics/measure.py" broadcast
python -B "$study/guard-harmonics/repeated_samples.py"
python -B "$study/guard-harmonics/pilot_native.py"
python -B "$study/delivery/original-6140/reference.py"
```
