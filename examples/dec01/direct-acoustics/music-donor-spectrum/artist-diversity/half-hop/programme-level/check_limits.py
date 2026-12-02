"""Check the numerical enclosure with known gains and separate scalar minimization."""
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

from limits import HERE, limits, scoring


def check():
    rng = np.random.default_rng(2241)
    wave = rng.integers(-4000, 4000, size=(24, 640), dtype=np.int16)
    mask = np.ones(len(wave), bool)
    planted = limits(wave, 2 * wave, mask)
    assert planted["bands"][1]["lower"] < .0001 and planted["bands"][1]["feasible"] < .025
    erased = limits(np.zeros_like(wave), wave, mask)
    for row in erased["bands"].values():
        np.testing.assert_allclose([row["lower"], row["feasible"]], erased["unadjusted_db"], atol=.0001)
    pinned = scoring.read(HERE.parent / "forecasts.json")["forecasts"]["3205"]
    path = scoring.WORK / "forecasts" / pinned["file"]
    scoring.checked(path, pinned["sha256"])
    with np.load(path, allow_pickle=False) as z:
        sample = z["corrected"][120:720:30]
    truth = scoring.history()[::30]
    measured = limits(sample, truth, np.ones(len(truth), bool))
    spectrum = np.abs(np.fft.rfft(sample.astype(float) * scoring.WINDOW, axis=1))[:, 1:160]
    reference = scoring.levels(truth)
    report = {}
    for k in (1, 4, 16):
        sums = np.zeros(len(sample))
        for bins in np.array_split(np.arange(159), k):
            for idx, mag in enumerate(spectrum):
                a, r = mag[bins], reference[idx, bins].astype(float)
                def squared(db):
                    yy = 20 * np.log10(1 + 10**(db/20) * a)
                    return float(np.sum((yy - r)**2))
                answer = minimize_scalar(squared, bounds=(-60., 60.), method="bounded")
                assert answer.success
                sums[idx] += answer.fun
        best = float(np.sqrt(sums/159).mean())
        lower, upper = (measured["bands"][k][key] for key in ("lower", "feasible"))
        assert lower - 1e-6 <= best <= upper + 1e-6
        report[k] = dict(lower=lower, independent_optimum=best, feasible=upper)
    scoring.save(HERE / "limit-check.json", dict(code=scoring.checked(Path(__file__)),
        method=scoring.checked(HERE / "limits.py"), real_words=len(sample), real_subset=report,
        planted_gain=planted["bands"][1], erased_word_db=erased["unadjusted_db"]))


if __name__ == "__main__":
    check()
