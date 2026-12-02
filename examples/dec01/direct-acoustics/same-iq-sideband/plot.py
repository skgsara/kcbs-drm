"""Plot the confirmation windows and channel-edge diagnostic from the two receipts."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = Path(__file__).resolve().parent
r = json.loads((here/"result.json").read_bytes())["sources"]
edge = json.loads((here/"edge.json").read_bytes())["summary"]
fig, (left, right) = plt.subplots(1, 2, figsize=(9.0, 3.5), constrained_layout=True)
for k, c, color, label in (("6140", "4995", "#19735f", "6140 kHz, +4995 Hz"),
                           ("6140", "-4995", "#a55724", "6140 kHz, −4995 Hz"),
                           ("3205", "4995", "#496e9a", "3205 kHz, +4995 Hz")):
    windows = r[k]["windows"]
    left.plot([w["start_seconds"] for w in windows], [w["centers"][c]["line_to_local_median_db"] for w in windows],
              ".-", color=color, label=label)
left.axhline(12, color=".55", lw=1, ls="--")
left.set(xlabel="Confirmation window start (s)", ylabel="Line above local median (dB)", title="Carrier persistence")
left.legend(frameon=False, fontsize=8)
for sign, color, label in (("1", "#19735f", "Positive frequencies"), ("-1","#a55724","Negative frequencies")):
    d = edge[sign]["median_edge_relative_db"]
    mids = [sum(map(float, k.split("-")))/2000 for k in d]
    right.plot(mids, list(d.values()), ".-", color=color, label=label)
right.axvline(4.995, color=".55", lw=1, ls="--")
right.set(xlabel="Absolute baseband frequency (kHz)", ylabel="Recorded PSD vs. 1–4 kHz (dB)",
          title="Channel edges in the 6140 kHz IQ")
right.legend(frameon=False, fontsize=8)
for ax in (left, right):
    ax.grid(axis="y", alpha=.2)
fig.savefig(here/"carrier-and-edges.png", dpi=160)
