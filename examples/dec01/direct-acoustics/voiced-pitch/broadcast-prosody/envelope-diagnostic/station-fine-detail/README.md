# Predicting finer spectral detail from the same seven KCBS speech donors

The additional sixth-octave correction gained an average of **0.00061 eSTOI** on the two November 28 passages over the fifteen-band station model. On the first passage a time-shifted gain schedule scored higher. On the independent Korean readings the median changes were −0.00025 for KSS and −0.00202 for FLEURS. The single-IQ listening profile retains the fifteen-band correction. [Registered comparison](protocol.md) · [All reading scores and broadcast controls](results.json)

The fit used the seven 24-second November 15 training clips selected for the station model. It projected the 28 measured sixth-octave levels onto 13 dimensions that cannot be obtained by interpolating the fifteen broader gains. Its inputs were the observed EVS fields and spectra of the estimated speech. The baseline WAV reproduced the station model's sealed signed samples before any comparison. All six candidate and rotated-control streams preserved the original silence and stayed inside signed headroom. [Training geometry and model hash](training.json) · [Sealed forecasts](forecasts.json)

| Source | Fifteen-band station speech | Additional fine correction | Rotated fine correction |
| --- | ---: | ---: | ---: |
| 57–76 s, full AM | 0.31167 | 0.31169 | 0.31199 |
| 95–114 s, full AM | 0.27121 | 0.27241 | 0.27192 |
| 57–76 s, lower sideband | 0.31695 | 0.31752 | 0.31705 |
| 95–114 s, lower sideband | 0.27394 | 0.27450 | 0.27476 |

Only 13/32 KSS and 3/24 FLEURS readings improved. In the earlier offline experiment, supplying the true sixth-octave levels from an independent recording exceeded 0.63 on all six broadcast passages. This fit measured how much of that detail can be estimated from the present features and 168 seconds of training. [Reference-guided resolution measurement](../fine-resolution/README.md) · [Parent station model](../station-adaptation/README.md)

With the parent station inputs available, run these steps in order from the repository root. Training regenerates the model under `work/dec02-spectrum/station-fine-detail`, and the prediction step writes the signed arrays used for scoring.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-fine-detail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/run.py" train
python -B "$study/run.py" forecast
python -B "$study/run.py" score
```
