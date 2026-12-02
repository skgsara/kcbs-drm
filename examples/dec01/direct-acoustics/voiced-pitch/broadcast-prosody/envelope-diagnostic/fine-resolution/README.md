# Which speech envelope details can the received carrier reproduce?

**The phase of the signed November 28 IQ speech estimate supported 0.639–0.763 eSTOI across all six passages when a separate AM recording supplied 28 sixth-octave levels every 5 ms.** Every passage passed 0.62 in both sideband directions, and the smallest advantage over a five-second displaced guide was 0.484. The IQ-only listener itself scored 0.260–0.308 across these sideband comparisons. Recovering accurate levels from the original IQ remains the missing step. [Frozen protocol](protocol.md) · [Scores and band definitions](results.json) · [Clean IQ-only provenance](../../clean-speech.json)

| November 28 IQ time | Upper guide, lower score | Lower guide, upper score | Five-second displaced guide, same directions |
| --- | ---: | ---: | ---: |
| 57–76 s | .692 | .687 | .173 / .176 |
| 95–114 s | .644 | .639 | .154 / .156 |
| 6–12 s | .678 | .693 | .157 / .148 |
| 38–51 s | .689 | .695 | .178 / .181 |
| 54–57 s | .756 | .763 | .173 / .172 |
| 76–95 s | .673 | .703 | .143 / .156 |

**Frequency detail mattered more than the extra time samples.** On a common 5 ms synthesis clock, refining 15 third-octave levels to 28 supported sixth-octave levels added 0.034–0.064 eSTOI across the 12 comparisons. Within the sixth-octave design, measuring the gains at every 5 ms center instead of interpolating alternate 10 ms centers added 0.005–0.008 in every comparison. The 10 ms update already put the weakest direction at 0.634. Each measurement used the same 40 ms Hann window. The 5 ms figure is the spacing of overlapping measurements.

| Magnitude information supplied | Update interval | Lowest eSTOI over 12 comparisons | Smallest advantage over displaced guide | Comparisons reaching .62 |
| --- | ---: | ---: | ---: | ---: |
| 15 thirds, original 10 ms synthesis | 10 ms | .59959 | .43172 | 10/12 |
| 15 thirds, common 5 ms synthesis | 10 ms | .59499 | .42561 | 10/12 |
| 15 thirds | 5 ms | .59978 | .43234 | 10/12 |
| 28 sixths | 10 ms | .63409 | .47667 | 12/12 |
| 28 sixths | 5 ms | .63944 | .48382 | 12/12 |
| 123 FFT-bin levels through 3,175 Hz | 10 ms | .62374 | .47121 | 12/12 |
| 123 FFT-bin levels through 3,175 Hz | 5 ms | .62927 | .47905 | 12/12 |
| 131 FFT-bin levels through 3,375 Hz | 10 ms | .63294 | .48302 | 12/12 |
| 131 FFT-bin levels through 3,375 Hz | 5 ms | .63885 | .49136 | 12/12 |
| 75% of each 123-bin dB correction | 5 ms | .55892 | .36012 | 2/12 |
| Full third-octave correction plus half the fine-bin difference | 5 ms | .62335 | .46175 | 12/12 |

Using 123 individual FFT bins gave lower scores than the sixth-octave averages in all 12 comparisons. Extending the single-bin inputs to 3,375 Hz improved all 12. The nominal band grids share center limits, although their edge bands pool different ranges of guide energy. The 140.31 Hz sixth-octave band contained no 25 Hz FFT bin and its correction was interpolated between supported neighbors. The input covered 125–3,350 Hz in the sixth-octave design and 125–3,550 Hz in the original third-octave design. Every arm changed the same 131 output bins lying strictly between 100 and 3,400 Hz. Correlation between neighboring windowed bins and the different averaging widths limit any inference about how many independent transmitted values a decoder needs. [Band membership and per-passage midpoint offsets](results.json)

All 3,950 native 20 ms words in these six passages were observed. Every transformation multiplied the original complex spectrum by positive real gains. Phase error before synthesis stayed below 1.6 × 10⁻¹⁶ radians and the spectrum outside the correction range remained identical. Overlap-add with unity gains reconstructed the signed original at both hops to the last rounded sample. The 264 temporary signed renders had zero rail samples and a largest absolute amplitude of 23,384. Both directions used different sideband demodulations of the same independent AM capture. Direct sideband-to-sideband eSTOI was 0.915–0.978. The demonstration uses AM magnitude guidance through the entire passage and measures the carrier with that extra information. It yields no new IQ-only audio or programme words. [Measured checks](results.json)

## Reproduction

Run from the repository root using the project's signal-processing Python environment. The verifier independently compares 16 shared upper/lower and displaced scores to the earlier 15-band study. They reproduced exactly. The score file contains metrics and band definitions. Both waveforms and corrected spectra stay in memory. [Numerical bridge](../resolution/results.json) · [Scorer](score.py) · [Verifier](verify.py)

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/fine-resolution
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/score.py"
python -B "$study/verify.py"
```
