# Reproduce the bass fundamental comparison

Use the stock 13.2 kb/s encoder and original November 19 receiver runs from the existing bass/vocal source comparison. Its open SiSEC MUSDB18 preview archive supplies the mixed audio and studio stems. The two independently separated archive-performance references and the native first-word coordinates are the existing fixed-clock comparisons. Install the pinned librosa and NumPy versions used by that study. The conditional model fit needs scikit-learn. The numerical NPZ predictor uses NumPy and SciPy at inference. [Original source preparation and dependencies](../reproduce.md) · [Solo native IQ and reference clocks](../../pcm-fingerprints/solo/stems/reproduce.md)

From the repository root, run the pipeline in a fresh ignored work subdirectory. `prepare.py` alone emits original studio bass labels only for training identities. The held mixture arrays contain only the 22 direct octets. `prepare.py --targets` requires the sealed forecasts before it extracts held-out studio bass and vocal labels.

```sh
base=work/dec02-spectrum/music-period-trajectory/performance-stems
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/performance-stems/bass-fundamental
export PYTHONPATH="$base/deps"
export NUMBA_CACHE_DIR="$PWD/$base/numba"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/prepare.py"
python -B "$study/fit.py"
python -B "$study/forecast.py"
python -B "$study/prepare.py" --targets
python -B "$study/score.py"
python -B "$study/verify.py"
```

Each ignored `forecasts/{duet,solo}.npz` contains complete native-rate signed PCM16 in `new_pcm`, its phase and gap-matched previous playback in `original_pcm`, and a control based on studio pitch prevalence in `prior_pcm`. Each word spans 640 samples at 32 kHz. The two prior full WAVs must match the existing ordinary IQ repeat-rate receiver before any new forecast can be sealed. Pitch estimates for all frequentist comparisons are back-measured from the signed samples with pYIN at the original native centers. The ordered controls come from the numerical note estimates.

```sh
python -B - <<'PY'
from pathlib import Path
import numpy as np
from scipy.io import wavfile
root = Path("work/dec02-spectrum/music-period-trajectory/performance-stems/bass-fundamental")
for recording in ("duet", "solo"):
    with np.load(root / "forecasts" / (recording + ".npz"), allow_pickle=False) as forecasts:
        wavfile.write(root / (recording + "-bass-study.wav"), 32000, forecasts["new_pcm"])
PY
```
