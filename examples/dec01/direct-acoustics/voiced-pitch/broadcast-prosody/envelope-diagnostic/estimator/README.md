# Estimating 15 speech-band levels from the received signal

A model trained on eight Seoul speakers improved eSTOI on each speaker when trained on the other three folds. The median improvement was **0.0104**. On words outside the existing harmonic treatment, the mean absolute error of the fifteen band corrections fell from **8.76 to 6.54 dB**. The eight audio sources contain 24,000 native EVS words and eight minutes of 32 kHz speech. Each training pair uses the current signed receiver waveform and the stock EVS decode of that speaker. On every source, all 3,000 cropped RF words agreed with the independently saved programme projection. [Studio inputs and hashes](studio.json) · [Speaker-excluded comparison](training.json)

The model predicts one correction per band every 10 ms. It reads relative levels from the signed carrier and uses received mode, FEC, joint gain, innovation energy, GSC gain indices, LSF midpoint and endpoint intervals, pitch and neighboring words. Calibration chose a ridge model with 128 nonlinear features at half strength. Applied gains are bounded to ±9 dB. A 40 ms Hann transform retains carrier phase while interpolating the gains from 100 to 3,400 Hz. The output preserves silent words. The comparison arm rotates the same gain vectors by half a recording. [Study design](protocol.md) · [Estimator](estimate.py) · [Calibration weights](weights.npz) · [Signed waveform hashes](forecasts.json)

## Held-out speech and broadcast audio

The paired median eSTOI gain was **0.0170** on KSS (31 of 32 utterances improved) and **0.0176** on FLEURS (23 of 24 improved). The corresponding median gains over the rotated predictions were 0.0351 and 0.0268. None of the 56 utterances reached 0.60. The table gives the full-AM measurements and the separate lower-sideband baseline and estimate for the same intervals. [Per-utterance and sideband results](results.json)

| November 28 passage | Full AM, current | Full AM, estimate | Full AM, rotated | Lower sideband, current | Lower sideband, estimate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 57–76 s | .3033 | .3053 | .2904 | .3076 | .3095 |
| 95–114 s | .2578 | .2580 | .2493 | .2596 | .2606 |
| 6–12 s | .2703 | .2748 | .2691 | .2609 | .2635 |
| 38–51 s | .2798 | .2856 | .2713 | .2731 | .2780 |
| 54–57 s | .3109 | .3123 | .2946 | .2896 | .2920 |
| 76–95 s | .2887 | .2817 | .2752 | .2733 | .2672 |

Both primary passages favored the time-matched gains. Their mean improvement was 0.00113 against full AM and 0.00150 against the lower sideband, below the preregistered 0.005. The four other passages had duration-weighted changes of −0.00063 and −0.00070. Every output respected the 31,456 headroom ceiling and preserved empty words. The study stopped at the held comparison. The experimental output has no verified recovery of programme words. [Waveform reader and gates](score.py)

To reproduce the study in the project Python environment, run the following from this directory after preparing the existing speaker-diversity and harmonic playback fixtures. The reference PCM and AM enter the calibration and scoring commands. Forecast generation reads the received fields, baseline waveforms and fitted parameters.

```sh
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=1
python -B prepare.py
python -B train.py
python -B freeze.py
python -B score.py
```
