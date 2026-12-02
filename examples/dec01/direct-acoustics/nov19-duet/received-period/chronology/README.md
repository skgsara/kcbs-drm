# Matching the sequence of November 19 IQ passages against 20 recordings

Four of six 17:09 windows located *Longing Is My Happiness* on one performance clock. Eight of 29 17:31 windows located *Mother’s Voice* on another. Each 10-second window searched every possible 20 ms start in each of two complete Moranbong releases and 18 Wangjaesan album tracks. Under the same rule, the strongest other track had two agreeing windows on each capture. This retrospective result tests the order in which audible features recur across a recording. The original, separately registered test required two windows to clear its acoustic-score thresholds independently. The duet had zero, and the solo had one. [Chronology protocol](protocol.md) · [Prior protocol](../protocol.md) · [Results](result.json)

| 6140 kHz IQ capture | Named performance | Agreeing / qualified windows | Performance time minus RF elapsed time | Strongest wrong track | Strongest forced distant clock on same performance | Joint permutation p |
|---|---|---:|---:|---:|---:|---:|
| 17:09:40 | *Longing Is My Happiness* | 4/6 | −16.06 to −16.04 s | 2 | 1 | .0091 |
| 17:31:39 | *Mother’s Voice* | 8/29 | +147.94 to +147.96 s | 2 | 5 | .0001 |

RF elapsed time begins at the first native word of the first received playback file. In the duet, RF windows starting at 20, 30, 40 and 50 s selected performance starts at 3.96, 13.96, 23.96 and 33.94 s. In the solo, RF windows beginning at 0, 20, 30, 50, 60, 90, 100 and 110 s selected the dominant clock. The expected song also had the single highest acoustic score in the whole catalogue on three of those four duet windows and seven of those eight solo windows. The other two individual windows ranked it third. The chronology count gives every performance its own independent location choice for every window. [All per-window peak positions and scores](locations.json) · [Independent count verification](verification.json)

The agreement criterion allowed a **total** intercept span of 0.30 s. Both named winning spans were 0.02 s wide. Removing each winning interval and everything within four seconds left largest existing timing clusters of one and two. Forcing *every* query to retrieve a new best location outside the excluded clock still produced only one agreeing window on the duet. The solo had an alternative five-window clock at +2.28 to +2.52 s, including windows that had selected other positions originally. This ambiguity matters when locating an individual passage.

Every null draw preserved the acoustics within each query and its best match within each whole performance. Only the native elapsed labels were permuted. Across all 720 label assignments for the duet, six gave a catalogue maximum of at least four (exact p = 6/720). Among 9,999 independent pairs of assignments for the two IQs, 90 had a maximum of four or more anywhere across both recordings and all 20 performances. None reached eight. Including the observed arrangement gives the p values in the table. Reversal left each expected song with one agreeing window. Some cyclic label rotations retained all four or eight agreements because shifting a contiguous sequence can preserve its internal clock. The test therefore supports elapsed ordering and relative timing on these catalogue sources. The original source labels predate this analysis, and neither signed-waveform agreement nor intelligible programme audio was tested here.

## Reproduction

Prepare the parent study's frozen queries, mask controls and separate reference features. The scorer verifies their hashes and rechecks the original two-release acoustic maxima before using any new panel result. The second implementation counts neighbours of each possible intercept directly, without sorting, and reproduces both permutation distributions. It requires only the first command’s JSON output.

```sh
study=examples/dec01/direct-acoustics/nov19-duet/received-period/chronology
out=work/nov19-chronology
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/chronology.py" "$out"
python -B "$study/verify.py" "$out" "$out/verification.json"
cmp "$out/result.json" "$study/result.json"
cmp "$out/locations.json" "$study/locations.json"
cmp "$out/verification.json" "$study/verification.json"
```
