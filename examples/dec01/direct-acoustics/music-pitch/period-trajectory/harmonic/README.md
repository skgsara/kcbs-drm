# Combining measured rhythm and estimated pitch in one waveform

On the November 27 recording, adding harmonic peaks to the seven-donor broadband estimate raised the percentage of measurable 20 ms frames with an audible repeat rate within one semitone of the CD from **7.2% to 49.7%**. Shifting the peaks by two seconds gave 15.4%. The mixture increased the full-band spectral error from **9.624 to 10.132 dB** on the historical reference. Across eight separate instruments or ensembles, median paired spectral error increased by 0.491 dB. The calibrated broadband receiver remains the better of these two estimates for full-spectrum music. [All source and timing comparisons](outcome.json)

The mixture used only two fixed forecasts from one IQ. It matched the energy in each band of the broadband estimate while adding harmonics of the estimated period. The independent 3205 and 6140 kHz IQs yielded identical signed samples. On the CD, correlation of pitch-class changes was −0.002, below the registered 0.15 threshold. [Method](protocol.md) · [Frozen waveform hashes](forecast.json)

From the repository root, prepare the original period and broadband forecasts and the separate comparison FLAC. The following commands write a fresh forecast and the scores and listening WAV alongside it.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/harmonic
out=work/period-harmonic
mkdir -p "$out"
OPENBLAS_NUM_THREADS=1 python -B "$study/render.py" "$out/forecast"
OPENBLAS_NUM_THREADS=1 python -B "$study/score_harmonic.py" "$out/forecast" "$out/outcome.json"
```
