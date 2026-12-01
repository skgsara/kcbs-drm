"""Plot the two observed initial-gain possibilities in the 3205 kHz projection.

Run from any directory with the project Python environment. Supply --projection to
use another copy of the native IQ projection and --output to choose the PNG path.
Native coordinates are zero-based and equal 20 * transport tick + within-tick slot.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_tcx import tcx_envelope_fields

PROJECTION = ROOT / "work/dec01-iq/gsc-receiver-3205/diversity/transport/direct-slots.npz"
DIGEST = "67c6f12e518df4dd527b81f320e3d4eece326558d24d5cd921b1b01f0cde7575"
START, END = 2580298419, 2580298945


def longest_run(projection):
    if sha256(projection.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("projection SHA-256 differs from the 3205 kHz native receipt")
    rows = []
    with np.load(projection, allow_pickle=False) as z:
        for tick, words, masks in zip(z["ticks"], z["direct_octets"], z["direct_octet_mask"], strict=True):
            if len(words) != 20:
                raise ValueError("expected 20 frame slots per transport tick")
            for slot, (word, mask) in enumerate(zip(words, masks, strict=True)):
                fields = tcx_envelope_fields(word, mask)
                if "gain_index_low" in fields and "gain_index_high" in fields:
                    rows.append((20 * int(tick) + slot, fields["gain_index_low"], fields["gain_index_high"]))
    coords, low, high = np.array(rows, dtype=np.int64).T
    gaps = np.diff(coords)
    if not np.all(gaps > 0):
        raise ValueError("invalid coordinate ordering")
    groups = np.split(np.arange(len(coords)), np.flatnonzero(gaps > 1) + 1)
    use = max(groups, key=len)
    if (int(coords[use[0]]), int(coords[use[-1]]), len(use)) != (START, END, 527):
        raise ValueError("longest run differs from the published timing receipt")
    if not np.all(high[use] > low[use]):
        raise ValueError("expected two distinct gain values in every plotted frame")
    return coords[use], low[use], high[use]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=PROJECTION)
    parser.add_argument("--output", type=Path, default=HERE / "3205-gain.png")
    args = parser.parse_args()
    coords, low, high = longest_run(args.projection)
    seconds = (coords - START) / 50.
    # TS 26.443 dec_tcx.c: the initial factor preceding spectral normalization
    # is g = 10**(index/28). Its decibels relative to unity are 20*index/28.
    lower_db, upper_db = 20 * low / 28, 20 * high / 28

    foreground = "#162B3A"
    secondary = "#435867"
    fig, ax = plt.subplots(figsize=(11, 6.0))
    fig.patch.set_facecolor("white")
    fig.subplots_adjust(left=.105, right=.973, bottom=.255, top=.79)
    fig.text(.105, .926, "Two possible TCX gain values per frame", fontsize=21, weight="bold", color=foreground)
    fig.text(.105, .871, "KCBS-2  ·  3205 kHz  ·  10.54 s  ·  527 consecutive 20 ms frames",
             fontsize=12, color=secondary)
    ax.scatter(seconds, lower_db, s=9, color="#155988", marker="o", linewidths=0, label="Lower candidate")
    ax.scatter(seconds, upper_db, s=12, facecolors="none", edgecolors="#9F430F", marker="^",
               linewidths=.8, label="Upper candidate")
    ax.set_xlim(-.065, 10.59)
    ax.set_ylim(-3.5, 96)
    ax.set_yticks(np.arange(0, 91, 15))
    ax.set_xticks(np.arange(0, 10.1, 1))
    ax.set_ylabel("Initial gain (dB re unity)", fontsize=11, labelpad=9)
    ax.set_xlabel("Time from first frame (s)", fontsize=11, labelpad=7)
    ax.tick_params(colors=secondary, length=3, labelsize=10)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        ax.spines[spine].set_color("#7C8E99")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#DCE3E7", linewidth=.7)
    legend = ax.legend(loc="lower right", bbox_to_anchor=(1,1.004), frameon=False, ncols=2,
                       fontsize=10, markerscale=1.7, borderpad=0, handletextpad=.2, columnspacing=1.)
    for label in legend.get_texts():
        label.set_color(foreground)
    fig.text(.105, .122, "Each marker gives an allowed EVS gain before normalization and refinement. "
             "The IQ leaves the overlap layout unresolved.", fontsize=9.7, color=foreground)
    fig.text(.105, .076, "15 Nov 2026 recording, 10:58 UTC start  ·  Native frame coordinates "
             "2,580,298,419–2,580,298,945 inclusive", fontsize=9.4, color=secondary)
    description = ("Two discrete possible pre-normalization gains in each of 527 consecutive TCX frames of a "
                   "3205 kHz KCBS recording, spanning 10.54 s. A filled blue circle marks the lower candidate and an "
                   "open orange triangle the upper candidate. The ordinate is 20 times index divided by 28 decibels "
                   "relative to unity multiplier. These gains do not directly measure PCM loudness.")
    fig.savefig(args.output, dpi=165, metadata={"Title": "KCBS-2 TCX initial gain candidates at 3205 kHz",
                "Description": description, "Source": "Native IQ direct-slot projection SHA-256 " + DIGEST})
    plt.close(fig)
    print(f"{len(coords)} frames, {2 * len(coords)} distinct plotted candidates, {len(coords) / 50:.2f} s")


if __name__ == "__main__":
    main()
