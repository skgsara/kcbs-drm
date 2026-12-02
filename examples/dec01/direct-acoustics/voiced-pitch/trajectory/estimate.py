"""Study import retained for scripts using the frozen across-word pitch estimator."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "scripts"))
from evs_pitch_trajectory import estimate_trajectory

__all__ = ["estimate_trajectory"]
