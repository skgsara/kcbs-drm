# Do the directly observed signed innovations carry the clock-pip sequence?

The independent 2016 aircheck produced **zero observable signed innovation samples** during all four pips in the tested decoder layouts. The 2010 aircheck supplied 58, 57 and 58 nonzero samples in the three short windows, and 772 in the long window. At its known clock, the strongest of the nine candidate frequency pairs was 825/1650 Hz. The original audio’s measured tones near 550/1101 Hz remained clear. These two results failed the registered transfer requirement. The March recording was therefore left unscored for this cue. [Direct measurements and sample counts](transfer.json) · [Independent original-audio measurements](../transfer.json)

| Stock projection | Correct frequency pair at supplied time | Passed frequency, cadence and wrong-time tests |
|---|---:|---:|
| Original four 550/1100 Hz sequences | 1/4 | 0/4 |
| Four independently randomized 550/1100 Hz sequences | 3/4 | 0/4 |
| Eight other frequencies, including the octave alias | 6/8 | 0/8 |
| Two domestic airchecks | 0/2, with one unmeasurable | 0/2 |

The extractor reads exact nonzero signed samples from supported ACELP or GSC innovation fields and uses their 12.8 kHz sample clock. Six centered native words contributed to each short pip and 80 to the long one in the synthetic trials, with one long trial having 79 supported words. Moving the test clock away from a tone often left too few directly observed samples to evaluate the comparison. The experiment required enough incorrect clocks to distinguish a timing detection from the availability of innovation data. [Procedure and requirements](protocol.md) · [Implementation](transfer.py)

Run from the repository root after the [previous authored calibration and download of the two reference files](../README.md). Each output path must be new. No March data is required.

```sh
s=examples/dec01/direct-acoustics/march-signon/hour-pips/direct
w=work/dec02-spectrum/march-signon/hour-pips
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$s/transfer.py" \
 "$w/direct-replay" "$w/direct-replay.json"
cmp "$w/direct-replay.json" "$s/transfer.json"
```
