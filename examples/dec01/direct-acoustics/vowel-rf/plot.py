"""Plot the confusion matrix for the authored six-way DRM control."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = json.loads((HERE / "result.json").read_bytes())
    counts = np.array(result["pooled"]["direct"]["confusion"])
    if counts.shape != (6, 6) or not np.all(counts.sum(1) == 32):
        raise ValueError("expected six balanced classes of 32 observations")
    labels = [f"{f1}/{f2}" for f1, f2, _ in result["template_f1_f2_f3_hz"]]
    fig, ax = plt.subplots(figsize=(7.1, 5.9), layout="constrained")
    ax.imshow(counts, cmap="Blues", vmin=0, vmax=32)
    for (i, j), count in np.ndenumerate(counts):
        ax.text(j, i, str(count), ha="center", va="center", fontsize=12,
                color="white" if count > 17 else "#18324c", fontweight="bold" if i == j else "regular")
    ax.set_xticks(range(6), labels, rotation=27, ha="right")
    ax.set_yticks(range(6), labels)
    ax.set_xlabel("Predicted category · nominal F1/F2 (Hz)")
    ax.set_ylabel("Sent category · nominal F1/F2 (Hz)")
    ax.set_title("Six isolated vowel sounds through DRM IQ\n128 of 192 identified from directly carried octets",
                 loc="left", fontsize=13, pad=13)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.savefig(args.output, dpi=155, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
