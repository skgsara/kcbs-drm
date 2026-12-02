"""Estimate broadband music level from received TCX gain ranges and validate on broadcast IQ."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
QUALITY = HERE.parent / "on-air-music-quality"
sys.path.insert(0, str(QUALITY))
import evaluate as quality
from predict import DONORS, PROJECTIONS, VISIBLE, digest, infer_one, model, train

gain_path = HERE.parent / "tcx-gain-pcm/evaluate.py"
spec = importlib.util.spec_from_file_location("gain_study", gain_path)
gain_study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gain_study)


def rms_db(frames):
    power = np.square(frames.astype(np.float64)).mean(axis=1)
    return 10 * np.log10(np.maximum(power, 1.0))


def features(words, mask):
    slots, low, high = gain_study.observations(words, mask)
    values = np.column_stack(((low + high) / 2, high - low))
    if not len(slots):
        return slots, np.empty((0, 4))
    # Summing by the real slot coordinates excludes non-TCX neighbors.
    prefix = np.vstack((np.zeros(2), np.cumsum(values, axis=0)))
    left, right = np.searchsorted(slots, slots - 2), np.searchsorted(slots, slots + 3)
    smooth = (prefix[right] - prefix[left]) / (right - left)[:, None]
    raw = np.column_stack((values, smooth))
    return slots, (raw - raw.mean(axis=0)) / np.maximum(raw.std(axis=0), 1)


def fit_level(cache, originals):
    predictors, targets, weights = [], [], []
    for (name, _), original in zip(DONORS, originals, strict=True):
        words, mask, pcm, hashes = gain_study.prepare(name, cache)
        if hashes["pcm_sha256"] != original["pcm_sha256"] or hashes["g192_sha256"] != original["stream_sha256"]:
            raise ValueError(f"donor inputs differ for {name}")
        slots, x = features(words, mask)
        y = rms_db(pcm.reshape(-1, model.HOP))[slots]
        predictors.append(x)
        targets.append(y - y.mean())
        weights.append(np.full(len(slots), 1 / len(slots)))
    return Ridge(alpha=1, fit_intercept=False).fit(np.vstack(predictors), np.concatenate(targets),
                                                  sample_weight=np.concatenate(weights))


def infer_level(base, fit, projection):
    coords = base["coordinates"]
    with np.load(projection, allow_pickle=False) as src:
        keep = src["direct_octet_mask"][:, :, VISIBLE].all(axis=2)
        observed = src["direct_octets"][keep]
        expected = (src["ticks"][:, None] * 20 + np.arange(20))[keep]
        if not np.array_equal(coords, expected):
            raise ValueError("baseline and gain predictions use different coordinates")
        words = np.where(VISIBLE, observed, np.uint8(0))
    original = base["arms"]["ordered"]
    audio = original["waveform"]
    unaltered_levels = rms_db(audio)
    arms = {"uncorrected": original}
    predictions = {}
    for arm in ("level", "shuffled_level"):
        predictions[arm] = np.full(len(words), np.nan)
        arms[arm] = dict(log_bands=original["log_bands"], waveform=audio.copy())
    runs = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    for run in runs:
        chunk = words[run]
        slots, x = features(chunk, np.broadcast_to(VISIBLE, chunk.shape))
        if not len(slots):
            continue
        target = fit.predict(x) + unaltered_levels[run[slots]].mean()
        shuffled = target.copy()
        rng = np.random.default_rng([20261217, int(coords[run[0]])])
        for mode in np.unique(chunk[slots, 0]):
            same = np.flatnonzero(chunk[slots, 0] == mode)
            shuffled[same] = rng.permutation(target[same])
        centers = (np.arange(len(run)) + 0.5) * model.HOP - 0.5
        sample = np.arange(len(run) * model.HOP)
        for arm, estimate in (("level", target), ("shuffled_level", shuffled)):
            change = np.zeros(len(run))
            change[slots] = np.clip(estimate - unaltered_levels[run[slots]], -12, 12)
            scale = 10 ** (np.interp(sample, centers, change) / 20)
            arms[arm]["waveform"][run] *= scale.reshape(-1, model.HOP)
            predictions[arm][run[slots]] = estimate
    return dict(base, arms=arms), predictions


def plot_level(path, estimate, ids, pcm, subset):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    time = (subset + 0.5) / 50
    slots = np.searchsorted(estimate["coordinates"], ids[subset])
    original = rms_db(pcm.reshape(-1, model.HOP)[subset])
    fig, axes = plt.subplots(2, 1, figsize=(10, 4.9), sharex=True, sharey=True, layout="constrained")
    for ax, arm, name, color in zip(axes, ("uncorrected", "level"),
                                    ("Original estimate", "Estimate with received gain ranges"),
                                    ("#9c531a", "#006c70"), strict=True):
        y = rms_db(estimate["arms"][arm]["waveform"][slots])
        # The acoustic model estimates relative dynamics. Center each whole
        # passage independently and keep unsmoothed 20 ms frame samples.
        ax.plot(time, original - np.median(original), color="#5d6673", linewidth=1, alpha=.72,
                label="Historical reference")
        ax.plot(time, y - np.median(y), color=color, linewidth=1.15, label=name)
        ax.set_ylabel("Relative RMS (dB)")
        ax.grid(axis="y", color="#d6d9db", lw=.65)
        ax.legend(loc="lower left", ncols=2, fontsize=8, framealpha=.94)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].set_title("Music level from the 3205 kHz IQ · November 27", loc="left")
    axes[-1].set_xlabel("Time in the historical programme timeline (seconds)")
    axes[-1].set_xlim(time[0], time[-1])
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--a1", type=Path, default=model.BASELINE)
    parser.add_argument("--native", type=Path, default=model.ROOT / "work/dec01-iq/nov27-research")
    parser.add_argument("--plot", type=Path, help="save the comparison of relative levels for the primary 3205 kHz test")
    args = parser.parse_args()
    if digest(HERE / "protocol.md") != "0887a7111c917b053e0acb2854443a14b044c5e53acd824d6e3a992117c6a239":
        raise ValueError("registered experiment changed")
    with threadpool_limits(limits=1):
        spectrum, donors = train(args.a1)
        level = fit_level(args.a1, donors)
        estimates = {}
        for band, (iq_sha, direct_sha) in PROJECTIONS.items():
            iq = args.native / f"KCBS2_20261127T061722Z_{band}kHz_IQ.wav"
            source = args.native / f"rf-{band}/transport/direct-slots.npz"
            if digest(source) != direct_sha or digest(iq) != iq_sha:
                raise ValueError(f"unrecognized {band} kHz IQ or projection")
            estimates[band] = infer_level(infer_one(spectrum, source), level, source)
        # Every level, gain and sample is fixed before opening the reference.
        ids, classes, pcm, blocks, good, historical = quality.reference()
        labels = model.spectral_labels(pcm)
        results, subsets = {}, {}
        for band, (estimate, predicted) in estimates.items():
            scored, subset = quality.assess(estimate, ids, classes, pcm, labels)
            subsets[band] = subset
            slots = np.searchsorted(estimate["coordinates"], ids[subset])
            idx = slots[np.isfinite(predicted["level"][slots])]
            reference_slots = np.searchsorted(ids, estimate["coordinates"][idx])
            targets = rms_db(pcm.reshape(-1, model.HOP)[reference_slots])
            scored["tcx_gain_frames"] = len(idx)
            scored["tcx_level_spearman"] = {
                name: quality.correlation(values[idx], targets) for name, values in predicted.items()
            }
            scored["projection_sha256"] = PROJECTIONS[band][1]
            results[band] = scored
        quality.erasure_curves(blocks, good, pcm, results, subsets)
        if args.plot:
            plot_level(args.plot, estimates["3205"][0], ids, pcm, subsets["3205"])
    receipt = dict(donors=donors, coefficients_db=level.coef_.tolist(), receivers=results,
                   historical_reference=historical, code_sha256=digest(Path(__file__)),
                   protocol_sha256=digest(HERE / "protocol.md"))
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
