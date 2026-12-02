# Local bass phase on the complete 62.02-second two-radio test

The quadrature estimate improved signed agreement between the separately received 3205 and 6140 kHz recordings. On the established 3,101-word comparison, correlation rose from **0.568078 to 0.999999895**. At the displaced time it was −0.00161. Of 1,984,640 simultaneous signed samples, 1,961,173 were identical, including every sample of 2,624 words. The production comparator had zero identical whole words on this subset. In the 50–450 Hz band, complex spectral agreement rose from 0.4517 to 0.999999939. [Complete counts and signed hashes](results.json)

| Shared native words | Duration | Current signed correlation | Quadrature signed correlation |
| --- | ---: | ---: | ---: |
| All 6,478 | 129.56 s | 0.5340 | 0.97055 |
| At least one common second on either side | 79.40 s | 0.5602 | 0.999999751 |
| Within one second of a coverage edge | 50.16 s | 0.4893 | 0.91928 |
| Fixed subset eligible for the displacement test | 62.02 s | 0.5681 | 0.999999895 |
| Same subset with Edogawa shifted five seconds | 62.02 s | 0.00394 | −0.00161 |

The largest remaining signed differences occur close to reception gaps. At the 92 shared words immediately adjacent to a shared coverage boundary, quadrature correlation was 0.5784. At distances of 25–49 words (0.50–0.98 s), it was 0.9944 over 991 words. On the previously chosen continuous eight-second excerpt, 255,120 of 256,000 samples were identical. The long subset and all edge bins were fixed from prior native coordinates. [Measurement rules](protocol.md)

Both candidate timelines preserve their original reception gaps. Within the Edogawa evaluation span, the member IQ has 83 absent words and Edogawa has 2,283. All their missing samples remained zero and neither candidate reached a PCM rail. The control renderer exactly reproduced all 13,264,640 signed member samples and 4,196,480 Edogawa samples from the complete natural runs that contributed to the comparison. No receiver used the other radio's observations.

These results measure how consistently the two receivers reproduce the same estimate. The [parent music study](../protocol.md) evaluates programme quality against independent recordings. To repeat this comparison, prepare both complete single-input peer deliveries, then run the verifier from the repository root.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
    examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/full-peer/score.py
```
