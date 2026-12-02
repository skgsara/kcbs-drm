"""Registered inputs and paths for the expanded programme-selection study."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent
SELECTION = PRIOR.parent
AC = SELECTION.parent
ROOT = AC.parents[2]
FIELD = ROOT/"work/dec02-spectrum"
WORK = FIELD/"programme-selection/source-trained/expanded"
REG = "8cdeab6a5f755f97c9305249e8591f7d5aa2e0d09b4eb68e20b4420509018599"
EVAL = "90384a69252718422c54ea66f9b4e368005febd57254ba21f4a7620e9faa1c2e"
sys.path[:0] = [str(PRIOR),str(SELECTION),str(ROOT/"scripts")]


def digest(path):
    with path.open("rb") as fd:
        return hashlib.file_digest(fd,"sha256").hexdigest()


def checked(path,pin):
    if digest(path)!=pin:
        raise ValueError(f"Unexpected file identity: {path}")
    return path


def register():
    checked(HERE/"protocol.md",REG)
    checked(HERE/"evaluate-protocol.md",EVAL)


def read(path):
    return json.loads(path.read_bytes())


def write(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
