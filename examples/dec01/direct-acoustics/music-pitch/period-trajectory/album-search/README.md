# Identifying the November 27 recording by its audible repeat rate

The first **12 seconds of IQ-derived tone identified the correct track and passage** among 18 tracks on the Wangjaesan Light Music Band album WJS-C-101. The independently established start on *My Happy Country* was 127.253 seconds. The estimate and its signed oscillator each chose **127.24 seconds** in a search of **167,345** complete 12-second windows on a 20 ms grid. The search used no song title or starting time. Only the evaluation searched the album. The receiver played the single IQ recording with its fixed model. [Listen to the query](../3205-repeat-rate.wav) · [Single-IQ receiver](../receiver/README.md) · [Album and credits](https://archive.org/details/wangjaesangyongumaktan-che1chip)

| Query | Highest-scoring track / start | Score | Highest other track | Highest other passage on track 1, more than 4 s away |
|---|---|---:|---:|---:|
| 236 frames with TCX evidence | 1 / 127.24 s | 0.7103 | 0.4452 | 0.4515 |
| Same frames read from signed oscillator | 1 / 127.24 s | 0.7143 | 0.4434 | 0.4540 |
| All 600 predicted frames | 1 / 127.26 s | 0.4520 | 0.3748 | 0.3351 |
| All 598 measurable oscillator frames | 1 / 127.26 s | 0.4484 | 0.3637 | 0.3220 |

All 99 block-shuffled queries scored below the original after each had searched the full album. Their maximum was 0.4615. Reversing the sequence selected track 16. An independent known-source control returned track 9 at precisely 37.20 s. Searches from both native rates and the audible tone passed the predeclared tests on this passage. This measures whether the performance can be identified within a known catalogue. The separate spectral-distance and listening tests measure the quality of the recovered music. [Method fixed before the search](protocol.md) · [Complete rankings and controls](results.json) · [Hashed sources](sources.json)

A second, nonoverlapping 12 seconds yielded the same signed waveform at both RF frequencies but missed the track and time in the repeat-rate-only search. [Second reception and complete results](continuation/README.md)

## Reproduce

Run the single-IQ forecasts in the parent study or use their equivalent packaged receiver output. The search below uses the research forecast archive and checks that its waveform matches the delivered WAV. It verifies all published MP3 source hashes before scoring.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory
out=work/dec02-spectrum/music-period-trajectory
python -B "$study/album-search/get_tracks.py" "$out/album/audio"
OPENBLAS_NUM_THREADS=1 python -B "$study/album-search/search.py" "$out/album/audio" "$out/forecast/forecast.json" "$study/3205-repeat-rate.wav" "$out/album/replay.json"
```
