# Music quality on the 110-second *Mother’s Voice* excerpt

The single-IQ listening waveform located the correct public performance and clock. On that same 110-second interval it scored **17.024 dB** mean log-spectral error against an intact stock EVS encode of the public recording, including the 8.92 seconds of RF gaps. On the received words alone it scored **12.459 dB**. Both exceed the local 25% stock-frame-loss benchmark of approximately 3.95 dB. [Listen to the IQ excerpt](../mothers-voice-native-0-110s.flac) · [Performance identification](../README.md) · [Registered quality protocol](protocol.md)

| IQ interval and included native slots | Words | IQ vs intact EVS | Local 25% loss | Interpolated equivalent loss | IQ vs intact EVS at +5 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0–110 s, chronological | 5,500 | 17.024 dB | 3.953 dB | 86.21% | 19.148 dB |
| 0–110 s, received | 5,054 | 12.459 dB | 3.944 dB | 78.46% | 14.683 dB |
| 0–55 s, chronological | 2,750 | 18.623 dB | 3.931 dB | 89.37% | 20.941 dB |
| 0–55 s, received | 2,444 | 12.610 dB | 3.905 dB | 78.77% | 14.651 dB |
| 55–110 s, chronological | 2,750 | 15.426 dB | 3.975 dB | 83.26% | 17.355 dB |
| 55–110 s, received | 2,610 | 12.318 dB | 3.980 dB | 78.19% | 14.714 dB |

We used the independently established 147.95-second start, converted the public stereo performance to 32 kHz mono, and fit a single gain of 0.140477 on received words in the first half. The second half had no role in level fitting. The encoder ran continuously from the beginning of the performance. Each impairment consumed the full 13,198-frame stream. Eight nested loss draws per nonzero rate gave strictly increasing mean distances for all six comparisons. Every native slot in the primary interval was active in intact stock. [Full curves, levels and hashes](results.json)

The original master scored 9.246 dB against its own intact EVS on the full primary interval. Across 22 one-second windows, full-band master-to-intact signed correlation was 0.905. The nearby correlation peaked at zero samples. The +5-second clock displacement worsened the primary received-only error by 2.224 dB. These distances include differences between the archived and transmitted performance, broadcast processing, coding and receiver estimates. The historical roadmap benchmark on its matched KCBS reconstruction remains 9.101 dB against its 3.516 dB requirement. [Stock clock check](clock.json) · [Prior performance and historical benchmarks](../../../../../music-donor-spectrum/artist-diversity/performance-erasure/README.md)

An independent double-precision FFT implementation regenerated all 24 listening and master distances plus six cells of the first 25% stock impairment. Its largest difference from the published results was 0.0000023 dB. The master, intact encoded frames and intact decoded samples reproduced byte for byte. On the 446 RF gaps alone, the digitally silent receiver output averaged 68.756 dB error against active reference audio. [Verification receipt](verification.json)

## Reproduction

The quality scorer reads only the sealed native FLAC, its RF mask, the independently pinned performance WAV and the existing unmodified 3GPP reference codec tools. Run after the parent fingerprint study. The checks regenerate the comparison PCM from the source performance.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/solo/quality
python -B "$study/quality.py"
python -B "$study/clock.py"
python -B "$study/verify.py"
```
