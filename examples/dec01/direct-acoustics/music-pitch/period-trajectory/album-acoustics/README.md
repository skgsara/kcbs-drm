# Two IQ excerpts locate the same passage on the 1991 album

An exhaustive search of the 18-track Wangjaesan Light Music Band album located two disjoint KCBS excerpts in track 1, *My Happy Country*. The combined acoustic score placed them at **127.26 s and 140.24 s**. The original performance clock, measured in earlier work, predicted 127.253 s and 140.253 s. The estimates separated the passages by 12.98 s, within one 20 ms word of their actual 13.00 s separation. Both the 3205 and 6140 kHz IQ recordings independently produced identical queries for these passages. [IQ query fingerprints](queries.json) · [Original performance alignment](../performance/README.md) · [Registered test](protocol.md)

| IQ excerpt | Acoustic input for search | Winning track and start | Score | Best different track | Highest of 99 shuffled-query scores |
| --- | --- | --- | ---: | ---: | ---: |
| 12 s | Broadband rhythm | 1, 127.26 s | 0.472 | 0.440 | 0.367 |
| 12 s | Absolute repeat rate | 1, 127.24 s | 0.710 | 0.445 | 0.511 |
| 12 s | Both together | **1, 127.26 s** | **0.585** | 0.324 | 0.360 |
| Disjoint 10 s | Broadband rhythm | 1, 140.26 s | 0.524 | 0.511 | 0.476 |
| Disjoint 10 s | Absolute repeat rate | 7, 78.68 s | 0.412 | 0.407 | 0.458 |
| Disjoint 10 s | Both together | **1, 140.24 s** | **0.436** | 0.328 | 0.360 |

On the disjoint passage, the strongest repeat rate alone selected track 7. Adding variation in the received broadband waveform recovered track 1 at the predicted time. Broadband rhythm alone also selected the correct time on both passages. The corresponding winner margins over competing tracks were only 0.032 and 0.014 for broadband rhythm alone. The combined scores produced larger margins of 0.261 and 0.108. [All track scores, origins, controls and nulls](result.json)

Each search included every 20 ms album position with sufficient remaining audio, giving 167,345 origins for the primary and 169,145 for the disjoint passage. The closest separate match within track 1, excluding four seconds around each winner, scored 0.381 and 0.312 respectively. In each of 99 controls the same 0.4-second block shuffle moved the query dynamics, pitch and pitch-availability mask together. Each shuffled query again searched the entire album. Neither combined score was equaled by a shuffled maximum (permutation p = 0.01, the resolution of the test). The two-second circular shift achieved a different maximum of 0.392 and 0.359 for the combined queries. On the disjoint **rhythm-only** search that shift reached 0.544, higher than its correctly timed 0.524. It retains eight consecutive seconds and demonstrates why close rival matches and multimodal checks matter. A known catalogue self-query returned track 9 at exactly 37.2 s with unit scores. Independently evaluating the four correlations and supported pitch errors at real query windows reproduced the two combined winning scores to within 2 × 10⁻¹⁴. An independent reconstruction checked every catalogue origin for both true queries and one specified shuffled query per passage. It also reproduced all 99 permutation index maps. A second run from both original IQ feature sets and all 18 MP3s reproduced the result file byte for byte. [Full numerical results](result.json) · [Independent verifier](verify.py) · [Numerical checks](verification.json)

An analysis word summarizes 20 ms. The broadband measurements are three smoothed log-power envelopes from 80–300, 300–1500 and 1500–5000 Hz plus a positive-attack measure. The repeat-rate comparison uses absolute frequency wherever a directly observed TCX pitch constraint was available, 236 of 600 primary words and 107 of 500 disjoint words. Only the IQ-derived estimate and its received fields entered these queries. The catalogue furnished offline comparison tracks after the queries were sealed. The track identity and historical clock were known before this test, and the search ran against this one named album. These results establish a recording and time match. They do not establish recognizable full-band playback or satisfy the roadmap's music-quality target. [Seven-donor broadband receiver](../../../../../receiver-control/estimated-music/refinement/README.md) · [Listen to the IQ-derived repeat-rate estimate](../3205-repeat-rate.wav)

## Reproduce

Use the pinned full-run refined music and repeat-rate receiver outputs for the two November 27 IQ recordings, the earlier 600-word repeat forecasts, and the album assets identified in the adjacent 18-track manifest. Run the three stages from the project root in a fresh study work directory. `queries` only reads the single-IQ outputs from each frequency. `features` verifies each MP3's archive identity and size before decoding it, and `score` reads the sealed feature arrays. NumPy, SciPy, SoundFile with MP3 support and threadpoolctl are required. [Scoring code](score.py) · [All 18 stated source files](../album-search/sources.json) · [Album feature hashes](features.json)

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/album-acoustics
out=work/dec02-spectrum/music-period-trajectory/album-acoustics
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/score.py" queries
python -B "$study/score.py" features
python -B "$study/score.py" score
cmp "$out/queries.json" "$study/queries.json"
cmp "$out/features.json" "$study/features.json"
cmp "$out/result.json" "$study/result.json"
```
