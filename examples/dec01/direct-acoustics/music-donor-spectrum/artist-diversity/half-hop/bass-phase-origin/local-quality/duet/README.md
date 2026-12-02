# Quality of the 40-second IQ-only duet

The signed November 19 IQ reconstruction of *Longing Is My Happiness* measured **11.393 dB** spectral distance on the 1,899 received words, against **3.833 dB** from 25% stock EVS frame erasure on the same words. Lower values indicate closer spectral agreement. The same IQ waveform previously identified the duet among 20 performances and located it in 22.71 hours of KCBS archive audio. The first 40 seconds of the sample contain 37.98 seconds of received observations and 2.02 seconds of reception gaps. [Listen to the 40-second IQ reconstruction](longing-iq-40s.flac) · [Catalogue identification](../../catalogue/README.md) · [Full-day archive search](../../../../../../nov19-duet/received-period/daily-clock/README.md)

| Portion of the signed reconstruction | Active 20 ms words | IQ distance at the matched clock | IQ distance with reference 5 s late | Mean stock distance at 25% erasure |
| --- | ---: | ---: | ---: | ---: |
| Full programme, including reception gaps | 2,000 | 13.972 dB | 14.905 dB | 3.819 dB |
| Received programme | 1,899 | 11.393 dB | 12.170 dB | 3.833 dB |

**None of the 20 consecutive two-second windows met its local 25% target.** Nineteen contained at least 75 active received words. In 12 of those 19, displacing the comparison audio by five seconds increased the error. The closest window to its own target was 26–28 seconds into the sample, with all 100 native words received. It measured 10.327 dB against a local target of 4.936 dB. [Results for all windows and erasure draws](results.json)

The comparison starts 3.96 seconds into the independent master and uses the established gain and full 2,549-word coding history. As a check, the separate six-second passage immediately following it reproduced the earlier 10.32068 dB IQ result and all eight individual stock-erasure scores to 0.00001 dB. The full registered 40-second IQ waveform and its reception mask were reproduced before comparison. Its lossless listening file decodes to the signed catalogue query with SHA-256 `af04a87bb8dca44a4a8b6c7f05ec2544e2eaa5c382dedef32527ebda11d26425`. [Frozen evaluation protocol](protocol.md) · [Earlier stock calibration](../../../../performance-erasure/duet.json)

From the repository root, with the published IQ projection, performance recording and stock codec available, run

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/local-quality/duet
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/measure.py"
```
