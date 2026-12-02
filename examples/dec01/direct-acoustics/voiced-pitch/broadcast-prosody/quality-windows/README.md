# Local speech quality on November 28

**None of the 37 predefined two-second excerpts reached 0.60 eSTOI against either AM sideband.** The highest-scoring excerpt, 42–44 seconds into the 6140 kHz IQ recording, scored 0.400 against the lower sideband and 0.405 against the upper. Both estimates used the established native clock. The sidebands themselves scored 0.979 against one another in that excerpt. [Registered test](protocol.md) · [Paired scores for every excerpt](results.json)

| Native interval | Complete two-second excerpts | Qualified excerpts | Whole-interval lower / upper eSTOI | Qualified two-second eSTOI, smaller side |
| --- | ---: | ---: | ---: | ---: |
| 6–12 s | 3 | 1 | .261 / .265 | .266 |
| 38–51 s | 6 | 2 | .273 / .281 | .328–.400 |
| 54–57 s | 1 | 1 | .290 / .307 | .314 |
| 57–76 s | 9 | 3 | .308 / .303 | .264–.315 |
| 76–95 s | 9 | 2 | .273 / .288 | .267–.313 |
| 95–114 s | 9 | 0 | .260 / .261 | — |

The excerpts covered 74 of 79 seconds in the six independently timed intervals. The five remaining seconds were incomplete tails. The receiver recovered all 3,700 native 20 ms words within the excerpts. Its signed speech WAV reproduced the clean single-IQ replay, and the native mask agreed with the observed words in the physical projection. The separate 6100 kHz AM IQ supplied the two scoring references. Both sidebands come from that one AM recording. The clean receiver reported zero verified complete EVS words. [Native mask and signed PCM seals](query.json) · [Clean receiver provenance](../clean-speech.json)

**Nine excerpts qualified**, covering 18 seconds. The smaller of their two scores ranged from 0.264 to 0.400, with a median of 0.313. Across all 37 the range was 0.020–0.400 and the median was 0.264. An excerpt required 75 of 100 cells to be active simultaneously in the receiver and both AM branches. Activity was measured by RMS level and could include sounds other than speech. A total of 2,433 of 3,700 cells were jointly active. All 28 excluded excerpts fell below the activity cutoff. One of those, 88–90 s, also failed the sideband agreement check and had zero jointly active cells. All 74 sideband self-comparisons scored 1.000. These coverage figures apply to the registered excerpts. [Activity levels and all unfiltered scores](results.json)

**The receiver carried measurable speech timing below the intelligibility threshold.** All 37 aligned comparisons scored above the same excerpts displaced by both +5 and +10 s. The largest displaced smaller-side scores were 0.110 and 0.127 respectively. None of the 74 fixed displacements reached 0.60, and none met the joint-activity cutoff. Among all 1,332 possible off-clock pairings of distinct registered excerpts, 17 qualified and their maximum was 0.111. Even with the activity and agreement gates removed the off-clock maximum was 0.157. [Full two-sideband comparison matrix](matrix.npz)

Of the 499 registered fixed-point-free permutations, 214 contained at least one eligible pairing. The observed 0.400 exceeded all 214 control maxima. The registered family-wise frequency was 0.002 (0/499 exceedances, exact 95% interval 0–0.0074). Restricting to the 214 nonempty controls gives 0.0047 (0/214, interval 0–0.0171). The other 285 controls had no eligible placement. No excerpt triggered the registered blind speech-readback check. This study established zero two-second crossings among the nine qualified excerpts and zero among all 37 tested. [Permutation maxima and denominators](results.json)

## Reproduction

From the repository root, use the project's signal-processing Python environment. The verifier checks all six whole-interval lower-sideband scores and upper/lower agreement against the earlier signed-waveform measurement to an absolute tolerance of 1e-10. [Independent parent comparison](../envelope-diagnostic/results.json)

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/quality-windows
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/freeze.py"
python -B "$study/score.py"
python -B "$study/verify.py"
```
