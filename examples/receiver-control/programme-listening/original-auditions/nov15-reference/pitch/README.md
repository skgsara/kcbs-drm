# Exact adaptive pitch at the November 15 archive clock

At the previously selected **+84.75 s** offset, the November 15 archive agreed with **49 of 697** pitch periods derived from the original 3205 kHz IQ. The detector could measure an archive pitch on 171 of those words, giving 28.7% agreement among measurable words and 7.0% among all eligible words. The strongest fixed control, the same archive 20 s later, gave 24 hits. Attenuating stationary spectral peaks before measuring pitch gave the same counts at both placements. [Frozen test](protocol.md) · [Results and controls](results.json)

| Native time | Exact RF periods | Measurable archive periods | Hits at +84.75 s | Hits 20 s later |
|---|---:|---:|---:|---:|
| First 98.4 s | 332 | 72 | 39 | 2 |
| Second 98.4 s | 365 | 99 | 10 | 22 |
| Full 196.8 s | 697 | 171 | 49 | 24 |

All 697 observations are the adaptive-codebook pitch in the final 5 ms of a GENERIC EVS word. The received bits fixed the quantizer branch in 689 words. In the other eight, both legal branches yielded the same period. No VOICED absolute interval collapsed to one value. The query was sealed before the archive comparison and used no output from the speech or music synthesizers. The native word clock and previously selected archive offset stayed fixed. A hit means agreement within one semitone. [Native periods and coordinates](queries.npz) · [Source and code hashes](queries.json)

Rotating the received periods gave 16 hits. The archive's UTC filename window gave two; the KST and UTC hourly alternatives gave three and 23. The November 19 duet and solo gave five and four. The overall 3.59 percentage point advantage over the strongest control had a 95% block-bootstrap interval of −3.20 to +8.34 points. The registered threshold was five points, with positive differences in both halves. Only the first half favored the proposed clock. [All placements and paired uncertainty](results.json)

On the established November 28 6100 kHz AM comparison, all 11 measurable reference pitches agreed with a directly received period and the strongest control gave four hits. These two intervals contained 330 eligible RF words. Eleven measurable pitches fell below the positive control's minimum of 25. The November 15 physical-pitch test therefore leaves the archive timing unconfirmed. The synthetic detector controls passed at 90, 140, 220 and 330 Hz and on silence. [Positive and negative controls](control.json)

To reproduce the physical queries and the comparison from the repository root, run `python seal.py` and `python score.py` using the paths of those scripts in this directory. The scoring script reads the four verified archive excerpts, the November 28 AM recording, and the two November 19 title controls. [Physical query](seal.py) · [Fixed-clock scorer](score.py) · [Archive acquisition](../README.md)
