# TCX20 residual on the deployed signed music waveform

The TCX20 correction lowered historical *My Happy Country* error from 8.928 to 8.882 dB, and improved both November 19 performances. Error increased by 0.062 dB on the second November 27 CD excerpt. The median gain across sixteen held artists was 0.009 dB, below the registered 0.10 dB. The receiver keeps its existing half-hop music model. [Registered experiment](protocol.md) · [Complete waveform scores and uncertainty](waveform-scores.json)

| Broadcast comparison | Existing signed error, dB | TCX20 error, dB | Master gain, dB (95% one-second block interval) | Gain against intact EVS stock, dB |
| --- | ---: | ---: | ---: | ---: |
| Nov 27 historical reference, 12 s | 8.928 | 8.882 | +0.046 (+0.035, +0.057) | — |
| Nov 27 first CD passage, 12 s | 10.518 | 10.471 | +0.047 (+0.025, +0.069) | +0.052 |
| Nov 27 second CD passage, 12 s | 15.657 | 15.719 | −0.062 (−0.091, −0.031) | −0.078 |
| Nov 19 duet, 6 s | 9.373 | 9.335 | +0.038 (−0.0004, +0.079) | +0.051 |
| Nov 19 solo, 101.08 received seconds in a 110 s span | 11.861 | 11.814 | +0.047 (+0.036, +0.059) | +0.055 |

Eleven of sixteen held artists improved. The paired artist-bootstrap interval on the median gain was 0.000–0.038 dB. Two tracks had no eligible TCX20 words and matched the existing output exactly. Against the training-mean and two-second displacement controls, the median artist advantages were 0.010 and 0.019 dB respectively. The historical comparison also favored the input-conditioned predictions by 0.029 and 0.041 dB. Signed stock errors on all three programmes remained above their 25% erasure thresholds. These measurements assess spectral reconstruction, with no change to the count of verified codec words. [Parent score definitions](../score-protocol.md) · [Per-artist, displacement, gap and intact-stock results](waveform-scores.json)

All 112 training artists were processed through the production half-hop layer. Ninety-four contained eligible, active TCX20 observations on the registered training grid, contributing 82,861 paired 10 ms windows. Each contributing track had equal weight. Eight predetermined development artists selected strength 0.7, with 0.008 dB median gain before final fitting. Neither a model choice nor a strength was selected using these broadcast or held-artist comparisons. The same broadcast passages and held artists have been used in earlier experiments. [Signed training waveforms and source receipts](prepared.json) · [Development and final fit](fit.json) · [Published weights](weights.npz)

Every forecast preserved native coordinates, all PCM in other modes, and the 446 unreceived solo words. Both November 27 frequency inputs yielded identical arrays on their common 1,320-word span. An independent replay from native observations regenerated the deployed signed baseline and candidate point for point over both November 27 inputs, the November 19 duet and the 110-second solo. The November 19 comparisons use the registered native projections and archival reference clocks. No candidate reached a signed rail. [Pre-score waveform seal](forecasts.json) · [Native replay receipt](verification.json)

Run the following in the repository's Python environment from this directory, with the parent half-hop training preparation, projections, FMA stock and offline scoring references available. The first three stages use the training cohort and native observations. The scoring command opens the held targets. Baseline and candidate audio stay on the same 32 kHz sample clock.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python prepare.py
python train.py
python freeze.py
python score.py
python verify.py
```
