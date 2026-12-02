# Does learned cross-band speech-envelope modulation improve the listener?

On the November 28 6140 kHz IQ, the correction reduced speech eSTOI from **0.27032 to 0.26968** at 57–76 seconds and from **0.21459 to 0.21327** at 95–114 seconds. Both estimates stayed well below the roadmap target of 0.60. On four additional confirmed broadcast intervals totaling 41 seconds, duration-weighted eSTOI fell from **0.25021 to 0.24515**. Only the three-second 54–57 interval improved. The released receiver continues to use the original protected speech waveform. [Registered primary method](protocol.md) · [All scores](result.json) · [Separately registered on-air check](transfer-check.md) · [Four independent intervals](transfer-check.json)

The model learned the differences between the received and full-stock modulation spectra over 480 seconds of eight Seoul interview voices. It used 19 acoustic frequency bands and five modulation-rate ranges. The test filter operated on the received signed waveform alone. The eight training speakers, 32 KSS readings, 24 FLEURS readings, eight Common Voice speakers and real radio were kept in their declared roles. SHA-256 hashes bound every held-out and broadcast waveform before the scoring program opened the references. No forecast sample reached the safety limiter. [Fit and waveform hashes](sealed.json) · [Waveform transform](modulation.py)

| Controlled speech material | Mean change in eSTOI | Median paired change | Readings or speakers improved |
|---|---:|---:|---:|
| KSS | −0.00037 | +0.00043 | 17/32 |
| FLEURS | +0.00134 | +0.00295 | 14/24 |
| Common Voice | −0.00272 | −0.00192 | 1/8 |

On both primary radio passages, the contemporaneous correction outscored the same correction reversed in time. It missed the quality threshold against the original listener on both. No held item met 0.60. The independent four-passage result also missed the required three improvements.

Use the existing [protected speech corpus forecasts](../waveform-objective/headroom/README.md), stock EVS decoder and project Python environment. The fit uses no on-air audio. Each scoring command verifies the archived inputs and signed forecast files.

```sh
d=examples/dec01/direct-acoustics/contextual-speech/modulation-transfer
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/forecast.py"
python -B "$d/evaluate.py"
python -B "$d/transfer_check.py"
cmp "$d/result.json" work/dec02-spectrum/modulation-transfer/result.json
cmp "$d/transfer-check.json" work/dec02-spectrum/modulation-transfer/transfer-check.json
```
