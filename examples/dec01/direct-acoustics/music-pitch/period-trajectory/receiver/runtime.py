"""Compatibility imports for the original repeat-rate research receiver."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT/'scripts'))
from kcbs_music_repeat_rate import (
    BATCH, GRID, HZ, PENALTY, VISIBLE, design, histogram, infer, load_model,
    probabilities, scores, sonification,
)
