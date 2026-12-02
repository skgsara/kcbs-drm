"""Run the production transition-onset operation on ordered and control inputs."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from kcbs_glottal_waveform import HOP, RATE, SPAN, minimum_phase, ordered_onsets

PROTOCOL = "293fbad894113f00d913782463784d43396e88b2a301d9795104faee972902b0"


def render(words, bands, baseline):
    rows = np.flatnonzero((words[:, 0] & 0xfe) == 0x62)
    modes = words[rows, 0]
    order = np.arange(len(rows))
    rng = np.random.default_rng(2026120241)
    for mode in np.unique(modes):
        group = np.flatnonzero(modes == mode)
        order[group] = rng.permutation(group)
    # Only these two octets describe the known prototype. Match each complete
    # prototype within its exact mode while preserving every placement window.
    control = words.copy()
    control[rows, 8:10] = words[rows[order], 8:10]
    waves, rail = {}, {}
    for name, observation in (("ordered", words), ("shuffled", control)):
        modified = baseline.copy()
        saturations = 0
        seen = []
        for row, rounded in ordered_onsets(observation, bands, baseline):
            seen.append(row)
            saturations += int((np.abs(rounded) > 32767).sum())
            modified[row*HOP:row*HOP+SPAN] = np.clip(rounded, -32767, 32767).astype("<i2")
        if not np.array_equal(seen, rows):
            raise ValueError("unexpected onset placement")
        waves[name] = modified
        rail[name] = saturations
    return rows, waves, dict(changed_regions=len(rows), moved_control_prototypes=int(np.sum(order != np.arange(len(rows)))),
                             saturated_before_pcm16_inside_touched_regions=rail)
