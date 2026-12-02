# Music repeat rate over two further on-air intervals

The normal bass-enhanced listening waveform followed the independent performance's repeat frequency within one semitone on **630 of 1,491 measurable 20 ms words** across four ten-second excerpts of the November 19 duet. Moving the public recording forward two seconds gave 136 of 1,485. The normal ordered frequency estimate agreed on 746 words, compared with 148 in the displaced control. The first 2.4 seconds of the separate November 27 reception produced only two signed matches in 69 measurable words. These comparisons use the original programme clocks and include reception gaps. The duet passages had previously located the public performance by independent time searches. This test first scores their signed absolute repeat rates for these three estimators. [Registration](protocol.md) · [Native-only forecasts](forecasts.json) · [All clocked scores](results.json)

| Comparison interval | Periodic reference words on received interiors | Original signed hits | Expanded model | Switch using directly received TCX pitch flags |
| --- | ---: | ---: | ---: | ---: |
| November 27, first 2.40 s | 69 | 2 | 2 | 2 |
| November 19, native 20–30 s | 347 | 209 | 194 | 204 |
| November 19, native 30–40 s | 339 | 182 | 194 | 186 |
| November 19, native 40–50 s | 417 | 176 | 200 | 186 |
| November 19, native 50–60 s | 388 | 63 | 59 | 54 |

The switch tied the original signed estimates on both broadcasts. It missed the registered condition of an increase on at least one. The expanded model alone gained 17 signed matches on the duet. Earlier tests found that it lost 76 signed matches on the 12-second November 27 comparison. Production retains the original repeat-rate model with the expanded broadband profile. The signed dose of bass, phase continuity and the rest of the music spectrum influence which period can be measured in the mixed audio. The observed frequency agreements establish some audible periodic structure on this independent performance. Sung words and full musical fidelity remain unverified.

To reproduce with the registered data, run the commands below from the repository root. Forecasting reads radio coordinates, observed octets and fixed assets. Scoring checks the complete forecast hashes before opening either public performance.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/artist-diversity/broadcast-transfer
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/transfer.py" forecast
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/transfer.py" score
```

The normal listening command independently consumed all 62,746,880 pairs from the 6140 kHz CS8 file with `--sample-rate 912000 --reacquire`. Its signed WAV matched all 1,906,560 received samples from the previously sealed baseline. The lossless 40-second excerpt preserves 2.02 seconds of silence in the native gaps. [Listen to the November 19 duet estimate](duet-native-20-60s.flac) · [Sample-by-sample verification](listening.json)
