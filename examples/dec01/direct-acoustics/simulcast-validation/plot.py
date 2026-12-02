"""Plot all 190 frozen time bins without selecting bands or subintervals."""
import argparse
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

from evaluate import START_AM, END_AM, timing


def plot(spectra, am_wav, output):
    with np.load(spectra, allow_pickle=False) as data:
        prediction = data["ordered"]
    am = timing.am_features(am_wav)[START_AM:END_AM].reshape(190, 10, 9).mean(axis=1)
    figure, axes = plt.subplots(2, figsize=(10, 5.7), sharex=True, constrained_layout=True)
    for ax, values, label in zip(axes, (prediction, am), ("6140 kHz DRM estimate", "6100 kHz AM reference")):
        z = (values - values.mean(axis=0)) / values.std(axis=0)
        img = ax.imshow(z.T, origin="lower", extent=[76,114,0,9], aspect="auto",
                        interpolation="nearest", cmap="RdBu_r", vmin=-2, vmax=2)
        ax.set_yticks(np.arange(9) + .5, [f"{lo}–{hi}" for lo, hi in zip(timing.BAND_EDGES[:-1], timing.BAND_EDGES[1:])])
        ax.tick_params(labelsize=8)
        ax.set_ylabel("Frequency (Hz)")
        ax.set_title(label, loc="left", fontsize=12)
    axes[-1].set_xlabel("DRM timeline (seconds from first received group)")
    figure.colorbar(img, ax=axes, shrink=.8, label="Within-band deviation (standard deviations)")
    figure.suptitle("November 28 broadcast · spectral shape in 200 ms bins", fontsize=14)
    figure.savefig(output, dpi=135)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("spectra", "am_wav", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    plot(args.spectra, args.am_wav, args.output)
