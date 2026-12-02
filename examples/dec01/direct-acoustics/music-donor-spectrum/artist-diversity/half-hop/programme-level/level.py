"""Learn bounded broadband gain on signed, single-IQ programme music."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d, convolve1d

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evaluate as scoring

PROTOCOL = "3a295afd99bec5a6a944bb4aeb18b4659e69bbb823b7cc5bb3a76231a246601d"
PRIOR = scoring.WORK / "mode-residual"
FREQ = 50 * np.arange(1, 160)
BANDS = [(50, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000)]


def features(wave):
    spectrum = scoring.levels(wave)
    band = [spectrum[:, (lo <= FREQ) & (FREQ < hi)].mean(axis=1) for lo, hi in BANDS]
    samples = wave.astype(float)
    rms = np.sqrt(np.mean(samples ** 2, axis=1))
    peak = np.max(np.abs(samples), axis=1)
    rms_db = 20 * np.log10(1 + rms)
    local = np.column_stack([*band, rms_db, 20 * np.log10(1 + peak) - rms_db])
    short = uniform_filter1d(local, 25, axis=0, mode="nearest")
    long = uniform_filter1d(local, 101, axis=0, mode="nearest")
    return np.column_stack((local, local - short, local - long, long)), spectrum.mean(axis=1)


def training(row):
    name = row["name"]
    path = PRIOR / "training" / (name + ".npy")
    scoring.checked(path, row["signed"])
    wave = np.load(path, allow_pickle=False)
    path = scoring.STUDY / "stock" / (name + ".npz")
    scoring.checked(path, row["source"])
    with np.load(path, allow_pickle=False) as archive:
        target = archive["stock"]
    assert wave.shape == target.shape == (row["words"], 640)
    return wave, target


def moments(row):
    wave, target = training(row)
    x, spectrum = features(wave)
    ix = np.flatnonzero(scoring.active(target)[::2]) * 2
    x = x[ix]
    y = scoring.levels(target[ix]).mean(axis=1) - spectrum[ix]
    return (x.mean(0), y.mean(), x.T @ x / len(x), x.T @ y / len(x))


def fit(stats):
    center, intercept, xx, xy = (np.mean(col, axis=0) for col in zip(*stats))
    cov = xx - np.outer(center, center)
    scale = np.sqrt(np.maximum(.01, np.diag(cov)))
    coef = np.linalg.solve(cov / np.outer(scale, scale) + .10 * np.eye(len(scale)),
                           (xy - center * intercept) / scale)
    return dict(center=center, scale=scale, coef=coef, intercept=intercept)


def forecast_gain(wave, model):
    x, _ = features(wave)
    db = (x - model["center"]) / model["scale"] @ model["coef"] + model["intercept"]
    return convolve1d(np.clip(db, -9, 9), np.array([1, 2, 3, 2, 1]) / 9, mode="nearest")


def apply_gain(wave, db):
    """Interpolate at word centers. Cap both ends of any interpolated gain segment."""
    if not np.any(db):
        return wave.copy()
    peaks = np.abs(wave.astype("i4")).max(axis=1)
    padded = np.pad(peaks, (1, 1), mode="edge")
    neighborhood = np.lib.stride_tricks.sliding_window_view(padded, 3).max(axis=1)
    cap = 20 * np.log10(32766. / np.maximum(neighborhood, 1))
    db = np.minimum(db, cap)
    sample_words = (np.arange(wave.size) + .5) / 640 - .5
    gain = np.interp(sample_words, np.arange(len(db)), db)
    out = np.rint(wave.ravel() * (10 ** (gain / 20)))
    assert np.max(np.abs(out)) <= 32766
    return out.astype("<i2").reshape(wave.shape)


def train():
    scoring.checked(HERE / "protocol.md", PROTOCOL)
    registry = scoring.read(PRIOR / "prepared.json")["sources"]
    assert len(registry) == len({row["artist"] for row in registry}) == 112
    stats = [moments(row) for row in registry]
    development = [row for row in registry if row["development"]]
    assert len(development) == 8
    model = fit([s for s, row in zip(stats, registry, strict=True) if not row["development"]])
    tested = {strength: [] for strength in [0., .25, .50, .75, 1.]}
    for row in development:
        wave, target = training(row)
        gains = forecast_gain(wave, model)
        mask = scoring.active(target)
        truth = scoring.levels(target[mask])
        for strength, values in tested.items():
            signed = apply_gain(wave, strength * gains)
            error = np.sqrt(np.mean((scoring.levels(signed[mask]) - truth) ** 2, axis=1))
            values.append(float(error.mean()))
    median = {k: float(np.median(np.array(v) - tested[0.])) for k, v in tested.items()}
    strength = min(median, key=median.get)
    model = fit(stats)
    np.savez(HERE / "weights.npz", **model, strength=strength)
    scoring.save(HERE / "fit.json", dict(protocol=PROTOCOL, source_registry=scoring.checked(PRIOR / "prepared.json"),
        code=scoring.checked(Path(__file__)), weights=scoring.checked(HERE / "weights.npz"),
        artists=len(registry), dev_artists=[v["artist"] for v in development], dev_errors=tested,
        median_change=median, strength=strength, training_mean_db=float(model["intercept"])))


def synthesize(wave, mask, model):
    waves = {k: np.zeros_like(wave) for k in scoring.ARMS}
    edges = np.nonzero(np.diff(np.r_[False, mask, False]))[0]
    for first, stop in edges.reshape(-1, 2):
        part = wave[first:stop]
        gain = forecast_gain(part, model)
        fixed = np.full(len(part), np.clip(model["intercept"], -9, 9))
        for key, curve in [("baseline", np.zeros(len(part))), ("corrected", gain),
                           ("renderer", fixed), ("shuffle", np.roll(gain, 100))]:
            waves[key][first:stop] = apply_gain(part, float(model["strength"]) * curve)
    assert np.array_equal(waves["baseline"], wave)
    return waves


def emit(name, row, model):
    path = scoring.WORK / "forecasts" / row["file"]
    scoring.checked(path, row["sha256"])
    with np.load(path, allow_pickle=False) as z:
        wave, received, coords = z["corrected"], z["received"], z["coordinates"]
    assert np.array_equal(coords, coords[0] + np.arange(len(coords))) and not wave[~received].any()
    waves = synthesize(wave, received, model)
    info = dict(prior=row["sha256"], first=int(coords[0]), words=len(coords), received=int(received.sum()),
                mask=scoring.raw(received), audio={k: scoring.raw(v) for k, v in waves.items()},
                rails={k: int(np.isin(v, [-32768, 32767]).sum()) for k, v in waves.items()})
    return waves, info


def sealed(score):
    scoring.checked(HERE / "protocol.md", PROTOCOL)
    params = HERE / "weights.npz"
    fit_receipt = scoring.read(HERE / "fit.json")
    scoring.checked(params, fit_receipt["weights"])
    assert fit_receipt["code"] == scoring.checked(Path(__file__))
    with np.load(params, allow_pickle=False) as z:
        model = dict(z)
    prior = HERE.parent / "forecasts.json"
    registry = scoring.read(prior)["forecasts"]
    assert len(registry) == 20
    waves, rows, coords = {}, {}, {}
    for name, row in registry.items():
        waves[name], rows[name] = emit(name, row, model)
        coords[name] = rows[name]["first"]
    seal = dict(protocol=PROTOCOL, model=scoring.checked(params), prior=scoring.checked(prior),
                fit=scoring.checked(HERE / "fit.json"), cases=rows)
    for arm in scoring.ARMS:
        np.testing.assert_array_equal(waves["3205"][arm][:1320], waves["6140"][arm][:1320])
    if not score:
        scoring.save(HERE / "forecasts.json", seal)
        return
    assert scoring.read(HERE / "forecasts.json") == seal
    radio = scoring.performances(waves, coords)
    artists = {name: scoring.compare(waves[name], target, scoring.active(target))
               for name, target in scoring.fma_cases()}
    deltas = np.array([[v["corrected_gain_over"][k]["full_db"] for k in ("baseline", "renderer", "shuffle")]
                       for v in artists.values()])
    old = scoring.read(HERE.parent / "waveform-scores.json")
    for name, r in artists.items():
        assert abs(r["arms"]["baseline"]["full_db"] - old["fma"][name]["arms"]["corrected"]["full_db"]) < .001
    result = dict(protocol=PROTOCOL, seal=scoring.checked(HERE / "forecasts.json"),
                  parent_scorer=scoring.checked(HERE.parent / "evaluate.py"), radio=radio, artists=artists,
                  median_gain=dict(zip(("baseline", "fixed", "displaced"), np.median(deltas, axis=0))),
                  improved_artists=int((deltas[:, 0] > 0).sum()))
    scoring.save(HERE / "results.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("train", "freeze", "score"))
    args = parser.parse_args()
    if args.stage == "train":
        train()
    else:
        sealed(score=args.stage == "score")
