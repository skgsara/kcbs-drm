"""Directly compare the existing estimator feature with each enumerated centroid."""
import json
from pathlib import Path
import sys

import numpy as np

from stock import HERE, ROOT, sha, words, KNOWN, MASK, file_map
from support import BAND_MEANS, MEAN_OFFSET, TILT, fields, moments
from radio import FILES

ESTIMATOR = HERE.parents[1] / "voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator"
sys.path.insert(0, str(ESTIMATOR))
from estimate import gain_features


def compare(w, mask):
    old = gain_features(w, mask)
    row, _, signature = fields(w, mask)
    use = np.isfinite(old[row]).all(axis=1)
    row, signature = row[use], signature[use]
    point = np.column_stack([old[row, i] + BAND_MEANS[i-1] for i in range(1, 9)])
    point += old[row, 0, None] + MEAN_OFFSET[0] - TILT
    largest = 0
    for key in np.unique(signature, axis=0):
        selected = np.all(key == signature, axis=1)
        delta = 20 * (point[selected] - moments(tuple(map(int, key)))["centroid"])
        largest = max(largest, float(np.abs(delta).max()))
    assert largest < 0.00002
    return dict(words_with_all_old_features=len(row), max_abs_numeric_difference_db=largest)


def main():
    authored = {}
    for name in KNOWN:
        w = words(file_map(name)[0])
        authored[name] = compare(w, np.broadcast_to(MASK, w.shape))
    radio = {}
    for name, folder in FILES.items():
        report = json.loads((folder/"report.json").read_text())
        proj = (report.get("diversity", {}).get("direct_slots") or report["direct_slots"])["file"]
        with np.load(folder/proj, allow_pickle=False) as z:
            radio[name] = compare(z["direct_octets"].reshape(-1,33), z["direct_octet_mask"].reshape(-1,33))
    result = dict(existing_gsc_feature_sha256=sha(ESTIMATOR/"estimate.py"), comparison_sha256=sha(Path(__file__)),
                  support_sha256=sha(HERE/"support.py"), authored=authored, radio=radio)
    (HERE/"old-centroid.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
