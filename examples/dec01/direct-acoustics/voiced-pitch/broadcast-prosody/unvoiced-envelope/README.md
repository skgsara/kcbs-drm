# Spectral envelope during directly signalled unvoiced speech

The received codec fields improved the estimated consonant-band energy ratios on studio speech and the November 28 broadcast. The signed edit changed primary broadcast eSTOI by **−0.00040 and +0.00015**, below the registered improvement of +0.005. This is an acoustic measurement on words carrying the unvoiced FEC class. Broadcast phonemes and intelligibility remain unverified. [Protocol](protocol.md) · [Held results](results.json)

The receiver can read the exact GENERIC FEC class from octet 6. We evaluated class zero on words outside both preceding harmonic schedules. A donor-fitted model estimates five spectral bands relative to the 300–1,500 Hz band from the observed innovation-energy, adaptive and innovation gain constraints, LSF interpolation weights, mode and local time context. A phase-preserving filter applies a quarter of the predicted band correction on the existing baseline waveform. A rotation control applies the same profiles at other eligible times.

| Held source | Dry unvoiced words | Baseline band-ratio error | Received correction | Rotated correction | eSTOI change |
| --- | ---: | ---: | ---: | ---: | ---: |
| KSS, 32 readings | 1,539 | 7.74 dB | 7.34 dB | 7.40 dB | +0.00048 median |
| FLEURS, 24 readings | 3,171 | 10.47 dB | 9.94 dB | 9.98 dB | +0.00046 median |
| November 28, 57–76 s | 237 | 8.50 dB | 7.63 dB | 7.82 dB | −0.00040 |
| November 28, 95–114 s | 195 | 8.92 dB | 8.37 dB | 8.40 dB | +0.00015 |

The error is the median absolute difference in per-word band ratios, comparing five bands up to 10 kHz to stock speech and three bands up to 4.8 kHz to the independently recorded AM. The complete CF32 timeline supplied 2,039 eligible 20 ms words (40.78 s). Neither of the two separately held Korean cohorts contained a reading reaching eSTOI 0.60. [Frozen signed outputs](forecasts.json)

The sixteen donor recordings supplied 41,054 eligible words. In source-disjoint folds, the 2,703 corpus-annotated fricative words had a mean absolute error of 9.82 dB in the 3.3–4.8 kHz band compared with 15.36 dB for the donor-average prediction. The 3,073 annotated affricate words measured 8.93 versus 13.02 dB in that band. The other eight development speakers supplied 400 eligible annotated fricative and 238 affricate frames. The quarter-strength edit reduced median fricative band error for six speakers and affricate band error for all eight. On all 4,699 development words it reduced median error for all eight (median gain 0.62 dB) and lowered median eSTOI by 0.00014. No tested strength met both development criteria. The held tests use the preregistered exploratory quarter-strength setting. [Donor fit](training.json) · [Development measurements](selection.json)

From the repository root, use the existing Seoul, KSS, FLEURS, November 28 and 4 kHz harmonic playback caches and the previously frozen GENERIC calibration. The validation poisons every unreceived octet in each held projection, adds neighboring mode erasures, and checks native coordinates, phase-preserving sample changes and complete signed outputs. [Verification](verification.json)

```sh
p=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/unvoiced-envelope
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$p/train.py"
python -B "$p/select_strength.py"
python -B "$p/seal.py"
python -B "$p/evaluate_envelope.py"
python -B "$p/verify.py"
```
