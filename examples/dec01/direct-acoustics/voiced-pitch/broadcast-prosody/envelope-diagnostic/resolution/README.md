# How accurately must a receiver follow the speech spectrum?

Correcting the IQ speech estimate once per 20 ms EVS frame left the harder November 28 passage at **0.563 eSTOI**, even with fifteen frequency corrections measured from the simultaneous AM broadcast. At 10 ms it reached **0.60081** with the upper sideband supplying the corrections and the lower sideband judging them. Reversing those roles gave **0.59959**. Both values are close to the roadmap threshold. None of the twenty configurations crossed 0.60 in both directions on both main passages. [Protocol](protocol.md) · [Full grid, directions and displaced controls](results.json)

The table shows the lower of the two sideband-direction scores on the harder passage at native seconds 95–114. At each time the specified number of adjacent frequency groups share one gain per group in the 100–3,400 Hz speech range. The IQ supplied the signed carrier and phase in every case.

| Frequency groups | 10 ms | 20 ms | 40 ms | 80 ms |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.261 | 0.262 | 0.261 | 0.260 |
| 3 | 0.369 | 0.360 | 0.339 | 0.311 |
| 5 | 0.445 | 0.427 | 0.392 | 0.342 |
| 8 | 0.513 | 0.486 | 0.436 | 0.369 |
| 15 | 0.600 | 0.563 | 0.493 | 0.403 |

On the other main passage, at 57–76 s, the fifteen-band scores reached 0.652–0.656 at 10 ms and 0.616–0.620 at 20 ms. Moving the fifteen-band, 10 ms guide five seconds later gave at most 0.190 over both directions and both main passages. On the four other fixed intervals the correctly timed fifteen-band, 10 ms scores ranged from 0.633 to 0.708. The published parent result reproduced in every interval when the upper sideband supplied the guide. [Parent measurement](../README.md)

This offline test measured what happens when frequency and time detail are removed from true envelope corrections. It gives specific targets for estimating spectral detail from transmitted fields. The two sidebands came from one independent AM reception. The single-IQ listening command uses neither, and its measured speech scores remain 0.303 and 0.258.

With the parent inputs prepared, run the following from the repository root in the project's signal-processing environment.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/resolution
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/score.py" work/envelope-resolution.json
```
