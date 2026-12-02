# What the last two GENERIC speech subframes reveal

In the 6140 kHz recording, the IQ determines the change in pitch period across the last two 5 ms subframes of 2,832 GENERIC words. In 2,400 of those words, two possible absolute periods remain. For example, the first word in the figure permits either 49.50 to 46.75 or 63.50 to 60.75 core samples. Both give exactly −2.75 samples. This describes the transmitted EVS speech predictor. [3GPP field reader](../../../../scripts/evs_generic_pitch.py) · [Validation results](result.json)

![Two predictor-frequency alternatives per word and the directly measured period changes on a 220 ms stretch at 6140 kHz](6140-pairs.png)

The plot starts at native tick 131371424, slot 16. This is the longest consecutive run in that recording with two distinct absolute periods and one exact change in every word. Each line connects the third and fourth subframes of a single 20 ms word. A rise in frequency corresponds to a shorter period. [Plotting script](plot.py)

| Diversity reception | GENERIC words | Late subframes | Words with two distinct pairs | Exact period changes | Exact changes with two distinct pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3205 kHz | 1,591 | 3,182 | 925 | 1,560 | 894 |
| 6140 kHz | 2,883 | 5,766 | 2,451 | 2,832 | 2,400 |
| November 19 raw IQ | 3,745 | 7,490 | 1,142 | 3,686 | 1,083 |

The receiver report points to the archive in `direct_generic_pitch.file`. Each row has its native tick, 20 ms slot and original mode octet. The array `lag_samples[row, branch, subframe]` gives periods in samples at the 12.8 kHz core rate. Branches 0 and 1 use the extended and restrained quantizers. Both subframe values in a branch use the same quantizer. An unavailable value is NaN. The signed `exact_change_samples` is the fourth period minus the third when every possible branch gives the same difference. The receiver uses the received bits of the earlier period fields to rule out quantizers. The reader includes the standard's reset to 64 samples for an invalid early absolute index. [Quantizer and receipt tests](../../../../scripts/test_evs_generic_pitch.py)

All 5,096 observed pairs in four open speech controls contained the stock decoder’s exact pair. We also measured the pitch independently from stock-decoded PCM using centered 40 ms YIN windows. The acoustic comparison counts a match if either allowed period is within one semitone. The shuffled controls permuted whole pairs within each exact received mode. They used 31 different permutations per source. [Registered method](protocol.md) · [Inputs and detailed results](result.json)

| Speech source | Stock pairs matched | Periodic acoustic windows | Either period within one semitone | Mean after shuffle |
| --- | ---: | ---: | ---: | ---: |
| Korean, Hyun | 2,180 | 1,173 | 84.6% | 23.6% |
| During Music | 938 | 418 | 92.1% | 25.1% |
| With a Flower | 795 | 435 | 80.2% | 26.3% |
| Anticipation | 1,183 | 467 | 92.3% | 17.2% |

Using neighboring speech words to select a single pair improved the average stock-branch match rate to 69.3%. Its four-source average acoustic pitch accuracy was similar to always choosing the restrained pair. The whole-waveform median eSTOI was 0.3104, with 0.2406 on Korean and a target of 0.60 for each. The receiver exports the directly observed alternatives. [Estimator, baselines and waveform results](estimate/README.md)

From the repository root, with the open A1 speech and receiver projections prepared as described in the prior VOICED study, run the commands below. The first command recompiles and runs the stock pitch tracer. The second reads only a receiver output archive. [Control preparation](../voiced-pitch/README.md)

```sh
d=examples/dec01/direct-acoustics/generic-pitch
OPENBLAS_NUM_THREADS=1 python -B "$d/evaluate.py" work/generic-pitch-result.json
python -B "$d/plot.py" work/6140-diversity/diversity/transport/generic-pitch-pairs.npz work/6140-generic-pitch.png
```
