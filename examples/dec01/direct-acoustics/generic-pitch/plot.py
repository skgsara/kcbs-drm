"""Plot the longest consecutive run with two distinct late periods and one exact change."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
import numpy as np


def plot(archive, output):
    with np.load(archive, allow_pickle=False) as data:
        ticks, slots = data['ticks'], data['slots']
        pairs, changes = data['lag_samples'], data['exact_change_samples']
    coords = ticks.astype(np.int64) * 20 + slots
    eligible = np.flatnonzero(np.isfinite(pairs).all(axis=(1, 2)) & np.isfinite(changes)
                              & (pairs[:, 0, 0] != pairs[:, 1, 0]))
    if not len(eligible):
        raise ValueError('no directly observed changes with two possible absolute periods')
    runs = np.split(eligible, np.flatnonzero(np.diff(coords[eligible]) != 1) + 1)
    run = max(runs, key=len)
    times = np.arange(len(run))[:, None] * 20 + np.array([12.5, 17.5])
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(8.8, 5.3), sharex=True,
                                     height_ratios=(2, 1), layout='constrained')
    colors = ('#0d6583', '#ae490b')
    labels = ('Extended quantizer', 'Restrained quantizer')
    for branch, color in enumerate(colors):
        freq = 12800 / pairs[run, branch]
        top.add_collection(LineCollection(np.stack([times, freq], axis=-1), colors=color, linewidths=2))
        top.scatter(times, freq, color=color, s=20)
    top.autoscale_view()
    top.set_ylabel('Predictor frequency (Hz)')
    top.set_title('6140 kHz · two allowed periods, one measured change', loc='left', weight='bold')
    top.legend([Line2D([], [], color=c, marker='o') for c in colors], labels, frameon=False, ncol=2)
    bottom.axhline(0, color='#5e696d', linewidth=.8)
    bottom.vlines(times[:, 1], 0, changes[run], color='#246241', linewidth=2)
    bottom.scatter(times[:, 1], changes[run], color='#246241', s=25)
    bottom.set_ylabel('Period change\n(core samples)')
    bottom.set_xlabel('Time from the first word (ms)')
    for ax in (top, bottom):
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', linewidth=.5, alpha=.3)
    bottom.set_xlim(0, len(run) * 20)
    bottom.set_xticks(np.arange(len(run) + 1) * 20)
    fig.savefig(output, dpi=150, bbox_inches='tight')
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    plot(args.archive, args.output)
