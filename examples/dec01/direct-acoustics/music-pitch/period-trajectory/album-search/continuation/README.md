# Searching the next 12 seconds from fresh IQ reception

The period-only query from the next 12 seconds selected **track 7 at 77.68 seconds**. Track 1 ranked second and its best-scoring position was 81.68 s, far from the projected 139.253 s. The native score at that projected clock was 0.3466. Its maximum anywhere in the catalogue was 0.3706, below the 0.4286 threshold from shuffled queries. Measuring the signed oscillator also selected track 7 at 77.68 s. The positive track-nine control still located its source exactly. [All placements and control maxima](results.json)

Independent fresh receivers on 3205 and 6140 kHz produced the same 384,000 signed samples and the same 600 rate values, including 119 directly supported TCX frames. The period estimator restarted at the start of this passage. The first excerpt contained 236 supported frames. This second excerpt falls short of the same track-and-time criterion used on the first. [Frozen IQ and playback hashes](forecast.json) · [Method fixed before the follow-up](protocol.md)

For each frequency run the packaged receiver on its original November 27 IQ with `--start-native 2631294000 --seconds 12`. In the following commands `$a` and `$b` are those two output directories and `$album` contains the 18 hash-checked comparison MP3s.

```sh
check=examples/dec01/direct-acoustics/music-pitch/period-trajectory/album-search/continuation/check.py
out=work/second-period-search
python -B "$check" freeze "$out" "$a" "$b"
OPENBLAS_NUM_THREADS=1 python -B "$check" search "$out" "$a" "$b" --album "$album"
```
