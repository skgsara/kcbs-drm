# Fixing speech-excitation phase during waveform reconstruction

Keeping the receiver's pulse-driven spectral coefficients fixed during twelve phase-reconstruction iterations improved eSTOI on each of eight one-minute Korean interviews and the 150-second Hyun reading. The median paired gain on the interviews was **0.00413** against the packaged waveform estimator and **0.00376** against letting all phases change. Both fell below the prespecified 0.010 and 0.005 requirements. The receiver continues to use its original synthesis. [Protocol](protocol.md) · [Complete, first-half and second-half scores](results.json)

| Source | Packaged estimator | Free phase | Fixed pulse-driven coefficients |
|---|---:|---:|---:|
| Hyun | 0.32274 | 0.32374 | 0.32751 |
| Seoul s05 | 0.25595 | 0.25223 | 0.25940 |
| Seoul s10 | 0.30787 | 0.30691 | 0.31225 |
| Seoul s15 | 0.32304 | 0.32839 | 0.32824 |
| Seoul s20 | 0.34800 | 0.35014 | 0.35101 |
| Seoul s25 | 0.29922 | 0.30125 | 0.30334 |
| Seoul s30 | 0.31523 | 0.31640 | 0.32061 |
| Seoul s35 | 0.29252 | 0.29109 | 0.29441 |
| Seoul s40 | 0.34106 | 0.33928 | 0.34521 |

The eight interview medians were 0.31155, 0.31165 and 0.31643. All nine candidate outputs met the ±6 dB level and <1% clipping limits. The released estimator supplied the low-frequency carrier wherever the received speech excitation supported it. The study kept its exact complex coefficients at those time-frequency positions, including their estimated spectral level. Every source retained the same initial bin magnitudes, 20 ms clock and fixed gain. The previous nine PCM files reproduced byte for byte before any target scoring. [Implementation](run.py) · [Source fixtures, coefficients and original calibrated results](../waveform-speech-objective/level-calibration/README.md)

From the repository root, reproduce the referenced speech inputs, then run the commands below. The first step renders all 27 forecasts. The second reads the stock references at the same sample coordinates.

```sh
study=examples/dec01/direct-acoustics/pulse-anchored-phase
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/run.py" seal
python -B "$study/run.py" score
cmp "$study/results.json" work/dec02-spectrum/pulse-anchored-phase/results.json
```
