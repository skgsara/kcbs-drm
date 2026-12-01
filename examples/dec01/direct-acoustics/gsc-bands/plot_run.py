"""Plot the longest continuous run of fully observed lower GSC excitation shapes."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot(archive, output, frequency):
    with np.load(archive, allow_pickle=False) as a:
        low = a["relative_mask"][:, :8].all(axis=1)
        slots = (20 * a["ticks"].astype(np.int64) + a["slots"])[low]
        values = a["relative_log10"][low, :8]
        edges = a["band_edges_hz"][:9] / 1000
    if not len(slots):
        raise ValueError("no fully observed low-band shape in this recording")
    if np.any(np.diff(slots) <= 0):
        raise ValueError("expected distinct slots in time order")
    bounds = np.r_[0, np.flatnonzero(np.diff(slots) != 1) + 1, len(slots)]
    run = np.argmax(np.diff(bounds))
    first, end = bounds[run:run + 2]
    n = end - first
    tick, slot = divmod(int(slots[first]), 20)
    counter, phase = divmod(tick, 3)
    cycle, role = divmod(slot, 4)
    fig, ax = plt.subplots(figsize=(8.8, 4.1), layout="constrained")
    art = ax.pcolormesh(np.arange(n + 1) * .02, edges, 20 * values[first:end].T, cmap="viridis",
                        shading="flat", rasterized=True)
    ax.set(xlabel="Seconds from first observed slot", ylabel="Excitation band (kHz)", ylim=(0, edges[-1]))
    ax.set_title(f"{frequency} kHz KCBS · {n * .02:.2f} s of directly received low-band shape", loc="left")
    fig.colorbar(art, ax=ax, label="Band amplitude relative to frame mean (dB)")
    ax.text(0, -.27, f"First slot: counter {counter}, phase {phase}, cycle {cycle}, position {role+1}. "
            f"Each column is one observed 20 ms frame.", transform=ax.transAxes, fontsize=9)
    fig.savefig(output, dpi=160)
    plt.close(fig)
    print(f"{n} consecutive slots starting at {counter}/{phase}/{cycle}/{role+1}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--khz", type=int, required=True)
    args = parser.parse_args()
    plot(args.archive, args.output, args.khz)
