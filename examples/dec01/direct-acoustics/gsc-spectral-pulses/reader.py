"""Use the production direct-field reader unchanged for the independent stock comparison."""
from hashlib import file_digest
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_gsc_spectral_innovation import gsc_spectral_innovation as extract, two_pulse_tables as table


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()
