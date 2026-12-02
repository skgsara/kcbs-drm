# Bundled-pitch speech from independent KCBS receptions

The graph-free speech output correlated **0.831322** between the 3205 kHz member and 6140 kHz Edogawa receivers over the fixed 62.02 seconds. Moving Edogawa five seconds forward reduced this to −0.002843. The earlier graph-based pitch profile scored 0.844376 on the same words. Both receivers supplied identical carried octets at all 142,928 shared positions. These measurements compare the two reconstructions of one transmission. [Native reception comparison](../../README.md) · [Signed counts, source hashes and audio-level measurements](results.json)

| Shared native sample population | Duration | Bundled pitch correlation | Matching signed samples |
| --- | ---: | ---: | ---: |
| Every jointly complete 22-octet word | 129.56 s | 0.848454 | 19,842 / 4,145,920 |
| At least one second of common context on either side | 79.40 s | 0.838844 | 13,026 / 2,540,800 |
| Fixed subset with a five-second displacement control | 62.02 s | 0.831322 | 9,278 / 1,984,640 |
| Same subset with Edogawa five seconds later | 62.02 s | −0.002843 | 4,395 / 1,984,640 |

The two radio outputs had zero identical complete PCM words. On the matched subset, all 655 words with a pitch estimate had exactly the same estimated frequency on both receivers. Signed correlation on these words was 0.99167. The other 2,446 words had no pitch estimate on either receiver and correlated 0.50268. Before harmonic synthesis, the signed bundled base estimates correlated 0.83717 over the full matched subset.

The retained member base covered 43,712,000 samples. Its full unscaled harmonic waveform peaked at 71,475.12, yielding a final gain of 0.440097. The Edogawa peak was 30,692.65, yielding gain 1.0. On matched words, member RMS was 44.24% of Edogawa RMS. Scaling the Edogawa output with the known final gain ratio reduced relative waveform RMS error from 1.534 to 0.579. A separate scale fit on the first half reduced the later half's error from 1.547 to 0.602.

The verifier first reproduced all 5,657,600 signed samples in the complete Edogawa speech WAV from the [ordinary combined command](../README.md). It then used the member's verified complete base WAV and its own received pitch trajectory. The calculation streamed unchanged and harmonic sections over the entire file, retaining only the overlapping 176.80-second interval before applying the measured whole-file gain and integer rounding. All gap samples in this interval remained silent. [Comparison implementation](compare.py)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
    examples/receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/speech/compare.py
```
