"""Plot the longest uninterrupted run of VOICED pitch bounds in each receiver export."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def longest_run(path):
    with np.load(path, allow_pickle=False) as archive:
        lower, upper = archive["lag_low"], archive["lag_high"]
        words = 20 * archive["ticks"].astype(np.int64) + archive["slots"]
    visible = np.isfinite(lower) & np.isfinite(upper)
    steps = (4 * words[:, None] + np.arange(4))[visible]
    if not len(steps):
        raise ValueError(f"no bounded VOICED subframes in {path}")
    runs = np.split(np.arange(len(steps)), np.flatnonzero(np.diff(steps) != 1) + 1)
    run = max(runs, key=len)
    return int(steps[run[0]]), 12800.0 / upper[visible][run], 12800.0 / lower[visible][run]


def aligned_estimates(path, first, length):
    with np.load(path, allow_pickle=False) as archive:
        words = 20 * archive["ticks"].astype(np.int64) + archive["slots"]
        coords = (4 * words[:, None] + np.arange(4)).ravel()
        hz = archive["estimated_pitch_hz"].ravel()
    estimates = np.full(length, np.nan)
    keep = (coords >= first) & (coords < first + length)
    estimates[coords[keep] - first] = hz[keep]
    return estimates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_3205", type=Path)
    parser.add_argument("archive_6140", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--estimates", type=Path, nargs=2, metavar=("EST_3205", "EST_6140"),
                        help="overlay the separate across-word acoustic estimates from both receivers")
    args = parser.parse_args()
    fig, axes = plt.subplots(2, figsize=(8, 4.8), constrained_layout=True, sharex=True, sharey=True)
    fig.suptitle("Pitch ranges in consecutive VOICED-mode frames", fontsize=15)
    for ax, path, label, estimate in zip(axes, (args.archive_3205, args.archive_6140), ("3205", "6140"),
                                         args.estimates or (None, None), strict=True):
        start, low, high = longest_run(path)
        tick, slot = divmod(start // 4, 20)
        times = np.arange(len(low) + 1) * 5
        ax.fill_between(times, np.r_[low, low[-1]], np.r_[high, high[-1]], step="post",
                        color="#a9cde3", edgecolor="#22597c", linewidth=0.8, label="Received range")
        if estimate is not None:
            hz = aligned_estimates(estimate, start, len(low))
            ax.plot(times[:-1] + 2.5, hz, color="#8c3c15", lw=1.7, label="Estimated pitch")
        ax.set_title(f"{label} kHz   ·   tick {tick}, slot {slot}   ·   {times[-1]} ms", loc="left", fontsize=10)
        ax.set_ylabel("Pitch (Hz)")
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["right", "top"]].set_visible(False)
    axes[-1].set_xlabel("Time from the first bounded subframe (ms)")
    axes[-1].set_xlim(left=0)
    if args.estimates:
        fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2, frameon=False)
    with args.output.open("xb") as target:
        fig.savefig(target, format="png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
