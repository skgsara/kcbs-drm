"""Check the frozen gain trajectory against held Korean speech after removing fixed band colour."""
import json

import numpy as np
from scipy.io import wavfile

from evaluate_station import ARMS, scorer
from freeze_station import HERE, digest, native, predict, rawhash, schedule, weights
from estimate import CENTERS, levels, powers, waveform


def correlations(x, y):
    # Leave any constant band unscored. Both inputs have already been centered.
    numerator = (x * y).sum(axis=0)
    norm = np.sqrt((x ** 2).sum(axis=0) * (y ** 2).sum(axis=0))
    corr = np.divide(numerator, norm, out=np.zeros_like(norm), where=norm > 1e-12)
    pooled = float(numerator.sum() / np.sqrt((x ** 2).sum() * (y ** 2).sum())) if norm.any() else None
    return dict(pooled=pooled, per_band=[float(c) if n > 1e-12 else None for c, n in zip(corr, norm)])


def diagnostic(gains, target, groups):
    target_mean = target.mean(axis=0)
    estimate_mean = gains.mean(axis=0)
    dy = target - target_mean
    dx = gains - estimate_mean
    win_x, win_y = [], []
    for hops in groups:
        if len(hops) >= 2:
            win_x.append(gains[hops] - gains[hops].mean(axis=0))
            win_y.append(target[hops] - target[hops].mean(axis=0))
    return dict(mae_db=float(np.abs(gains - target).mean()),
                mae_per_band_db=np.abs(gains - target).mean(axis=0).tolist(),
                fixed_band_mean_error_db=float(np.abs(estimate_mean - target_mean).mean()),
                centered_mae_db=float(np.abs(dx - dy).mean()),
                zero_gain_centered_mae_db=float(np.abs(dy).mean()),
                centered_correlation=correlations(dx, dy),
                within_reading_centered_correlation=correlations(np.concatenate(win_x), np.concatenate(win_y)))


def measure(name, held, evaluator):
    x, active, pitch, base = native(name)
    location, registry_pin, _ = evaluator.COHORT[name]
    base_dir = evaluator.FIELD / location
    registry = evaluator.read(evaluator.checked(base_dir / "frozen.json", registry_pin))
    item = registry["files"]["stock"]
    rate, target = wavfile.read(evaluator.checked(base_dir / item["path"], item["sha256"]), mmap=True)
    if rate != 32000 or base.shape != target.shape or target.dtype != np.int16:
        raise ValueError(f"Different signed stock clock for {name}")
    residual = levels(powers(target)) - levels(powers(base))
    if residual.shape != (len(active), len(CENTERS)):
        raise ValueError(f"Different gain clock for {name}")
    clipped = np.clip(residual, -18.0, 18.0)[active]
    coordinates = np.flatnonzero(active) * 320
    groups = [np.flatnonzero((coordinates >= u["start_sample"]) & (coordinates < u["end_sample"]))
              for u in registry["utterances"]]
    arms = {}
    for arm in ARMS:
        model = weights()["shuffled" if arm == "shuffled" else "received"]
        curve = schedule(predict(x, model), active, pitch, .5, 1.)
        if arm == "rotated":
            curve[active] = np.roll(curve[active], active.sum() // 2, axis=0)
        # Verify that this diagnostic used the exact gains which rendered the signed forecast.
        signed, _ = waveform(base, curve, active)
        if rawhash(signed) != held["arms"][arm]["pcm"]:
            raise ValueError(f"Different {name}/{arm} gain schedule")
        arms[arm] = diagnostic(curve[active], clipped, groups)
        if arm == "received":
            static = np.broadcast_to(curve[active].mean(axis=0), clipped.shape)
            arms["candidate_temporal_mean_per_band"] = dict(mae_db=float(np.abs(static - clipped).mean()))
    return dict(active_hops=int(active.sum()), total_hops=len(active),
                active_hops_in_readings=sum(map(len, groups)), readings=len(groups),
                stock_sha256=item["sha256"], zero_gain_mae_db=float(np.abs(clipped).mean()),
                fraction_of_targets_clipped=float((np.abs(residual[active]) > 18.).mean()), arms=arms)


def main():
    evaluator = scorer()
    held_path = HERE / "held.json"
    frozen = json.loads(held_path.read_bytes())
    source = digest(held_path)
    prior = json.loads((HERE / "results.json").read_bytes())
    if prior["forecasts"] != source:
        raise ValueError("Waveform scores and gain diagnostics use different forecasts")
    results = {name: measure(name, frozen["files"][name], evaluator) for name in ("kss", "fleurs")}
    if digest(held_path) != source:
        raise ValueError("Held forecasts changed during comparison")
    evaluator.save(HERE / "held-levels.json", dict(forecasts=source, waveform_results=digest(HERE / "results.json"),
                   code=digest(HERE / "held_levels.py"), centers_hz=CENTERS.tolist(), results=results))


if __name__ == "__main__":
    main()
