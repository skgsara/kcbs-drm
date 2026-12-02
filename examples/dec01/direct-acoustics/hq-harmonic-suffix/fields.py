"""Study entry point for the validated native receiver fields."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from evs_direct_hq_harmonic import NONTONAL_GAIN as GAIN, hq_harmonic_suffix as suffix
