"""Locations of the repository and of the frozen scripts the analysis imports unchanged (no import-time side effect)."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = ROOT / 'scripts'
MODEL = ROOT / 'models' / 'kcbs-text-keys-v1.npz'


def import_script(name):
    """Import scripts/<name>.py unchanged (the frozen modules group_text_keys, group_store, group_key_audit...). The scripts
    directory is put on sys.path on first use only, as mode_mix.py does for its own import of group_key_audit."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module(name)
