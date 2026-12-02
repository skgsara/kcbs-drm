# Checking the proposed clock across the entire November 15 archive

The native start at file time **56,563.75 seconds** ranked first by the lower of the even- and odd-panel correlations for both signed receiver outputs. This search covered 1,631,885 complete 160-second placements across the 22 h 42 min archive. The same two profile waveforms derive from the same received words. The clock failed the prespecified confirmation criteria. [Full placement and permutation results](results.json) · [Frozen study design](protocol.md)

| Signed IQ output | Even / odd at 56,563.75 s | Global even / odd ranks | Independently best even / odd file times | Full-day ordered-chronology p |
| --- | ---: | ---: | ---: | ---: |
| Music | 0.176 / 0.164 | 2 / 4 | 64,551.35 / 47,487.65 s | 0.042 |
| Speech | 0.203 / 0.183 | 2 / 1 | 64,551.35 / 56,563.75 s | 0.030 |

The required probability was at most 0.01, and the independent even and odd maxima had to agree within 0.25 s. Twenty of 499 permuted music chronologies and 14 of 499 speech chronologies reached at least as high a whole-day joint maximum. For the known November 19 duet, even and odd panels independently found 3.95 s against the established 3.96 s position. Its shorter 40 s test had only 23 other panel orders and an odd-panel correlation of 0.138. This limits sensitivity even on a known programme. Random signals with a planted clock passed the search, and the unrelated and reordered controls failed. [Positive controls](control.json)

The continuous decoder read 981,050,880 mono samples at 12 kHz. Comparison with the canonical 400-second KST excerpt gave correlations above 0.99997 in all seven measured bands. Each full-day lookup equally weights four 20-second panels in each parity. Reception gaps are excluded at their native clocks. Run the three stages below from the repository root with the public archive acquired and the original signed queries sealed. [Archive identity and extraction check](archive.json) · [Source and standalone commands](../README.md)

```sh
study=examples/receiver-control/programme-listening/original-auditions/nov15-reference/full-day-acoustics/study.py
python -B "$study" control
python -B "$study" decode work/dec02-spectrum/original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a
python -B "$study" evaluate
```
