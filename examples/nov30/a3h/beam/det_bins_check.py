"""Receipt: a3hlib.det_bins equals pulse.determined_bins (the reference implementation).

    python3 work/a3h/beam/det_bins_check.py     # -> results/det_bins_check.json
Records: the LR frames of the first 40 case groups (clear) plus two copies with random j4..j7.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from a3hlib import RESULTS, term_probe, det_bins, LR_MODES, json_dump  # noqa: E402
from pulse import determined_bins  # noqa: E402

Z = np.load(RESULTS/'cases.npz')
rng = np.random.default_rng(1)
fr = Z['clear'][:40].reshape(-1, 33)
fr = fr[np.isin(fr[:, 0], LR_MODES)]
big = np.repeat(fr[None], 3, 0).reshape(-1, 33).copy()
big[len(fr):, 1 + np.array([12, 15, 18, 21])] = rng.integers(0, 256, (len(big) - len(fr), 4))
with term_probe() as tp:
    rec = tp.light(big, stop_at_pulses=True)
out = dict(n_records=int(len(rec)), n_pulses_valid=int((rec['kind'] == 1).sum()), horizons={})
for b in (104, 128, 152, 176, 200, 224, 248, 256):
    a, c = det_bins(rec, b), determined_bins(rec, b)
    out['horizons'][b] = dict(equal=bool((a == c).all()), mean_det_bins=round(float(a.sum(1).mean()), 1))
json_dump(out, RESULTS/'det_bins_check.json')
print(out)
