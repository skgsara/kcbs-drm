# Spectral changes in a November 28 KCBS DRM broadcast

A receiver using only the centred 6140 kHz DRM IQ predicted changes in relative energy across nine audio bands during a 38-second passage. The comparison with a separate 6100 kHz AM reception gave a mean temporal correlation of **0.327** in 200 ms bins. The best of 199 controls retaining the exact transmitted mode sequence reached **0.266**. The ordering of the other directly received octets carried acoustic information on this passage. [Registration](protocol.md) · [Frozen inference receipt](inference.json) · [Measurements and controls](result.json)

| Comparison | Bins | Mean band correlation |
|---|---:|---:|
| DRM estimate vs AM at the published offset | 190 | 0.327 |
| First / second 19 seconds | 95 each | 0.339 / 0.321 |
| Exact-mode shuffles, median / maximum of 199 | 190 each | 0.208 / 0.266 |
| Displaced AM, median / maximum of 153 | 190 each | 0.001 / 0.088 |
| Earlier independently calibrated mode template | 184 | 0.288 |
| Upper vs lower AM sideband shape | 190 | 0.817 |

![All 38 seconds of spectral shape. Each row shows deviations over time for one band.](spectral-shape.png)

Each color row is standardized separately within its band and reception for display. The score averages nine Pearson correlations over time. The model had the strongest agreement at 2,800–3,400 Hz (0.533) and the weakest at 950–1,250 Hz (0.067). Mean broadband level was removed before scoring. All six complete 6-second reference windows passed the published AM carrier, modulation and bandwidth checks. The strongest line lay within 54 Hz of nominal on all 37 whole seconds inside the interval. AM sideband agreement is a check on this reference's radio quality. [Scorer](evaluate.py) · [Original AM receiver](../../../nov28/four-frequency/member-100239/receive_am.py)

The spectral model was trained on three English readers and English RAVDESS speech. It received the 22 directly observed octets in each of 1,900 consecutive slots, plus one context slot on either side. Its coefficients were fixed before this experiment. The mode sequence included 81 TCX/HQ octets. All exact-mode controls preserved the current, preceding and following modes used by the predictor. The estimates and controls were written and hashed before the AM file was acquired. The ordered estimate exceeded the 99th percentiles of the mode-preserving and displaced controls by 0.076 and 0.247 respectively. These permutations also disrupt within-mode temporal structure. The control maxima describe this passage. [Donor model](../partial-speech-rf/README.md) · [DRM-only predictor](predict.py)

The original timing study selected the offset of −5.26 seconds on an earlier interval, and had already confirmed this particular passage at 200 ms resolution. Its published 184-bin result was reproduced with its original templates and coverage rule. The present spectral model covered all 190 bins. A five-minute native pass received service A00002, 742 CRC-assigned data units and 247 complete groups. DRM seconds 76–114, counted from the first slot of group 43914151, correspond to seconds 70.74–108.74 of the separate AM file. The two originals have no clock headers. The result applies to coarse spectral changes in this previously selected passage. It leaves 20 ms frame alignment, decoded words, programme identity, waveform fidelity and intelligibility unverified. [Earlier timing study and provenance](../../../nov28/four-frequency/member-100239/README.md)

An independent check recomputed the 190 × 9 predictions from the saved 32-band estimates and recomputed the AM features directly from the published PCM. It reproduced the ordered correlation, both halves and both sets of control quantiles. It also verified all 1,902 direct masks and the mode sequence under every permutation.

## Reproduction

Use the repository Python environment, patched finite-input Dream and the model NPZ from the partial-speech-rf donor preparation. Use a fresh work directory. The CF32 wrapper copies every little-endian I/Q float into a stereo IEEE-float WAV at the original rate. The predictor verifies every sample against the release file. The freeze step writes all 199 controls and the ordered prediction together. [Original public CF32 files](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28)

```sh
d=examples/dec01/direct-acoustics/simulcast-validation
w=work/simulcast-validation-replay
model=work/dec02-spectrum/partial-speech-rf/model.npz
release=https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
curl -fL "$release/6140-12k.cf32" -o "$w/6140-12k.cf32"
python -B - "$w" <<'PY'
import hashlib, sys
from pathlib import Path
import numpy as np
import soundfile as sf
w = Path(sys.argv[1])
raw = (w / "6140-12k.cf32").read_bytes()
assert hashlib.sha256(raw).hexdigest() == "0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
sf.write(w / "6140-iq.wav", np.frombuffer(raw, "<f4").reshape(3600000, 2), 12000, subtype="FLOAT")
PY
python -B scripts/receive_drm_iq.py "$w/6140-iq.wav" "$w/receiver" --dream work/dream-clear-control/dream
python -B "$d/predict.py" "$w/6140-12k.cf32" "$w/receiver" "$model" "$w/frozen"
cmp "$d/inference.json" "$w/frozen/inference.json"
curl -fL "$release/6100-12k.cf32" -o "$w/6100-12k.cf32"
python -B "$d/evaluate.py" "$w/frozen" "$w/6100-12k.cf32" "$w/comparison"
cmp "$d/result.json" "$w/comparison/result.json"
python -B "$d/plot.py" "$w/frozen/spectra.npz" "$w/comparison/6100.wav" "$w/spectral-shape.png"
```

A later test measured correlation directly on the synthesized WAV and reproduced the coarse spectral result. A separate pulse test then established a subframe offset on two independent halves, enabling a held-out 19-second measurement on the delivered PCM16. [Waveform spectra](waveform-shape/README.md) · [Pulse timing and receiver waveform](pulse-envelope/README.md)
