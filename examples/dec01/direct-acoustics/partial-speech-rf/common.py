"""Shared, code-only access to the frozen band-fusion algorithms."""
import importlib.util
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = ACOUSTICS.parents[2]
FUSION = ACOUSTICS / "voiced-pitch/trajectory/band-fusion"
sys.path.insert(0, str(FUSION))
spec = importlib.util.spec_from_file_location("partial_rf_fusion", FUSION / "score.py")
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)
causal = fusion.causal
spectral = fusion.spectral
