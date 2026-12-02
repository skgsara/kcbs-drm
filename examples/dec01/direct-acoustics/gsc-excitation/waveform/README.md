# Waveform transfer from received noisy AUDIO excitation

On two authored IQ transmissions of public Seoul audio, the direct GSC estimator reduced 250–2800 Hz waveform spectral error from **16.83 to 10.75 dB** over 43 natural runs. Shuffling the received GSC observations within each recording and exact mode produced 12.74 dB. Both IQ variants produced identical output samples. The longest continuous source run was 0.84 seconds, inside an interval marked as interviewer audio without a lexical transcription. Across the full open corpus, no continuous run met the one-second eSTOI threshold. Speech intelligibility remains unmeasured. [Authored IQ waveform scores](rf-waveform-result.json) · [RF validation and fingerprints](rf/) · [Coverage census](coverage.json)

## Natural speech-source comparisons

The estimator combines four pitch intervals, three gain pairs, three known signed pulses, received excitation energy and eight relative GSC band targets. It learns a correction to the registered 32-band speech predictor from separate speech corpora. Subframe pitch and excitation drive a phase carrier. The baseline is the earlier Korean-holdout Ridge fit on the three English A1 readings; those three recordings contain zero eligible noisy AUDIO frames. Each evaluation excludes its entire target cohort from the GSC fit. These are internal development comparisons. [Registered protocol](protocol.md) · [Estimation and metrics](evaluate.py) · [Carrier](render.py)

| Held-out cohort | Runs ≥200 ms | Interior frames | Original model | Ordered GSC | Shuffled GSC | Reference bands with ordered carrier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Seoul conversations | 43 | 559 | 16.81 | **10.73** | 12.73 | 7.73 |
| Korean FLEURS readings | 20 | 270 | 17.68 | **9.91** | 10.78 | 7.63 |
| RAVDESS performances | 2 | 32 | 10.63 | **8.95** | 9.41 | 7.51 |
| A1 Korean reading | 2 | 21 | 20.58 | **11.84** | 10.84 | 7.49 |

Values are mean per-frame log-spectral distances in dB on the rendered waveform; lower is better. The distance of reference PCM to itself is 0 dB for every cohort. The last column uses true clean spectra solely for a diagnostic rendering. Matched GSC timing helped Seoul and FLEURS most strongly. On A1 the shuffled control beat the ordered rendering by 1.00 dB. RAVDESS and A1 had only two qualifying short runs each. The additional donor calibration and directly observed excitation were tested together; this comparison measures their combined effect. [Exact scores, donor cohorts and level correlations](result.json)

On authored IQ, genuine gaps in speech-source coordinates separate the test runs. Both RF variants carry the same direct signal with independent authored fillers. The estimator uses received words only. It repeats the nearest available context frame at each run edge because the fixture transmits only noisy AUDIO slots. The full-history stock decoded PCM enters scoring after synthesis. In the RF test, frame RMS level correlation increased from −0.276 to 0.588, versus 0.119 after shuffling. [Authored RF waveform protocol](rf-waveform-protocol.md) · [Scorer](rf_waveform.py)

## Available programme material

Across 720 recordings and 396,027 frames, the open census found 6,181 eligible frames in 2,209 separate runs. The three unrelated A1 music recordings supplied zero. Six runs across four recordings reached 0.5 s. The four Seoul stretches contained three official vocal-noise intervals and one interviewer interval. Neither longest Seoul run contained a strongly periodic 40 ms reference window. The 0.62 s FLEURS and 0.50 s RAVDESS stretches had median frame RMS of −44.11 and −56.95 dBFS, with zero strongly periodic windows. Clip-level speech labels do not establish the words spoken on these particular frames. [Measured activity, periodicity, coordinates and timing annotations](coverage.json)

The 6140 kHz broadcast projection has one 1.58 s uninterrupted relative-band run. The development sources did not supply the five one-second runs on independent speakers and cohorts required by the predeclared transfer gate. No broadcast waveform was produced. [Broadcast run ledger](../../gsc-bands/pcm-check/) · [Gate](protocol.md)

## Reproduction

The fixed spectral and carrier checks require the locally prepared stock EVS inputs and the two training manifests used by the earlier studies. The RF waveform check additionally requires the output from the [authored RF fixture](rf/). Run from the repository root with the project Python dependencies and one BLAS thread.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/dec01/direct-acoustics/gsc-excitation/waveform/test_render.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/dec01/direct-acoustics/gsc-excitation/waveform/evaluate.py /tmp/gsc-waveform.json
cmp /tmp/gsc-waveform.json examples/dec01/direct-acoustics/gsc-excitation/waveform/result.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/dec01/direct-acoustics/gsc-excitation/waveform/rf_waveform.py /tmp/gsc-iq-waveform.json
cmp /tmp/gsc-iq-waveform.json examples/dec01/direct-acoustics/gsc-excitation/waveform/rf-waveform-result.json
```

The carrier’s first implementation also applied residual noise on observed tracks. The figures here use the corrected implementation, which preserves their complete signed sample vectors and distributes the same residual noise energy across the unobserved tracks. The unit test checks those signed tracks directly. [Regression test](test_render.py)
