# Training on one broadcast and testing the other

A 15-band speech correction trained on November 28 and applied to the **original November 15 IQ** improved the conditional scores on both consecutive eight-second passages. The experimental receiver used the graph-free bundled-pitch carrier on both dates. Its training inputs were the November 28 DRM fields, their signed listening estimate and a simultaneously received analogue reference. November 15 supplied only the frozen IQ-derived carrier and public EVS fields at inference. [Training and signed forecast hashes](forecasts.json) · [Registration](protocol.md)

| Native November 15 time | Signed receiver | Time-varying correction | Full correction | Shuffled time-varying control |
| --- | ---: | ---: | ---: | ---: |
| 169.16–177.16 s | 0.33374 | 0.34029 | 0.34265 | 0.33405 |
| 177.16–185.16 s | 0.34021 | 0.34983 | 0.35052 | 0.33949 |
| All 18 seconds | 0.32924 | 0.33731 | 0.33927 | 0.32941 |

The primary time-varying correction gained 0.00807 over the full 18 seconds. The registered transfer gate required 0.010. The secondary full correction gained 0.01003. The two timed word readers supplied no verified original-IQ words. These are conditional eSTOI scores against an independently located archival programme passage. [Matched audio, displaced times and coverage](results.json) · [Open word verification](../late-programme/README.md)

On the held November 28 57–76 and 95–114 s calibration passages, the time-varying correction raised eSTOI from 0.3094 and 0.2607 to 0.3255 and 0.2732. Each calibration waveform used weights fitted to other contiguous regions of that broadcast, with a half-second gap around each excluded boundary. The independently applied November 15 weights then used all six November 28 calibration passages. [Earlier station-carrier calibration](../../../../../../dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/station-transfer/broadcast-fit/README.md)

From the repository root, run the study in single-threaded BLAS, using the pinned public IQ baselines and archived data identified in the receipt.

```sh
study=examples/receiver-control/programme-listening/original-auditions/article/alternate-air/cross-date-speech
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/forecast.py"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/score.py"
```
