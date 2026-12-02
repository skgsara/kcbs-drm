# Where the November 15 article recordings agree

The article's **stream MP3** uniquely identifies an 80-second passage in the independently archived KCBS programme. Its first sample maps to archive **56,685.127 s**. After allowing for the measured rate difference of −1.80 ppm, all ten held waveform anchors agreed within 1.4 ms. This establishes a station-feed clock for the published stream. [November 15 article](https://mediumwave.info/2026/11/15/north-korea-12/) · [Station archive and waveform anchors](archive.json)

The article's **receiver-labeled MP3** has a local landmark near the contributor's stated news opening. Its 24–28 s interval matched stream 23.76–27.76 s with a 16-band envelope correlation of 0.841, versus 0.560 at the strongest wrong time more than one second away. At receiver 24–25 s, the near-landmark waveform peak was +0.539 at stream 23.77875 s. A repeated sound at 25.50192 s scored slightly higher at +0.563. Editorial timing and both audio comparisons support a local correspondence near archive 56,708.90 s. They do not establish a multi-second sample clock or validate the words of the news. [Four-second search](results.json) · [One-second waveform and displacement controls](landmark.json)

| Article recording | Full-day fingerprint bit error | Best rival more than 20 s away | Disjoint 20 s clips |
| --- | ---: | ---: | --- |
| Stream | 0.0872 | 0.3841 | All four qualified at the same programme, with bit errors of 0.039–0.117 |
| Receiver-labeled | 0.4355 | 0.4424 | All four missed the acceptance criteria, with bit errors of 0.384–0.407 |

The full-day search covered 81,754.24 seconds. At a three-second waveform scale, 8 of 10 stream discovery anchors and all 10 held anchors qualified. The largest discovery residual was 5.3 ms. The largest held residual was 1.4 ms. Both the decoded sample count (80.065333 s) and nominal MP3 container length (79.706 s) are recorded. The measurements use decoded sample times. [Station search protocol](landmark-protocol.md) · [Source receipts](results.json)

Across the two published files, none of the globally selected four-second candidates formed a consistent sequence of discovery anchors. The two globally distinct one-second waveform matches occurred at incompatible offsets, +7.70025 s and −73.79750 s. Excluding the 24 s landmark and searching ±5 s for pooled temporal agreement produced no clock that generalized to disjoint time windows before or after the landmark. Both MP3s have distinct original document IDs, report Adobe Audition 13 as their editor, and have save times 12 seconds apart. These facts establish separate exports. Their individual signal-processing histories and the source of differences between them remain unverified. [Registration protocol](protocol.md) · [Pooled held windows](pooled.json)

A subsequent search across all hourly playouts found that the event near 24 s recurs. The last part of the partial MP3 carries programme modulation from an earlier archived bulletin. The clearest interval is receiver seconds 60–70, matched to archive 31,545.70–31,555.70 s on independent chip sets. [Alternate playout, edit tests and source limitations](edit-clocks/README.md)

From this directory with the repository's original station recording, signed daily fingerprints, source receipt and the two public MP3s present, run:

```sh
for script in register.py landmark.py pooled.py archive.py; do
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$script"
done
```
