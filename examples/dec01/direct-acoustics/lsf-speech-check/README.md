# Speech synthesis with the received midpoint LSF interpolation weights

Adding the 16 nominal interpolation weights to the speech-envelope predictor gave median eSTOI **0.2375**. The same model family using the original observed features gave **0.2373**. Shuffling only the weights within each exact transmitted mode gave **0.2372**. Across matched source pairs, the median weight advantage was −0.00031 over the baseline and −0.00006 over the shuffle. The test missed its 0.02 material-improvement threshold. [Protocol](protocol.md) · [Results and input fingerprints](result.json)

| Source | Eligible midpoint frames | Original features | With weights | With shuffled weights | With categorical index |
|---|---:|---:|---:|---:|---:|
| Korean, Hyun | 4,751 | 0.1003 | 0.0995 | 0.1012 | 0.1016 |
| During Music | 1,473 | 0.2674 | 0.2674 | 0.2672 | 0.2677 |
| With a Flower | 1,354 | 0.2220 | 0.2229 | 0.2232 | 0.2277 |
| Anticipation | 1,805 | 0.2527 | 0.2520 | 0.2512 | 0.2538 |

The table scores the full recording in each fold. On the 9,383 eligible frames, adding weights changed each source's median acoustic shape error by less than 0.03 dB. The baseline already receives the bits coding the index. This experiment measures the incremental value of the physically decoded representation to this ridge predictor. Converting interpolation weights into a midpoint frequency trajectory also requires the spectral endpoints, and decoder state can override the signalled mix after loss. The Korean and overall 0.60 listening gates were both missed. [Direct weight reader](../../../../scripts/evs_direct_lsf.py) · [Baseline shape predictor](../predicted-lpc/README.md)

With the parent experiment's public training corpora and A1 source cache available, run the following from the repository root using a fresh output file.

```sh
python examples/dec01/direct-acoustics/lsf-speech-check/evaluate.py --output work/lsf-speech-check-replay.json
```
