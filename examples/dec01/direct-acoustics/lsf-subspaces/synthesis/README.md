# Testing the low-LSF constraint on the signed speech waveform

The measured residual direction changed **143 of 48,000 native speech words** on sixteen held-out local radio transmissions. It improved the median error in the low-frequency spectral envelope relative to the released estimate on all four sources with at least ten observations. It beat both reversed polarity and displaced timing on just one of them. Paired eSTOI rose by 0.00044 across four source means. The registered threshold was 0.010. This trial provides no basis for changing the receiver’s speech estimate. [Preregistered test](protocol.md) · [Sealed inputs and outputs](sealed.json) · [Source-level measurements](results.json)

A past endpoint estimate is required to apply the signed relation to the current speech. The renderer estimates the two endpoints from 40 ms windows of the released contextual speech waveform. It moves the current estimate halfway towards the known residual subspace and applies a bounded magnitude correction to the original signed samples, with the original Fourier phase. It preserves duration, neutral words and zero samples. Comparators use the original waveform, the same measured subspace with opposite sign, and signed subspaces displaced among eligible times in the same programme. All sixty-four waveforms were frozen before stock comparison. [Transformation](render.py) · [Forecast procedure](forecast.py) · [Offline scoring](score.py)

| Held-out programme with at least ten observations | Affected words | Envelope error, previous → matched | Polarity / displaced error | Whole eSTOI gain |
|---|---:|---:|---:|---:|
| 2018 address | 76 | 23.021 → 22.408 dB | 21.849 / 22.260 dB | +0.000031 |
| Seoul speaker s15 | 14 | 13.036 → 13.016 dB | 12.971 / 12.835 dB | −0.000032 |
| Snow report | 29 | 16.363 → 16.096 dB | 15.807 / 16.109 dB | −0.000088 |
| UN-floor speech | 10 | 10.047 → 10.023 dB | 10.223 / 10.087 dB | +0.000034 |

The error is the affected-frame median RMS difference in log mel-band amplitudes from 200 Hz to 3.5 kHz. The fixed block test found fifteen complete two-second blocks with at least three applied observations. Its median of within-source mean paired eSTOI gains relative to the released estimate was +0.000440, with a within-source block bootstrap interval of +0.000310 to +0.000778. The matched effect was +0.000151 versus sign reversal (−0.000159 to +0.000341) and +0.000227 versus displacement (+0.000066 to +0.000588). All arms preserved ineligible signed samples and the matched arm introduced zero additional clipping. [All arms, including zero-coverage programmes](results.json)

The complete November 28 speech recording and November 27 CD-matched recording have zero applicable signed AUDIO AR fields. Their fixed paired evaluation windows are therefore identical to the released waveform for this treatment. The original 6140 kHz recording has 57 applicable signed fields out of 9,332 singly observed mode words. The corresponding 3205 kHz count is zero of 7,902. The current acoustic experiment used separately authored open transmissions to evaluate the effect of rendering those fields. [Actual broadcast coverage](air-coverage.json) · [Stock quantizer and native physical field](../README.md)

For reproduction, first rebuild the public coefficient tables using the parent study's instructions, then run the forecaster into a fresh work directory and pass its complete seal SHA to the scorer. The source registry pins the existing local radio and baseline assets.

```sh
study=examples/dec01/direct-acoustics/lsf-subspaces/synthesis
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/forecast.py"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/score.py" \
  6661e7772dc2b13cd152f030bea284db34eaa0cdf6b209448d54a05dbbb25100 new-results.json
```
