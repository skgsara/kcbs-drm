# Testing for a correctable I/Q image in KCBS recordings

None of 20 broadcast IQs qualified for a static image correction. Across 1,432 two-second measurements, 662 windows had at least two matching DRM pilot offsets. Four recordings had enough observations of all three pilots in both halves. All four failed to predict the mirror consistently on independent pilots and times. The remaining 16 lacked enough pilot observations for the registered test. [Registered criteria](protocol.md) · [All measurements](result.json)

| Original IQ | Two-pilot windows / surveyed | Estimated image amplitude | 95% block-bootstrap radius | Held-out result |
| --- | ---: | ---: | ---: | --- |
| 3205 kHz, November 15 | 43 / 99 | 0.0576 | 0.0560 | The 750 Hz pilot qualified only three times in each half. |
| 6140 kHz | 128 / 128 | 0.00651 | 0.01161 | Four of six held-out corrections increased mirror energy. The other two reduced it by 0.6% and 2.0%, below the 10% threshold. |
| Member 3205 kHz, 22:48 | 58 / 128 | 0.0296 | 0.0578 | The 750 Hz pilot qualified six and five times in the two halves. |

The estimate is the amplitude of a conjugated copy of the original complex waveform relative to the main signal. An approximate 95% bootstrap radius describes variation of the fitted complex coefficient. On the original 6140 kHz recording a mirror displaced by 5 Hz gave a larger fitted magnitude, 0.00737, than the exact mirror. The three March 16 Daegu captures gave fitted magnitudes from 0.00230 to 0.00429. Each also failed the independent prediction.

The synthetic detector check recovered an injected coefficient of 0.040 + 0.030i as 0.04005 + 0.03000i. The worst of its six independent predictions removed 99.44% of mirror energy. The clean signal, unrelated interferers at the correct negative frequencies, pilot-dependent phases, a phase reversal between halves and mirrors around the wrong center frequency all failed. [Synthetic signals](controls.py)

A separate sensitivity check injected copies into the actual original IQs in memory. With an image of amplitude 0.20 added to the 6140 kHz IQ, the detector measured 0.1969 and every independent prediction removed at least 65.9% of mirror energy. A 0.05 image gave 0.0447 and failed the held-out threshold. On the original 3205 kHz IQ even the 0.20 injection left too few 750 Hz observations. These recordings constrain strong stationary leakage to different degrees. The measured evidence supplied no correction coefficient for a native packet replay. [Injection code](injection.py) · [Measurements on the two actual RF backgrounds](injections.json)

The survey uses the original ADC clock and tests each true negative frequency, including the measured carrier offset. Each [complex-pilot row](complex-pilots.npz) records a native two-second block index, nominal pilot frequency, measured offset, positive-frequency projection, true negative projection and both displaced negative projections. Source files and hashes follow the [17-recording transfer inventory](../narrow-lines/transfer/sources.json) and the [single-input listening receipts](../narrow-lines/listener/README.md). With those inputs and the member recording prepared, run the scripts from the repository root.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B examples/receiver-control/fade-recovery/iq-image/survey.py
python -B examples/receiver-control/fade-recovery/iq-image/injection.py
```
