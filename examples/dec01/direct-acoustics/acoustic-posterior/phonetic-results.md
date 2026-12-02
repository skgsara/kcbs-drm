# Korean acoustic-class agreement on the frozen receiver waveforms

The donor-distilled estimator brought the Korean recognizer's acoustic-class probabilities closer to their independently timed AM counterparts on both November 28 passages. Its three-family divergence decreased by 0.0726 and 0.1474 nats from the released receiver. FLEURS also improved against the released and spectral-only controls. KSS missed the registered criterion, so the phonetic test did not trigger open word recognition. [Registered method](phonetic-metric.md) · [Per-family and per-reading results](phonetic-results.json)

| Reference and interval | Released receiver | Spectral-only training | Distilled candidate | Candidate shifted 2 s |
|---|---:|---:|---:|---:|
| KSS stock, 32 readings | 1.9679 | **1.9216** | 1.9683 | 2.4350 |
| Forced-SWB FLEURS stock, 24 readings | 1.8946 | 1.8498 | **1.8187** | 2.2370 |
| November 28 AM, 57–76 s | 2.0617 | 2.0124 | **1.9892** | 2.1071 |
| November 28 AM, 95–114 s | 2.1100 | 2.0711 | **1.9625** | 2.1543 |

Numbers are reference-to-forecast Kullback–Leibler divergence in nats. Lower values mean closer class probabilities. Each reading score equally weights three systems of acoustic classes (initial consonant, vowel and final consonant) after averaging frames with the target's confidence. The authored rows show the medians of the reading scores. Each radio row describes one complete 19-second passage on the fixed AM reference clock. The wrong-time column rotates each candidate sequence by two seconds inside the original reading or radio passage.

On KSS, 18 of 32 readings improved over release and 15 improved over spectral-only training. Median paired candidate-minus-release change was −0.0204 nats (95% bootstrap interval −0.0891 to 0.0616). The prespecified median across readings was 1.9683, slightly above the released value of 1.9679. The paired median and the difference of the separate medians measure different things. On FLEURS, 16 of 24 improved over release and 15 over spectral-only training, with median paired changes −0.0350 (−0.0933 to 0.0139) and −0.0289 (−0.0460 to 0.0052). These results concern the timing and distribution of a fixed Korean model's acoustic classes. They do not establish that listeners can identify words in broadcast playback.

All twelve forecast class sequences were frozen before deriving the four independent target sequences. Rerunning the scorer produced the same complete score file. A separate implementation verified all 1,044 native family scores to within 3.25 × 10⁻¹⁴ nats. Five-frame averages from the two baseline DRM and two AM series reproduced the 756 previously published 100 ms radio bins within 2.95 × 10⁻⁷. The final phonetic score SHA-256 is `1dc59b58aa8a078535d6d7d861e7e8e92afbc0b676b4407adbf6eef8453ba59f`. [Earlier radio control](../korean-ctc/phonetic/README.md) · [Teacher and independent extraction](teacher.md)

From the repository root, after the complete study waveform forecast exists, use the stock, AM and model assets from the earlier registered experiments. The first command accepts the frozen forecast before the reference stage loads the comparison audio.

```sh
study=examples/dec01/direct-acoustics/acoustic-posterior
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=work/dec02-spectrum/vocoder-tools
/workspace/.venv/bin/python -B "$study/phonetic_score.py" forecast
/workspace/.venv/bin/python -B "$study/phonetic_score.py" references
/workspace/.venv/bin/python -B "$study/phonetic_score.py" score
```
