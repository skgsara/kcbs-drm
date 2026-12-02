# Do the directly received high-frequency bins follow the candidate archive clock?

The original November 15 3205 kHz IQ supplies **1,321 exact high-band pulse positions**. They did not independently confirm the proposed +84.75 s alignment with the dated KCBS-2 archive. In the first half, the received bins carried more reference energy than other bins in the same band, but a five-second displacement retained most of that advantage. In the second half, shifting the reference five seconds later scored higher than the proposed clock. The same method distinguished both known November 28 simulcast passages. [Registered clock and test](protocol.md) · [Sealed IQ queries](seal.json) · [All results and controls](results.json)

| Original 3205 kHz time | Received pulses | Named bin power share | Mean other-bin share | Rotation tail | Advantage over strongest control |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0–98.4 s | 389 | 0.06990 | 0.06201 | 0.02548 | +0.00076 |
| 98.4–196.8 s | 932 | 0.06477 | 0.06235 | 0.22318 | −0.00035 |
| Whole query | 1,321 | 0.06628 | 0.06225 | 0.03582 | +0.00207 |

The physical bin centers are spaced by 25 Hz within two 400 Hz bands, 2.8–3.2 and 3.2–3.6 kHz. At the midpoint of each 20 ms word, a 40 ms Hann window measures the complex spectral magnitude at all sixteen centers in its band. The score uses the named bin's share of group power minus the mean share of the other fifteen. Within-group circular reassignments preserve the received times, band membership and distribution of bin positions. Each half needed a rotation tail of at most 0.025 and a score at least 0.003 above four displaced clocks and the UTC alternative. [Exact field derivation](../../../../../dec01/direct-acoustics/gsc-inactive-spectrum/README.md) · [Scoring code](score.py)

On the established November 28 AM reference, the score was **+0.05201** on 130 words at 57–76 s and **+0.05549** on 109 words at 95–114 s. The received placement ranked first among 3,741 and 2,860 rotations respectively. A five-second displacement gave −0.00202 and +0.00057. For the November 15 archive, the +84.75 s clock came from the earlier low-band study. This frequency test kept that clock fixed across the entire original query and did not identify a programme or any spoken words. [Initial archive comparison](../README.md)

To reproduce from the existing receiver projections and the two studies' published reference materials, use the project Python environment and run `python -B seal.py` followed by `OPENBLAS_NUM_THREADS=1 python -B score.py` in this directory. The first command reads native radio fields. The second opens the references only after checking the query digest.
