"""Inspect two explicitly derived eight-band summaries over exact joint support."""
from functools import lru_cache
import json

import numpy as np

from stock import HERE, WORK, sha
from support import BAND_EDGES_HZ, joint

WIDTH = np.diff(BAND_EDGES_HZ[:9]).astype(float)
WIDTH /= WIDTH.sum()


def descriptors(db):
    # Geometric mean over the 8 target amplitudes and bandwidth-weighted RMS of those same targets.
    return np.c_[db.mean(axis=1), 10 * np.log10(10**(db / 10) @ WIDTH)]


@lru_cache(maxsize=2000)
def ranges(key):
    samples = 20 * joint(key).astype(float)
    endpoints = np.stack((samples.min(axis=0), samples.max(axis=0)))
    exact = np.ptp(descriptors(samples), axis=0)
    independent = np.ptp(descriptors(endpoints), axis=0)
    assert np.all(exact <= independent + 1e-12)
    return exact, independent


def main():
    prior = json.loads((HERE/"radio.json").read_text())
    inventory = {}
    for name, info in prior["sources"].items():
        path = WORK/(name+"-low-bands.npz")
        assert sha(path) == info["export_sha256"]
        with np.load(path) as z:
            keys = z["selector_mask_value"]
            counts = np.bincount(z["support_id"], minlength=len(keys))
        actual, box, comparator = [], [], []
        for q in keys:
            lo, wide = ranges(tuple(map(int, q)))
            baseline, _ = ranges((*map(int, q[:2]), 0, 0, 0, 0))
            actual.append(lo); box.append(wide); comparator.append(baseline)
        average = lambda a: np.average(a, axis=0, weights=counts).tolist()
        inventory[name] = dict(actual_joint_width_db=average(actual), marginal_box_width_db=average(box),
                               mean_without_selector_bits_width_db=average(comparator))
    result = dict(stock_targets_only=True, radio_sha256=sha(HERE/"radio.json"), code_sha256=sha(HERE/"aggregate.py"),
                  point_order=["arithmetic mean of eight dB target levels",
                               "bandwidth-weighted RMS of the eight excitation amplitude targets, expressed in dB"],
                  widths=inventory)
    (HERE/"aggregate.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
