# Whole-day Chromaprint search of the original November 15 IQ

The 22 h 42 min programme archive yielded no confirmed placement for the 3205 kHz IQ. Across 659,031 possible common starts, the best median bit error was 0.3999 at file time 00:15:01.333. The even and odd query pairs independently chose starts **898.238 s apart**. None of the four individual winning placements cleared the registered 0.015 margin over its strongest competitor at least five seconds away. [Primary placements, runners-up and controls](results-40s.json)

The leading placement fell on an interval with the same fingerprint as digital silence. In the four aligned archive sections, 292, 302, 302 and 302 of 302 codes respectively equalled the library's code for zero PCM. The entire archive contained 7,295 such codes among 660,301. Independently shifting each query's score profile breaks the common alignment with this homogeneous interval. The circular-shift p value of 0.002 therefore coexists with a failed test of query order. Only 10 of 23 wrong orders had a worse best result, against the required 22. The claim failed under both the predeclared median-only rule and its synthetic-control tiebreak. Code equality measures the fingerprint's response to these passages. [Digital-silence control](static-profile.json) · [Registration](protocol.md) · [Pre-search tiebreak amendment](chronology-amendment.md)

| Query duration | Common starts searched | Best median bit error | File time of best common start, s | Independent pair disagreement, s | Wrong orders beaten / 23 | Surrogates at least as strong / 499 | Circular-shift p |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 40 s, primary | 659,031 | 0.3999 | 901.333 | 898.238 | 10 | 0 | 0.002 |
| 20 s, centered sensitivity | 659,112 | 0.3983 | 890.810 | 101.029 | 10 | 5 | 0.012 |
| 30 s, centered sensitivity | 659,071 | 0.3906 | 897.619 | 897.495 | 0 | 0 | 0.002 |

The shorter sensitivity queries used sections of the same four primary panels. They also failed individual runner-up margins and timing replication. The 499-draw circular test resolves p in steps of 0.002. For zero exceedances, the exact 95% interval for the surrogate exceedance rate is 0–0.00737. For five exceedances it is 0.00326–0.02323. [20 s scores](results-20s.json) · [30 s scores](results-30s.json)

| Original query starts at | Differing bits at individual best / 9,664 | Best displaced competitor | Best margin | Implied IQ start in archive, s |
| ---: | ---: | ---: | ---: | ---: |
| 0 s | 3,996 | 3,997 | 0.0001 | 901.333 |
| 40 s | 4,189 | 4,208 | 0.0020 | 5,955.600 |
| 80 s | 3,561 | 3,619 | 0.0060 | 1,687.629 |
| 120 s | 3,697 | 3,733 | 0.0037 | 778.362 |

The four signed queries preserved 90, 252, 674 and 386 native RF-gap words. Before the archive search, an independent integer XOR comparison reproduced the chunkwise FFT distances at every eligible location on the established 20-performance catalogue. It located the identified 40 s November 19 duet at 3.962 s with bit error 0.4019. The 110 s solo matched at 147.952 s with error 0.4540, and each disjoint 55 s half matched its expected performance time despite bit errors above 0.44. A separate planted control verified exact placements across an FFT block boundary, both disjoint pairs and the surrogate calculation. [Frozen query and gap receipts](queries.json) · [Known-performance controls](control.json) · [Planted source control](synthetic.json)

The full private archive SHA-256 is `53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4`. The offline evaluation streamed it once through Chromaprint algorithm 1. Reference codes and whole-day score profiles stay in the local work directory. To reproduce with the archived receiver files, original catalogue and full day already available, run these commands from this directory. [Archive and score-profile receipt](profile-seal.json)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python queries.py
python scan.py control
python synthetic.py
python scan.py scan
python rank.py
python static_profile.py
```
