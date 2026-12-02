# Received excitation establishes the timing of a 6140 kHz waveform estimate

The positions and signs of excitation pulses in the 6140 kHz IQ located the same broadcast passage in an independently received 6100 kHz AM signal. The first 19 seconds gave a correction of **−326 samples at 12.8 kHz** to the published coarse offset of −5.26 seconds. The next 19 seconds independently gave −324 samples. The difference was **0.156 ms**. These offsets include the group delays in the transmitter, codec and both reception paths. [Protocol](protocol.md) · [Timing results](result.json)

| Broadcast portion | Words with pulses | Peak envelope | Strongest of 99 exact-mode shuffle maxima |
|---|---:|---:|---:|
| First 19 s | 669 | 0.0613 | 0.0147 |
| Following 19 s | 677 | 0.0670 | 0.0152 |

The time estimator accepted all eight separately transmitted Seoul speakers, with injected delays, modest clock drift, phase distortion and 15 dB noise. Across all 16 calibration halves the largest error was 3.94 core samples (0.31 ms). The new measure averages the magnitudes of the analytic correlation across four pieces of each half. A prior calibration that required one signed extremum to retain the same polarity failed before it reached the AM recording. [Earlier signed test](../pulse-timing/README.md)

For waveform scoring, both received halves were kept separate. Only the first half set the timing, and the next 950 consecutive words supplied the waveform under test. Applying the same first-half correction to the playback PCM16 from the bundled receiver yielded **0.195 eSTOI** against AM. Circularly shifting the AM by five seconds gave **−0.014**. All 608,000 scored samples came from the 6140 kHz IQ and frozen model. The separate AM was opened by the scorer after the receiver wrote the WAV. The 0.60 speech target and intelligible programme words remain unverified. [Waveform registration](protocol-compiled-wave.md) · [Receiver PCM scores](receiver.json)

| IQ-only estimator | eSTOI vs aligned AM | eSTOI vs shifted AM |
|---|---:|---:|
| Bundled calibrated speech model, delivered PCM16 | **0.1949** | −0.0138 |
| Earlier speech model with received pulse carrier | 0.1532 | −0.0026 |
| Earlier bands with seeded noise phase | 0.1461 | −0.0004 |

The observation concerns one previously selected 38-second passage. The independent receiver has a shortwave channel and its own audio processing. This comparison establishes that the DRM estimate follows the programme, including on the held-out half. It supplies no ground-truth transcription.

## Reproduce

Prepare the paired captures, native 6140 kHz projection, historical donor model and 6100 kHz AM using the [parent study](../README.md). The timing controls also use the eight full Seoul authored-IQ projections and original PCM. From the repository root, choose fresh output paths.

```sh
p=examples/dec01/direct-acoustics/simulcast-validation/pulse-envelope
w=work/dec02-spectrum/simulcast-validation
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$p/measure.py" work/repeated-pulse-envelope.json
python -B scripts/receive_drm_iq.py "$w/6140-iq.wav" work/nov28-estimate --estimate-speech
python -B "$p/score_receiver.py" work/nov28-estimate "$w/comparison/6100.wav" work/repeated-score.json --clip work/6140-estimated-19s.wav
cmp work/repeated-pulse-envelope.json "$p/result.json"
cmp work/repeated-score.json "$p/receiver.json"
```
