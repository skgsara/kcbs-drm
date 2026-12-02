# Timing of first-phone syllable onsets on eight new voices and broadcast IQ

**The donor-calibrated detector matched 243 of 295 AM-consensus syllable-onset estimates within 50 ms on the 79 seconds of broadcast.** It made 343 predictions, with precision **0.708**, recall **0.824** and F1 **0.762**. The strongest of 199 whole-panel wrong clocks scored **0.470** and the strongest of 199 two-second-block wrong clocks scored **0.467**. The two sidebands agreed at F1 0.878. The untreated speech and rotated-pitch controls scored 0.773 and 0.760 against the same consensus. The selected pitch treatment did not improve onset F1. [All donor and radio results](results.json) · [Full event tracks](events.npz) · [Independent AM sideband times](sideband-events.npz) · [Bipartite count audit](audit.json)

| DRM seconds | AM-consensus onsets | Receiver predictions | Matches | F1 | Median matching error |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6–12 | 20 | 28 | 18 | 0.750 | 8.3 ms |
| 38–51 | 48 | 55 | 38 | 0.738 | 6.9 ms |
| 54–114 | 227 | 260 | 187 | 0.768 | 11.4 ms |

On eight four-minute Korean interviews from speakers excluded from both folds of the initial timing study, the new estimator matched **2,626 of 4,996 manually marked first-phone syllable onsets** in 835.7 s of annotated lexical speech. Pooled precision was 0.796, recall 0.526 and F1 **0.633**. Median speaker F1 was **0.650**, above the registered threshold of 0.55. The original 4 dB envelope-rise detector scored 0.431, a uniform train scored 0.346, and the strongest of the 199 local time displacements scored 0.404. [Registered revision](protocol.md) · [Earlier onset outcome](../README.md)

For each detected nucleus, the predictor estimates the interval back to the first phone from the shape of the preceding energy rise and the previous nucleus interval. The original eight development speakers selected ridge regression with penalty 0.01. The 31 models were compared by leaving each entire development voice out. Both the selected model and complete held and broadcast event tracks were frozen before opening the new held annotations. On the broadcast the reference comes from two separately demodulated sidebands of the same AM reception. The result identifies acoustic timing with a known error rate on annotated speech. No syllable identity or transcript is available. [Model coefficients](model.json) · [Model selection](fit.json) · [Source and event seal](seal.json)

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous/syllable-timing/onset
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fit.py"
python -B "$study/score.py"
```
