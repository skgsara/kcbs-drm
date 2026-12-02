# Checkpoint for the November 15 direct-energy day search

The complete independently archived station day was decoded and reduced to 4,087,712 20 ms speech-band levels (81,754.24 s). The temporary float32 table occupied 16,350,976 bytes. Its SHA-256 is recorded for deterministic replay. [Archive and level receipt](cache.json)

The original native projection supplied 3,118 directly observed ACELP excitation-energy words out of 9,840. Seven of eleven frozen prospective intervals have enough received words across both discovery and held blocks. Both known late calibration intervals also qualify for scoring. The first 30 s supply 918 observations, with 375 discovery words and 376 held words after the guard. There are no measured words from 30 through 80 s. The exact counts follow. [Protocol and acceptance criteria](protocol.md)

| Native seconds | Direct energy words | Guarded discovery / held | Eligible |
| --- | ---: | ---: | --- |
| 0–15 | 546 | 227 / 212 | Yes |
| 15–30 | 372 | 164 / 148 | Yes |
| 0–30 | 918 | 375 / 376 | Yes |
| 30–50 | 0 | 0 / 0 | No |
| 50–70 | 0 | 0 / 0 | No |
| 70–90 | 72 | 34 / 26 | No |
| 90–110 | 10 | 5 / 5 | No |
| 110–130 | 130 | 51 / 60 | Yes |
| 130–149.16 | 301 | 135 / 119 | Yes |
| 149.16–169.16 | 696 | 268 / 289 | Yes |
| 169.16–179.16, calibration | 391 | 156 / 150 | Yes |
| 179.16–187.16, calibration | 288 | 103 / 124 | Yes |
| 187.16–196.80 | 312 | 142 / 95 | Yes |

The FFT and direct correlation implementations agreed on a synthetic reference at four positions, including an FFT block boundary. The unpermuted maximum across 32 training nominations agreed with the held curve. A check at the already nominated late programme clock found 17 and 13 directly observed midframe pitches and zero 100-cent hits in both raw and whitened references. This limits the pitch test's sensitivity on those intervals. As a separately registered check, directly encoded joint pitch gain correlated with clean acoustic periodicity in independent speaker controls s05, s10 and s15 (0.279, 0.261 and 0.188); margins over the strongest different speaker were 0.258, 0.292 and 0.171. [Pitch check](corroborate.py) · [Supplemental gain protocol](gain-protocol.md)

**No prospective full-day placement or additional programme claim was verified before the requested stop.** The cache-building invocation completed. The end-to-end invocation was interrupted while recreating that temporary RAM table in the scoring process. Full-day search, multiple-testing correction and corroboration on its nominations remain pending. The replay below rebuilds the signed RAM cache, performs the search and checks direct pitch; the second command runs the supplemental joint-gain check on the resulting fixed nominations. Both commands use the existing local station recording and received fields.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B run.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B gains.py
```
