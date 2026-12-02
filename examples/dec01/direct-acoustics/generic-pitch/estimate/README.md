# Estimating the late GENERIC pitch branch

Across four public development recordings, the estimator selected the stock decoder's late pitch pair on **69.3%** of ambiguous words, averaged over recordings. Always choosing the restrained pair gave **58.9%**. Shuffling which received words were neighbors within each exact mode gave **56.6%**. The ordered estimate improved stock agreement on every recording. It uses the physical bounds on the preceding subframe and selects a whole allowed late pair by continuity with neighboring GENERIC and VOICED periods. The chosen pair remains an acoustic estimate. [Registered estimator](protocol.md) · [Counts, confusion matrices and measurements](receipt.json)

| Source | Ambiguous words | Exact stock branch, ordered | Restrained | Shuffled | Within one semitone of acoustic YIN, ordered | Restrained | Shuffled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean, Hyun | 1,787 | 67.7% | 52.0% | 49.8% | 69.4% | 56.0% | 45.0% |
| During Music | 503 | 65.4% | 61.8% | 63.2% | 90.9% | 93.8% | 86.4% |
| With a Flower | 696 | 81.2% | 75.1% | 66.1% | 75.2% | 77.6% | 61.7% |
| Anticipation | 988 | 62.8% | 46.6% | 47.1% | 83.3% | 91.0% | 61.2% |
| **Source mean** | | **69.3%** | **58.9%** | **56.6%** | **79.7%** | **79.6%** | **63.6%** |

Only words with two distinct, fully received late alternatives enter the comparison. Stock agreement uses both 5 ms subframes together. The independent YIN comparison uses 2,156 periodic late-subframe windows in the decoded waveform. Korean YIN agreement improved by 13.4 percentage points over the restrained control, while each English reading declined. The equal-source mean improvement over that control was only **0.10 percentage points**. All four exceeded their chronology shuffle. [Physical alternatives](../evaluate.py) · [Acoustic reference procedure](../../voiced-pitch/trajectory/evaluate.py)

The model uses no training audio or target waveform. It compares candidate sf2 periods to the physically admissible sf1 interval, then minimizes capped squared semitone changes across genuinely adjacent words. In the control, each word retains its own candidates and physical constraints while its neighbors are reassigned. The receipt reports the average of 31 shuffles. [Estimator](select_branch.py) · [Scorer](evaluate_branch.py)

In the matched 32-band waveform renderer, adding estimated late GENERIC feedback raised Korean whole-recording eSTOI from 0.2379 to **0.2406** and median eSTOI from 0.3066 to **0.3104**. The median paired improvement over always choosing the restrained pair was only **0.0003**. Korean remained above 75% equivalent erasure, while the English results corresponded to 67.2–70.1%. The waveform experiment fell short of its material gain and intelligibility thresholds. [Matched waveform results](waveform/result.json)

From the repository root, prepare the four A1 development streams and matching stock PCM, then run in the project Python environment. The scorer verifies source hashes and requires its instrumented stock decoder to reproduce the reference PCM. [Source preparation](../../issue4-acelp/README.md)

```sh
d=examples/dec01/direct-acoustics/generic-pitch/estimate
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/evaluate_branch.py" --output work/dec02-spectrum/generic-estimate-replay.json
cmp "$d/receipt.json" work/dec02-spectrum/generic-estimate-replay.json
```
