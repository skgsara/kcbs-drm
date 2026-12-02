# No independent high-band or pitch corroboration

The fixed November 15 archive placement at 31,376.54 seconds for IQ time zero failed both independent physical-parameter tests. In the first 109.16 seconds, 384 directly received three-band vectors had mean rank correlation −.008 with the archive. The seven-hour control reached .094. None of the ten measurable archive pitches matched the exact received periods there. The 60 seconds immediately preceding the externally nominated ten seconds also missed every registered criterion. [Protocol](protocol.md) · [All raw, whitened, band, shifted and alternate controls](results.json)

| IQ interval | High-band words | Mean profile correlation | Permutation p | Seven-hour correlation | Exact pitch hits / measurable / eligible | Seven-hour pitch hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0–109.16 s, outside the published clip | 384 | −.008 | .900 | .094 | 0 / 10 / 334 | 4 |
| 109.16–169.16 s, before the nomination | 707 | .038 | .130 | −.013 | 8 / 105 / 317 | 21 |
| 169.16–179.16 s, nominated article seconds 60–70 | 70 | −.001 | .440 | .045 | 0 / 2 / 17 | 0 |

On the prior study’s two chronological halves, high-band correlations were −.008 and .016. Its Seoul s05 laboratory positive control achieved .611 with p=.002. On the entire original IQ timeline, raw and whitened archive pitch each agreed on eight of 697 eligible words, with 117 measurable. The strongest existing alternate had 49 hits. The separate November 28 RF pitch control had 11 measurable periods against a required 25, so pitch remains inconclusive as a timing test here. Only two archive periods were measurable during the ten-second nomination. [Stock high-band control](../../../nov15-reference/high-band/control.json) · [Independent RF pitch control](../../../nov15-reference/pitch/control.json)

The separately measured transmitted excitation energy supports a late timing hypothesis on IQ 169.16–187.16 s. No measured parameter in this study corroborated an archive origin for the first 169 seconds or verified a word on the late span. [Independent excitation-energy measurements](../results.json)

To reproduce the score from the repository root with the project’s complete local day archive and pinned earlier controls, run the following command. FFmpeg seeks to two 400-second windows. The decoded audio stays in memory.

```sh
study=examples/receiver-control/programme-listening/original-auditions/article/alternate-air/physical-parameters
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/measure.py"
```
