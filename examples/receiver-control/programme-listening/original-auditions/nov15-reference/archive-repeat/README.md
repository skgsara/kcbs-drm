# The two archive candidates share their first 20 seconds

The November 15 archive repeats an active, acoustically varying passage at **64,551.350 s and 56,563.750 s** on its media clock. The first two disjoint 10 s blocks and their encompassing 20 s block passed the fixed-clock fingerprint and envelope criteria. Across the first 20 s, 389 of 4,480 valid fingerprint bits differed (0.0868), and the seven-band envelope correlation was 0.815. The best eligible controls had bit error 0.4382 and envelope correlation 0.0851. The two placements are 7,987.600 s apart. [Predeclared origins, control offsets and criteria](protocol.md) · [All interval and control measurements](results.json)

| Interval from each origin | Fingerprint errors / bits | Mean envelope correlation | Signed correlation at frozen time | Best diagnostic lag for B | Signed correlation at diagnostic lag | Fixed-clock decision |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0–10 s | 166 / 1,888 | 0.797 | −0.001 | −27 ms | 0.927 | Passed |
| 10–20 s | 167 / 1,888 | 0.830 | −0.015 | −27 ms | 0.921 | Passed |
| 20–30 s | 341 / 1,888 | 0.797 | −0.042 | −27 ms | 0.924 | Bit error 0.1806 exceeded 0.18 |
| 0–20 s | 389 / 4,480 | 0.815 | −0.008 | −27 ms | 0.925 | Passed |
| 20–40 s | 1,592 / 4,480 | 0.713 | −0.032 | −27 ms | 0.719 | Bit error 0.3554 exceeded 0.18 |

Both 10 s halves of the confirmed repeat contained 59 distinct non-silent fingerprint codes in 59 evaluated pairs. The reference sections remained above the joint activity threshold in 90% and 96% of their 50 ms cells. A separate wrong origin 311 s later gave bit error 0.4670, envelope correlation 0.0851 and signed correlation −0.0005 on the first 20 s. The consistent −324-sample diagnostic lag explains why the exact-time sample correlation is low. The registered repeat decision used the original fixed times.

All 196.8 s were included. Nineteen of twenty 10 s intervals met the activity and fingerprint coverage requirements, as did all ten 20 s intervals including their tails. From 30 s onward, each eligible 10 s panel had bit error at least 0.443 and envelope correlation at most 0.104. The archive therefore supplies two copies of the same short passage as candidates for the original IQ comparison. The repeated reference limits the independence of those candidates. Establishing which content the radio carried still requires a match supported by the received IQ.

The scorer reads the checksum-verified complete archive and the earlier sealed continuous algorithm-1 codes. It performs no IQ decoding or waveform retiming. With those local study inputs available, run the following from this directory. [Full-archive fingerprint receipt](../full-day-fingerprint/profile-seal.json)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python compare.py
```
