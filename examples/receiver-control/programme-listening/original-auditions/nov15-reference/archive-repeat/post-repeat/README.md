# Direct RF measurements after the repeated archive passage

Neither archive clock received independent support after the first 30 seconds. Candidate A is at 64,551.350 s in the daily archive and B at 56,563.750 s. Their repeated beginning motivated this exploratory comparison. Both later intervals and both clocks were locked before opening the high-band or pitch comparisons. [Registration](protocol.md) · [Full scores, RF denominators, displaced controls and shuffles](results.json)

The listener received 2,781 of 3,420 native words from 30 to 98.4 s. None yielded all three nontransient FD-BWE levels or an unambiguous final-subframe pitch. From 98.4 to 196.8 s, 4,097 of 4,920 native words were received, including 918 with all three upper-band levels and 365 with exact adaptive pitch. [Original IQ word mask and signed waveform receipts](../../fingerprint/queries.json)

| Statistic, 98.4–196.8 s | A | B |
| --- | ---: | ---: |
| Raw rank correlations, low/middle/high band | −0.008 / 0.038 / 0.010 | 0.057 / 0.113 / 0.074 |
| Within-word relative correlations, low/middle/high band | 0.084 / −0.007 / −0.003 | 0.024 / −0.044 / 0.017 |
| Mean relative profile correlation | 0.0244 | −0.0012 |
| Shuffle p, adjusted for both candidate clocks | 0.326 | 0.856 |
| Exact-pitch matches / measurable reference pitches | 1 / 46 | 10 / 99 |
| Exact-pitch matches / all eligible native words | 1 / 365 | 10 / 365 |

The three bands span 6.15–6.55, 7.15–7.55 and 8.15–8.55 kHz. Moving A forward by five seconds produced a stronger mean relative correlation (0.0270) than either frozen placement. The paired A–B difference was 0.0256 with two-sided shuffle p = 0.392. The same procedure on the intact s05 stock-positive control reproduced correlation 0.6107 and p = 0.002 across 272 measured words. [Original three-level measurement and control](../../high-band/README.md)

Both raw and stationary-peak-suppressed pitch scoring gave the counts in the table. Rotating the native frequencies at B gave 11 hits and moving the archive clock forward 20 s gave 22. The previously registered pitch detector also fell short of its independent on-air positive-control coverage requirement, so its results here are descriptive. The two archive locations continue to share the established opening passage. These direct measurements provide no archive-clock identification for the later segment. [Exact-pitch study](../../pitch/README.md) · [Archive-only repeat](../README.md)

The scorer reads the original sealed RF measurements, known positive control and full archive. With these inputs available, run from this directory.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python compare.py
```
