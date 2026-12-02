# Identifying the music from the signed listening WAV

Chromaprint recognized the Moranbong Band duet *Longing Is My Happiness* using **only the 40-second audio excerpt produced from the November 19 6140 kHz IQ**. Among 26,599 placements on 20 recordings, the closest fingerprint was the public duet at 3.962 seconds. The independently established offset was 3.96 seconds. The algorithm compares offsets spaced 0.124 seconds apart. The standard matcher received the signed mono PCM with all 2.02 seconds of reception gaps. No EVS fields, pitch estimates, artist names or timestamps entered the query fingerprint. [Listen to the exact query](../artist-diversity/broadcast-transfer/duet-native-20-60s.flac) · [Single-command receiver and signed sample comparison](../artist-diversity/broadcast-transfer/listening.json) · [Public performance](https://archive.org/details/moranbong-band-longing-is-my-happiness)

The winning match disagreed in 3,904 of 9,664 fingerprint bits (40.40%). The closest other recording disagreed in 4,276 bits (44.25%). The best misplaced result on the correct performance, at least five seconds away, disagreed in 4,374 bits (45.26%). Repeating the complete search after shuffling consecutive two-second blocks gave 4,182–4,393 differing bits. All 99 shuffles scored worse. Telephone-band audio cut from the public duet, with the same native gaps, also returned the correct track and offset. This establishes a recognizable acoustic signature in the delivered WAV. The independent speech and spectral-distance gates still apply. [Registered test](protocol.md) · [Frozen queries](queries.json) · [Every result, control and reference digest](results.json)

| Actual IQ listening query | Candidate placements | Closest recording | Closest offset | Expected recording and offset |
| --- | ---: | --- | ---: | --- |
| November 19 duet, 40 s | 26,599 | *Longing Is My Happiness* | 3.962 s | Same track, 3.96 s |
| November 27, full 26.4 s | 28,799 | Album track 17 | 216.79 s | Album track 1, 124.853 s |
| November 27, first registered 12 s | 31,139 | November 19 duet | 237.22 s | Album track 1, 127.253 s |
| November 27, following 12 s | 31,139 | Album track 12 | 36.03 s | Album track 1, 139.253 s |

An independent integer XOR and population-count implementation reproduced all 117,676 tested placements across the four searches and every shuffled minimum. The duet match was unique. [Independent arithmetic and sample checks](independent.json)

The four telephone-band positive controls located their correct recordings within one fingerprint step. On November 27 the complete signed WAV's expected placement had 39 better-scoring alternatives. Earlier pitch and dynamics measurements identified that programme independently. The standard fingerprint test did not reproduce that identification for these November 27 outputs. [Earlier music measurements](../performance/README.md)

## Reproduce

Use FFmpeg built with libchromaprint, a local libchromaprint shared library, and the project's NumPy, SciPy and SoundFile environment. The audio inputs and hashes are in the linked reception and reference receipts. Run the following from the repository root with a fresh output directory. The first stage consumes listening PCM only. The second opens the 20 public recordings for offline verification.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/fingerprint.py" queries
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/fingerprint.py" score
```
