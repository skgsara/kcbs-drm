# Testing the 22:48 and 29:43 transmissions against the music catalogue

Chromaprint did not establish a new performance identification in either long broadcast. The 22:48 member IQ supplied 44 eligible one-minute panels; the separate 29:43 November 27 IQ supplied 36. Each panel had at least 80% received words. The corrected music and preceding bass-enhanced profiles supplied 804 distinct signed queries. Searching the same 20 recorded performances as the two verified November 19 songs tested 22,691,276 query–reference placements. [Frozen native coordinates and hashes](queries.json) · [Every query and best placement](scores.json)

The lowest full-minute bit error was 41.33%, with a 2.69-percentage-point margin over the next recording, at 870 seconds into the November 27 receiver output. Both profiles chose the same recording. None of its two disjoint halves or three disjoint thirds agreed on the expected placement within 0.5 seconds. Across all 80 panels, at most two of five subwindows agreed. The November 27 short *My Happy Country* replay and the long capture start about seven hours apart on the native clock. [Discovery criteria](protocol.md) · [Previously identifiable music](../README.md)

The full long-IQ pilot-centered receptions are the inputs for these three commands. The renderer uses the projection of the same IQ as the earlier music profile. Reference catalogue fingerprints are opened only by the scoring step.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/long-programmes
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/render.py"
python -B "$study/scan.py" freeze
python -B "$study/scan.py" score
```
