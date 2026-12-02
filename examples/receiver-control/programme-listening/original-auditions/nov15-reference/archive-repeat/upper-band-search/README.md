# The first 20 seconds carry upper-band timing evidence at both archive candidates

The original November 15 IQ contained 152 fully measured three-band FD-BWE vectors in its first 20 seconds. Their ordered changes agreed locally with the repeated archive passage, but the physical measurements did **not independently identify it in the full day**. Across 4,086,712 common starts, the strongest even-panel and odd-panel matches occurred at very different times. Of 199 shuffled panel chronologies searched across that same day, 97 had a joint maximum at least as high as the genuine chronology (p = 0.490). [Registered test](protocol.md) · [Winning placements, displaced controls, panel coverage and null maxima](results.json)

| Archive clock, seconds | Even-panel correlation | Odd-panel correlation | Joint placements strictly better | Fixed-clock triplet shuffle p |
| --- | ---: | ---: | ---: | ---: |
| Previously nominated A, 64,551.350 | 0.378 | 0.172 | 15,215 | 0.002 |
| Previously nominated B, 56,563.750 | 0.264 | 0.235 | 1,081 | 0.002 |
| Independent best even clock, 22,084.770 | 0.498 | −0.200 | — | — |
| Independent best odd clock, 81,681.230 | 0.160 | 0.488 | — | — |
| Independent best joint clock, 62,337.430 | 0.351 | 0.389 | 0 | — |

The joint score is the smaller parity correlation. The true day-wide maximum, 0.351, was close to the median shuffled maximum of 0.350. The exact 95% interval for the surrogate exceedance rate was 0.416–0.559. At A the held odd score fell below 0.20. At B the even score exceeded the −20 s displaced control by only 0.010, below the 0.05 margin. Moving A and B forward by an unrelated 311 s produced even/odd correlations of −0.143/−0.127 and 0.037/0.086 respectively. The same two independently labelled copies of the opening appear in the archive. [Archive-only repeat](../README.md)

The IQ receiver had support on 990 of the 1,000 native words. Four even 2 s panels contributed 65 measured RF words and five odd panels contributed 87. The 12–14 s panel had no directly measurable triplet. At A, 151 of 152 matching reference windows had energy above −100 dBFS in at least one of the three bands (6.15–6.55, 7.15–7.55 and 8.15–8.55 kHz). At B all 152 did. Only 3,293 of 4,087,711 whole-day windows fell to the floor in all three bands. Across the 152 RF words, per-band raw Spearman correlations were 0.604, 0.489 and −0.023 at A and 0.588, 0.509 and −0.027 at B. Removing the shared level within each word gave mean relative-band rank correlations of 0.292 and 0.322.

The separate 20–30 s comparison used 232 complete triplets on 500 received native words. At A its even/odd correlations were 0.027/−0.074, and at B they were 0.050/−0.002. Upper-band agreement at the nominated clocks was confined to the first 20 seconds. It remains insufficient for independent archive identification or an intelligibility result.

An intact 60 s EVS stock recording supplied the calibration. Before opening the archive, the same receiver and scan recovered the correct 0 s position independently on the even, odd and joint conditions. The parity correlations were 0.538 and 0.651. None of 199 shuffled whole-reference maxima equalled the ordered maximum. The true clock correlations reproduced direct single-placement calculations. [Stock control](control.json)

The offline extractor streamed the checksum-verified original and retained a 49,052,660-byte array of three powers per word. A lost terminal connection interrupted the run. Before continuing at word 2,048,000, a fresh decode reproduced all three float32 powers across 2,048 previously extracted words exactly. The final receipt includes the archive hash, energy hash, sample grid and overlap. [Energy receipt](energy-seal.json)

Run from this directory with the original high-band queries, s05 control and verified daily archive available. The default extraction reproduces the whole array continuously from the original file.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python search.py
python extract.py
python evaluate.py
```
