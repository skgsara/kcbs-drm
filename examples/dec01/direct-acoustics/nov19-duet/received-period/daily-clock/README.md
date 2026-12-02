# Two November 19 songs appear in the independent daily station archive at different programme times

The 6140 kHz IQ counters place the starts of *Longing Is My Happiness* and *Mother’s Voice* **1,154.80 seconds apart**. Both exact performances appear in the November 19 KCBS-2 daily archive. Its filename clocks put their starts **64,746.73 seconds apart**, nearly 18 hours. This leaves **zero independently timed speech seconds** for the 17:00:52 weak IQ or the later speech on the 17:31:39 IQ. [Predeclared clock test](protocol.md) · [Independent numerical verification](verification.json) · [Native capture clocks](../chronology/README.md)

| Public performance | Named archive file start | Performance start into file | Filename clock at performance start | Bit error on discovery and two held windows |
| --- | --- | ---: | --- | --- |
| *Longing Is My Happiness* | 04:17:21 | 3,433.733 s | 05:14:34.733 | 3.64%, 5.63%, 5.83% |
| *Mother’s Voice* | 23:05:37 | 484.467 s | 23:13:41.467 | 6.90%, 6.59%, 7.94% |

Each song's three disjoint excerpts independently located the same 123.81 ms fingerprint time bin. Neither song qualified in the file containing the other. No pair passed the true spacing or any of the eleven displaced and reversed-order controls. The two files covered 81,748.224 seconds, or 22.71 hours. Both matched their published full-file sizes and SHA-1 values, and the first matched three previously authenticated byte-range SHA-256 values. The other eighteen performances were searched under the same three-window rule. One also matched, the Wangjaesan catalogue's *My Happy Country*, 26,888.705 seconds into the early file. [Complete placements, source identities and controls](results.json) · [Public daily archive](https://archive.org/details/kcbs2.2026-11-19)

In a separate search, the **40-second signed IQ-only duet estimate located its own excerpt against both full archive files**. Its global minimum was 3,437.695 seconds into the early file, the same fingerprint bin as the 3,437.693-second prediction based on the performance clocks. It had 40.90% bit error, 2.07 percentage points below the best placement more than five seconds away in that file. The 110-second solo estimate selected the predicted point within the late file, but a different location in the early file scored better. The two 55-second halves and the adjacent 15-second estimate also failed the whole-day rule. Those outcomes concern the signed reconstruction. The separately sourced performances had much lower fingerprint errors. [Native fingerprint test](native-protocol.md) · [All five native results](native.json)

Only 5.20 seconds of the 49.60-second weak playback carry received native words. The two matched songs provide no clock for labeling those eight intervals, or for comparing the two planned 19-second speech windows following the solo with archived speech. The receiver used only IQ throughout. [Clock stop condition](confirmation.json) · [Weak IQ reception](../../../../../receiver-control/nov19-other-captures/README.md)

## Reproduction

The public performance files and frozen IQ query fingerprints come from the [earlier receiver study](../../../music-pitch/period-trajectory/pcm-fingerprints/README.md). Fetch both complete November 19 M4A files into private RAM and process them in that same environment. This requires about 655 MB of temporary RAM-backed storage, FFmpeg with its Chromaprint muxer, a C compiler supporting POPCNT, NumPy and SciPy. The persistent programme fingerprints occupy about 2.7 MB. Receipt writers expect fresh result paths.

```sh
study=examples/dec01/direct-acoustics/nov19-duet/received-period/daily-clock
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fetch.py"
python -B "$study/prepare.py"
python -B "$study/search.py"
python -B "$study/confirm.py"
python -B "$study/native.py"
python -B "$study/verify.py"
```
