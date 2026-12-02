# Reproducing the upper-partial experiment

From the repository root, use the project Python environment and the pinned FMA stock archives under `work/dec02-spectrum/music-artist-diversity/stock`. Each archive contains the directly carried 22-octet projection and signed 32 kHz stock PCM from the same open recording. Artist and genre selections are recorded in the original registry. Fitting excludes every artist marked test. The eight highest training track IDs within their respective genres calibrate probabilities separately from the 104-artist fit.

The code below rebuilds the numerical model and all signed forecasts in a fresh directory. The two original November 27 IQs and sealed normal receiver products, previous independent authored receptions, and the original seven-source broadband, bass and repeat-rate assets must be present. The forecast imports the seven-source renderer `scripts/kcbs_music_refinement.py` and its published coefficients. The separate 119-recording profile is evaluated in the [artist-diversity study](../../../music-donor-spectrum/artist-diversity/README.md). The forecast script feeds the FMA test artists' directly carried words through the same signal chain. Its test-loader opens only the word array, and it verifies the archive checksum as a binary integrity check. It checks all four independent frequency or filler pairs before closing the forecast seal.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/pitched-components
out=work/upper-partial-replay
mkdir -p "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/train.py" prepare "$out/donors" --workers 2
python -B "$study/train.py" fit "$out/donors" --out "$out/model"
python -B "$study/forecast.py" "$out/model" "$out/forecast"
cmp "$out/model/fit.json" "$study/fit.json"
cmp "$out/forecast/seal.json" "$study/forecast.json"
```

The comparison-only scoring commands below may run after verifying the complete forecast seal. The FMA scorer also verifies that the 16 artists being measured were absent from training and probability calibration via the registered source roster and memberships. The second CD retains the previously fixed absolute time on the same independently published performance and comprises the disjoint ten seconds at native word 2631294050.

```sh
pin=$(sha256sum "$study/forecast.json" | cut -d' ' -f1)
python -B "$study/score_partials.py" "$out/forecast" "$pin" "$out/eight-and-radio.json"
python -B "$study/fma_score.py" "$out/forecast" "$pin" "$out/fma.json"
python -B "$study/change.py" "$out/forecast" "$pin" "$out/changes.json"
```

To reproduce the additional source-only transfer, provide one original 12 kHz stereo IQ WAV per invocation. A fresh output directory receives the native receiver and frozen bass result, the experimental upper waveform and a per-run coverage receipt. This diagnostic reports no performance score for an unlabelled input.

```sh
python -B "$study/raw_check.py" "$iq" work/upper-original --dream work/dream-clear-control/dream
```
