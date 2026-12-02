# Pitch when only one TCX layout could signal a period

A calibration learned from seven stock music recordings improved one-semitone agreement on the **second** November 27 excerpt from 101 to 129 of 553 measurable CD frames. On its 283 frames for which just one layout would have an active long-term predictor, the count rose from 39 to 64. On the first excerpt the overall result fell by a single frame, from 320 to 319 of 473. The study required both excerpts to hold or improve. It retained the original receiver model. [Scored frames by flag and audio source](results.json)

Six of eight source-disjoint instrumental or choral excerpts improved, and two tied. The median paired gain was 1.53 percentage points. Across the two radio excerpts the one-active group yielded 86 correct estimates in 362 measurable frames, compared with 62 for the original receiver and 66 for the two-second shift. Each of the two independent IQ frequencies reproduced the same rate at every frame of both passages. The stock-donor ratios describe the evidence for an acoustic period under the visible flags. The available signal still leaves the layout ambiguous. [Acoustic calibration and frozen IQ forecasts](forecast.json) · [Registered criteria](protocol.md)

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/conditional-period
out=work/conditional-period-replay
OPENBLAS_NUM_THREADS=1 python -B "$study/conditional_predict.py" "$out"
OPENBLAS_NUM_THREADS=1 python -B "$study/evaluate.py" "$out" "$out/results.json"
```
