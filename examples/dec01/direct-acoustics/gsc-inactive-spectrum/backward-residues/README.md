# Direct lower-band orientation bits in ordinary INACTIVE words

The November 28 IQ supplied the sign of the first occupied frequency bin and between 4 and 12 low rank bits in five EVS vector layouts. The lowest covered bands were 400–800 Hz in 2,748 words and 800–1,200 Hz in another 578. These fields carry direction information in stock EVS. Their mean predicted directions showed no repeatable signed agreement with the independent AM waveform. [Field registration](protocol.md) · [Frozen captures](sealed.json) · [Held AM test](held-results.json)

| Forward start | Physical group | Frequency | Pulses | Sign bit | Direct low rank bits | November 28 words |
| ---: | ---: | --- | ---: | ---: | --- | ---: |
| 74 | 2 | 800–1,200 Hz | 6 | 196 | 184–195 | 578 |
| 74 | 3 | 1,200–1,600 Hz | 5 | 218 | 208–217 | 578 |
| 98 | 1 | 400–800 Hz | 7 | 195 | 184–194 | 2,748 |
| 98 | 3 | 1,200–1,600 Hz | 5 | 217 | 208–216 | 2,748 |
| 98 | 5 | 2,000–2,400 Hz | 3 | 222 | 218–221 | 2,748 |

Bit positions are zero-based, MSB first. All 22,906 applicable vector receipts on the eight registered authored inputs matched the leading sign, low rank bits, signed stock vector and mapped spectrum. The stock allocator agreed in 384 configurations across seven successive allocations. The four stock codebooks contained 9,128,928 signed vectors. Across all sign and residue classes, the mean unit vectors were nonzero. Requiring agreement throughout each class, including the stock rank-zero error fallback, yielded zero certified nonzero coefficients or signed affine components. [Geometry and stock codebooks](geometry.c) · [Stock and radio measurements](results.json)

On the fixed AM passages, mean signed cosine for the 800–1,200 Hz forecast was +0.234 and +0.203 across 20 and 31 words. For the 400–800 Hz forecast it was +0.082 and +0.093 across 110 and 78 words. Both exceeded their half-sequence and five-second controls in each passage. None of the five individual registered bands met the multiple-comparison criterion on both passages. The unit-prior examples use equal weight for each compatible rank and a fixed common output scale. [57–76 s estimated directions](nov28-57-76-prior.wav) · [95–114 s estimated directions](nov28-95-114-prior.wav)

A focused follow-up selected the lowest available band on each word from those two passages and retained the original receiver clock. On the distinct 76–95 s interval (202 words), matched signed cosine was +0.0015, against +0.0003 using the sign alone and +0.0166 with AM five seconds late. The rank within centered cyclic shifts gave a tail fraction of 0.418. On the 6–12 s secondary check the matched cosine was −0.0352. Neither held interval supported the association seen in the selection passages. [Held test registration](held-protocol.md) · [Scores by interval](held-results.json)

From the project Python environment, run `build.py`, `freeze.py`, `score.py` and `held.py` in order with `OPENBLAS_NUM_THREADS=1`. The build needs a C compiler and the project's public EVS source tree. The frozen forecasts read native direct projections only. The held scorer opens AM separately. [Build](build.py) · [Native extraction](freeze.py) · [Scoring](score.py)
