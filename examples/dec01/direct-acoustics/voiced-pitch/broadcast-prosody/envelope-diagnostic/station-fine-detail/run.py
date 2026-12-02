"""Fit and separately score source-only corrections finer than a third octave."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
STATION = HERE.parent / "station-adaptation"
sys.path.insert(0, str(STATION))
from screen import FIELD, digest, load, save
from prepare import prepare, state
import freeze_station as parent

PIN = "6f5917e081db9a707875d454bc31e44781e236f1b06cf0d7b4855ca70dfdb897"
WORK = FIELD / "station-fine-detail"
old = parent.calibration
fine = load("fine_band_renderer", parent.EST / "estimate.py")
thirds = fine.CENTERS.copy()
# Reuse the unchanged gain synthesis, with the alternate measured grid in
# this separate module instance. The original station predictor keeps its grid.
centers = 125 * 2. ** (np.arange(29) / 6)
band_bins = ((fine.FREQ[None, :] >= centers[:, None] / 2**(1/12)) &
             (fine.FREQ[None, :] < centers[:, None] * 2**(1/12)))
supported = band_bins.any(axis=1)
fine.CENTERS = centers[supported]
fine.BAND_MASK = band_bins[supported].astype(float)
fine.BLEND = np.stack([np.interp(np.log(fine.FREQ[fine.BINS]), np.log(np.r_[100, fine.CENTERS, 3400]), row)
                       for row in np.eye(len(fine.CENTERS) + 2)[1:-1]])
broad = np.column_stack([np.interp(np.log(fine.CENTERS), np.log(np.r_[100, thirds, 3400]), row)
                         for row in np.eye(len(thirds) + 2)[1:-1]])
detail = np.eye(len(fine.CENTERS)) - broad @ np.linalg.pinv(broad)
np.testing.assert_allclose(detail @ broad, 0, atol=1e-12)


def features(x, station_levels):
    return np.column_stack((x, station_levels, station_levels @ detail)).astype(np.float32)


def train():
    import json
    donors = json.loads((STATION / "training.json").read_bytes())["examples"]
    selected = json.loads((STATION / "screen.json").read_bytes())["selected"]
    wanted = {(v["day"], v["t"]): v for v in donors}
    props = state()
    data = []
    for row in selected:
        if (row["day"], row["t"]) not in wanted:
            continue
        with TemporaryDirectory(dir=WORK) as temp:
            record, identity = prepare(row, Path(temp), props)
            assert identity == wanted[row["day"], row["t"]]
            base, _ = parent.adjusted(record["x"], record["active"], record["pitch"], record["carrier"], "received")
            carrier_level = fine.levels(fine.powers(base))
            stock_level = fine.levels(fine.powers(record["stock"]))
            residual = np.clip(stock_level - carrier_level, -18, 18) @ detail
            data.append(dict(x=features(record["x"], carrier_level), active=record["active"], residual=residual))
    assert len(data) == 7
    model = old.fit(data, True)
    np.savez_compressed(WORK / "weights.npz", **model)
    save(HERE / "training.json", dict(protocol=PIN, code=digest(Path(__file__)),
         station_training=digest(STATION / "training.json"), weights=digest(WORK / "weights.npz"),
         supported_centers_hz=fine.CENTERS.tolist(), detail_dimensions=int(np.linalg.matrix_rank(detail, tol=1e-10))))


def forecast():
    import json
    training = json.loads((HERE / "training.json").read_bytes())
    assert digest(WORK / "weights.npz") == training["weights"]
    with np.load(WORK / "weights.npz", allow_pickle=False) as z:
        model = dict(z)
    sealed = json.loads((STATION / "held.json").read_bytes())["files"]
    cases = {}
    for name in ("kss", "fleurs", "nov28"):
        x, active, pitch, wave = parent.native(name)
        base, _ = parent.adjusted(x, active, pitch, wave, "received")
        assert parent.rawhash(base) == sealed[name]["arms"]["received"]["pcm"]
        before = fine.levels(fine.powers(base))
        high = np.clip(.5 * (old.predict(features(x, before), model) @ detail), -6, 6)
        high[~active] = 0
        wrong = high.copy()
        wrong[active] = np.roll(high[active], active.sum() // 2, axis=0)
        outcomes = {}
        for arm, gains in (("received", high), ("rotated", wrong)):
            signed, health = fine.waveform(base, gains, active)
            assert health["filled_silent_words"] == health["rails"] == 0 and health["peak"] <= 31456
            np.save(WORK / f"{name}-{arm}.npy", signed, allow_pickle=False)
            outcomes[arm] = dict(pcm=parent.rawhash(signed), **health)
        cases[name] = dict(baseline=parent.rawhash(base), arms=outcomes)
    save(HERE / "forecasts.json", dict(training=digest(HERE / "training.json"), cases=cases))


def score():
    import json
    import soundfile as sf
    evaluator = load("fine_station_eval", STATION / "evaluate_station.py").scorer()
    snapshot = json.loads((HERE / "forecasts.json").read_bytes())
    assert snapshot["training"] == digest(HERE / "training.json")
    results = {}
    for name, case in snapshot["cases"].items():
        waves = {arm: np.load(WORK / f"{name}-{arm}.npy", allow_pickle=False, mmap_mode="r")
                 for arm in case["arms"]}
        for arm, samples in waves.items():
            assert parent.rawhash(samples) == case["arms"][arm]["pcm"]
        waves["baseline"] = parent.render(name, "received")[0]
        assert parent.rawhash(waves["baseline"]) == case["baseline"]
        if name != "nov28":
            results[name] = evaluator.held_scores(name, waves)
            continue
        panels, sources = evaluator.radio_scores(waves)
        am = evaluator.load_module("detail_displacement", evaluator.AC / "simulcast-validation/sideband-reference/listening/compare.py")
        full, rate = sf.read(evaluator.FIELD / "simulcast-validation/comparison/6100.wav")
        assert rate == 12000
        for definition, reference in (("full", full), ("lower", am.sidebands()["lower"])):
            for a, b in evaluator.PANELS:
                section = slice(32000 * a, 32000 * b)
                shifted = am.aligned(reference, a + 5, section.stop - section.start)
                panels[definition]["panels"][f"{a}-{b}"]["displaced_estoi"] = evaluator.estoi(shifted, waves["received"][section])
        results[name] = dict(sources=sources, radio=panels)
    save(HERE / "results.json", dict(forecasts=digest(HERE / "forecasts.json"), cases=results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("train", "forecast", "score"))
    args = parser.parse_args()
    assert digest(HERE / "protocol.md") == PIN
    WORK.mkdir(exist_ok=True)
    {"train": train, "forecast": forecast, "score": score}[args.stage]()
