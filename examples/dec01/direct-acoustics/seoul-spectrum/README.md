# Speech spectrum prediction from 16 Korean interviews

A nonlinear model trained on frames sampled from 64 minutes of spontaneous Korean recordings scored **0.151 eSTOI** on the held-out Korean audiobook. The earlier English-augmented Ridge model scored **0.221** on the same recording. Each of the four development recordings scored higher with its predicted spectra in time order than after shuffling frames within each observed mode. The model fell short of the registered improvement and intelligibility thresholds. [Protocol](protocol.md) · [Scores and source hashes](receipt.json)

| Held-out recording | Earlier Ridge eSTOI | Seoul linear eSTOI | Seoul nonlinear eSTOI | Within-mode shuffle eSTOI | Nonlinear spectral shape error (dB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Korean, Hyun | 0.221 | 0.142 | 0.151 | 0.033 | 7.36 |
| During Music | 0.273 | 0.276 | 0.279 | 0.078 | 7.53 |
| With a Flower | 0.277 | 0.234 | 0.251 | 0.057 | 6.40 |
| Anticipation | 0.298 | 0.282 | 0.274 | 0.084 | 8.20 |
| **Median** | **0.275** | **0.255** | **0.263** | **0.068** | **7.44** |

The nonlinear model's median paired eSTOI change was **+0.006** over its matched linear comparator, **+0.192** over shuffled predictions, and **−0.025** against the earlier Ridge. The registered improvement threshold was +0.030 against the earlier Ridge. Both the median and the Korean score fell below the 0.60 demonstration threshold. Spectral shape error is the median across frames of the RMS error over 32 log-amplitude bands after removing the frame's mean error. [Earlier Ridge](../speech-generalization/README.md) · [Full paired results](receipt.json)

## Recordings and model

The training source was the Seoul Corpus of Spontaneous Speech (Yun et al., 2015, CC BY-NC 2.0). The fixed cohort used the first four minutes of recording 1 for each of 16 interview participants, including pauses and interviewer turns. Exactly 4,000 centers per recording gave 64,000 training frames from 192,000 available. Each fold adapted the model on the three other A1 readings. Cross-project speaker identity is undocumented. Training material, features and regression all differ from the earlier Ridge experiment, so the comparison cannot isolate the effect of training language. [Corpus and attribution](https://www.openslr.org/113/) · [Shared source preparation](../vowel-korean/prepare.py)

The predictors used only the 22 universally observable octets and acoustic controls derived from them. The 860 features include current-frame observations and neighboring frames up to 80 ms on either side. Clean stock-decoded PCM supplied the 32 spectral targets during training and the scoring references during evaluation. Each recording used the same seeded noise-vocoder phases in the ordered and shuffled comparisons. This experiment evaluated locally encoded public recordings. [Scorer](train.py)

## Replay

Place the two OpenSLR archives in `work/dec01-iq/seoul-speech/`. SHA-256 is `62809cbc76651c857f0d1042f7d8678eb53eaf070bd19c91430a4db5b4eb2e30` for `sound.tgz` and `63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b` for `label.tgz`. The shared preparation uses the labels for a separate vowel experiment. The spectrum scorer reads the complete speech bitstreams at fixed centers, independently of vowel labels. Prepare the four hash-pinned clean reference recordings and run from the repository root. [A1 replay](../issue4-acelp/README.md)

```sh
python examples/dec01/direct-acoustics/vowel-korean/prepare.py work/dec01-iq/seoul-speech --workers 2
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  python examples/dec01/direct-acoustics/seoul-spectrum/train.py \
  --output work/dec01-iq/seoul-spectrum-replay.json
```
