"""Bound the spectrally optimal per-word gains even when a reference supplies them."""
from pathlib import Path

import numpy as np

from level import HERE, scoring

BAND_COUNTS = (1, 2, 4, 8, 16, 32, 64, 159)


def limits(samples, target, take):
    """Independent monotone intervals enclose every gain from zero to infinity."""
    query = abs(np.fft.rfft(samples[take].astype(float) * scoring.WINDOW, axis=1)[:, 1:160])
    truth = scoring.levels(target[take]).astype(float)
    words, bins = query.shape
    starts = {k: np.array([g[0] for g in np.array_split(np.arange(bins), k)]) for k in BAND_COUNTS}
    lower = {k: np.full((words, k), np.inf) for k in starts}
    upper = {k: np.full((words, k), np.inf) for k in starts}
    previous = -truth
    for db in [*np.arange(-60., 60.25, .25), np.inf]:
        if np.isinf(db):
            current = np.where(query > 0, np.inf, -truth)
        else:
            current = (20 / np.log(10)) * np.log1p(query * 10 ** (db / 20)) - truth
        bounds = np.maximum(np.maximum(previous, -current), 0) ** 2
        for k, groups in starts.items():
            lower[k] = np.minimum(lower[k], np.add.reduceat(bounds, groups, axis=1))
            # A band shares one gain. Compare the two endpoints as two whole bands.
            if db == -60.:
                upper[k] = np.minimum(upper[k], np.add.reduceat(previous ** 2, groups, axis=1))
            if np.isfinite(db):
                upper[k] = np.minimum(upper[k], np.add.reduceat(current ** 2, groups, axis=1))
        previous = current
    out = {}
    for k in starts:
        lo = np.sqrt(lower[k].sum(axis=1) / bins)
        hi = np.sqrt(upper[k].sum(axis=1) / bins)
        assert np.all(lo <= hi + 1e-9)
        out[k] = dict(lower=float(lo.mean()), feasible=float(hi.mean()))
    return dict(active=words, reference_sha256=scoring.raw(target),
                unadjusted_db=float(np.sqrt(((scoring.levels(samples[take])-truth)**2).mean(1)).mean()),
                bands=out)


def main():
    prior = scoring.read(HERE.parent / "forecasts.json")["forecasts"]
    def signed(key):
        row = prior[key]
        path = scoring.WORK / "forecasts" / row["file"]
        scoring.checked(path, row["sha256"])
        with np.load(path, allow_pickle=False) as z:
            return z["corrected"], z["coordinates"][0], z["received"]
    synth, _, _ = signed("3205")
    old = scoring.history()
    cases = {"historical": (synth[120:720], old, scoring.active(old), 3.516)}
    for label in ("primary", "second", "duet", "solo"):
        prior_curve, _, _, stock, index, _ = scoring.studio_master(label)
        if label in ("primary", "second"):
            lo = 120 if label == "primary" else 720
            wave, count, mask = synth[lo:lo+600], 600, np.ones(600, bool)
        else:
            wave, first, mask = signed(label)
            count = 300 if label == "duet" else 5500
            lo = int(2597253360-first) if label == "duet" else 0
            wave, mask = wave[lo:lo+count], mask[lo:lo+count]
        truth = stock[index:index+640*count].reshape(-1, 640)
        target = (prior_curve["panels"]["primary-received"]["threshold_25_db"] if label == "solo"
                  else prior_curve["by_offset"]["0"]["curve"]["25"]["mean"])
        cases[label] = (wave, truth, mask & scoring.active(truth), target)
    results = {}
    for label, (wave, truth, mask, goal) in cases.items():
        row = limits(wave, truth, mask)
        row["target_db"] = goal
        row["first_feasible_tested_band_count"] = next((k for k,v in row["bands"].items() if v["feasible"] <= goal), None)
        row["all_certified_above_target"] = [k for k,v in row["bands"].items() if v["lower"] > goal]
        results[label] = row
    scoring.save(HERE / "limits.json", dict(code=scoring.checked(Path(__file__)), results=results))


if __name__ == "__main__":
    main()
