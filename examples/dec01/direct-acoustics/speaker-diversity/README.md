# Does training on more Korean interviewees improve the speech estimate?

Eight previously unseen interviewees each supplied one minute of speech to a separately received RF test. Continuing the older spectrum model on eight new training voices raised median paired eSTOI by **0.0014** against its starting weights. Four of the eight test voices improved. The 95% speaker-bootstrap interval ran from −0.0007 to +0.0053. The registered transfer requirement was at least +0.010 with six improvements. The Korean reading also declined from 0.3026 to 0.3005. The receiver retains the stronger waveform-trained option. [All per-source scores](held-out-analysis.md) · [Waveform-trained comparison on the same test IQs](../waveform-speech-objective/level-calibration/README.md)

Each arm saw 32 minutes of fresh Korean donor speech across eight named people. One arm used new recordings of familiar voices, the other used the same recording number and times for eight previously unseen training voices matched by age and sex. Both used the same starting weights, English examples, update order and number of optimizer steps. The eight test interviewees belonged to a third group. Their native receptions accounted for 4,800 source packets and 528,000 directly carried octets. Both fitting runs and all 13 frozen spectrum predictions reproduced byte for byte on a repeat run. [Study protocol](protocol.md) · [Training sources](training-sources.json)

## Reproduce

Use the source recordings, EVS binaries, finite Dream receiver and frozen duration-study inputs named in the scripts. Run from the project root with a fresh working directory. The two preparation steps create disjoint donor and receiver fixtures. The stock decoder and reference PCM for the test voices enter through the final scoring command.

```sh
study=examples/dec01/direct-acoustics/speaker-diversity
work=work/dec02-spectrum/speaker-diversity-replay
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B "$study/prepare.py" --output "$work/donors" --receipt "$work/training-sources.json"
python -B "$study/holdout.py" --work "$work/holdouts"
python -B "$study/fit.py" "$work" "$work/out/fold-0"
python -B "$study/predict.py" "$work" "$work/out/fold-0"
python -B "$study/score.py" "$work" "$work/results.json"
cmp "$study/results.json" "$work/results.json"
```
