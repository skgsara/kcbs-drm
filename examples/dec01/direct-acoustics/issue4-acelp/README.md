# Does the partial-speech treatment from issue 4 survive a local control?

Correctly supplying the three early EVS octets and every fourth complete frame raised median speech intelligibility from 0.317 eSTOI under concealment to 0.575. Limiting pitch gain to 0.90, multiplying fixed innovation gain by 0.85 and muting the newly synthesized high band raised the median to 0.582. These three changes improved waveform correlation on all four sources relative to the stock partial-word decoder. Their eSTOI effect varied by source. [Issue 4](https://github.com/skgsara/kcbs-drm/issues/4) · [Fixed protocol](protocol.md)

| Development speech source | eSTOI, conceal | eSTOI, partial | eSTOI, adjusted | Pearson r, partial → adjusted | Clipped samples, partial → adjusted |
|---|---:|---:|---:|---:|---:|
| Korean, Hyun | 0.341 | 0.574 | 0.567 | 0.191 → 0.272 | 4,919 → 164 |
| During Music | 0.316 | 0.636 | 0.633 | 0.138 → 0.234 | 1,317 → 1 |
| With a Flower | 0.306 | 0.576 | 0.583 | 0.128 → 0.256 | 4,523 → 91 |
| Anticipation | 0.319 | 0.553 | 0.582 | 0.067 → 0.167 | 16,413 → 810 |

Each source was encoded locally. The simulation supplied every fourth frame in full and correctly supplied word octets 1, 4 and 7 on intervening GENERIC and VOICED speech frames. Other intervening modes were concealed. This tests what the synthesis stage can do once the early fields are known. The issue reports correlation 0.851 and zero clipped samples for a different broadcast example. These four recordings gave correlations between 0.167 and 0.272 after adjustment. Clipped samples count both int16 rails. Each score covers the full 32 kHz timeline without shifting or renormalizing. [Complete receipt](result.json)

Run the following from the repository root after preparing the four A1 sources and the stock float codec. The command creates a new working directory, regenerates the streams, verifies input and PCM hashes, builds an isolated trace decoder, and compares its unmodified output byte-for-byte with stock. The trace also checks the gain changes and high-band branch on every eligible subframe or frame.

```sh
OPENBLAS_NUM_THREADS=1 python examples/dec01/direct-acoustics/issue4-acelp/replay.py --out work/issue4-acelp-replay
```
