# Seven additional broadcast receptions with missing packets

**179 additional 16-byte literal text blocks yielded zero complete text records** in either the strict or extended KCBS grammar. The seven recordings each had gaps covering more than 5% of the interval between the first and last received terminal packet. The largest gain was on the 29:43 November 27 recording, where 128 extra terminal packets exposed 606 possible record starts. [Protocol](protocol.md) · [Results and native recording hashes](results.json)

| Recording | Complete DUs / terminal span | Newly available terminal packets | Affected record starts | Verified fourth-packet wire observations |
| --- | ---: | ---: | ---: | ---: |
| November 19, 17:09:40 | 148 / 165 | 1 | 10 | 288 |
| November 19, 17:31:39 | 738 / 814 | 1 | 10 | 95 |
| November 27, 12:09:09 | 208 / 306 | 19 | 80 | 863 |
| November 27, 12:11:22 | 311 / 462 | 15 | 63 | 521 |
| November 27, 29:43 recording | 3,526 / 4,444 | 128 | 606 | 5,616 |
| November 27, 7L4IOU at counter 43,900,392 | 37 / 51 | 2 | 11 | 113 |
| November 28, Edogawa 6140 kHz | 317 / 442 | 13 | 44 | 417 |
| **Total** | | **179** | **824** | **7,913** |

The metadata comparison included 93 historical complete-unit certificates for the seven source paths, plus the chosen assemblies' complete DUs. Each of the 824 candidate starts could include a newly available terminal packet within the maximum possible ten-block record. Across these windows, 1,372 distinct received blocks had supporting MSC wire bytes, correct packet CRC and header, native counter/phase evidence and the A00002 FAC identity. Multiple demodulations of one IQ file may witness the same packet. The receipt lists every new coordinate and gives one digest per source over its ordered coordinate and tail-byte pairs. [Prior-certificate inventory](prior-certificates.json) · [Incremental reader](check.py)

The authored rollover control recovered **오늘의 방송입니다** and transmitted record CRC `C792` in both grammars. Both rejected the text-CRC corruption and the variant that lost the necessary fourth packet. This result covers the additional literal bytes on seven selected IQ recordings. The original member and two attachments have a separate complete-role-0 and text accounting. [Original recordings and issue 4 control](../README.md)

To reproduce with the archived native receptions under `work/dec02-spectrum`, run from the repository root. The default reads the frozen source/certificate inventory and writes the compact results.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/receiver-control/assembled-text/partial-tail/other-receptions/check.py
```
