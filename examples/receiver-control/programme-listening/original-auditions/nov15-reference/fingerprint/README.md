# Blind Chromaprint comparison for the November 15 IQ

The four 40-second queries did not identify a common programme placement in either registered archive window. Two late queries passed the bit-error and runner-up thresholds in the KST window. They implied starts 42.476 seconds apart, exceeding the 0.5-second timing tolerance. Both placed their respective 40-second extracts near the same section of that archive window despite starting 40 seconds apart in the IQ. [Registered criteria](../comparison-protocol.md) · [Primary scores, competing placements and all six query pairs](primary.json)

| Start on IQ listening clock | Best window | Bit errors / 9,664 | Bit error | Strongest competing errors | Margin | Implied IQ start within 400 s window |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 0 s | KST | 4,332 | 0.4483 | 4,338 | 0.0006 | 190.048 s |
| 40 s | UTC | 4,379 | 0.4531 | 4,392 | 0.0013 | 45.676 s |
| 80 s | KST | 4,169 | 0.4314 | 4,332 | 0.0169 | 121.686 s |
| 120 s | KST | 4,075 | 0.4217 | 4,248 | 0.0179 | 79.210 s |

The nominal IQ start is 100 s into each primary window. Their daily-media starts are 24,079 s and 56,479 s respectively. The strongest competing placement combines all alignments in the other window with same-window alignments at least 5 s from the winning placement. Each query used 2,908 placements per window. For the separate hourly-clock sensitivity, the UTC and KST media starts moved forward by 900.928 s. Across the four queries, best bit errors were 0.4617, 0.4540, 0.4665 and 0.4550. None met the threshold below 0.44. The search covered only these four 400-second selections of the private evaluation media. [Hourly comparison](sensitivity.json)

All queries used standard Chromaprint algorithm 1 on the unedited signed music from one 3205 kHz IQ input. Their original RF gaps contained 90, 252, 674 and 386 words respectively. Each query contained 302 32-bit codes. Both signed listening files, the full native support mask and all four fingerprints were sealed before opening the evaluation references. An independent integer Hamming-distance scan first reproduced the identified November 19 duet at 3.962 s in a 20-track catalogue, with 3,884 differing bits and a 0.0396 margin over the leading competitor. The reference audio remained in the offline scorer. [Query hashes, PCM clocks and RF coverage](queries.json) · [Positive control and catalogue competitors](control.json)

With the archived IQ delivery, established November 19 catalogue and the four comparison clips available in the study workspace, run these commands from this directory. The control stage verifies the signed duet, separately published result and query seal before the reference comparison begins.

```sh
python seal.py
python score.py control
python score.py primary
python score.py sensitivity
```
