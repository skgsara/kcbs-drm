"""The four stock source-index maps for 13.2 kb/s F9 high-band noise."""
from hashlib import file_digest
from pathlib import Path
import json

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT / "work/dec02-spectrum/hq-harmonic-suffix/fold"
SOURCE = ROOT / "work/ref/evs/src/c-code"
DATA = WORK.parent

def sha(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()

def save(path, content):
    path.write_text(json.dumps(content,indent=2)+"\n")

def source_bins(lag0, lag1):
    if lag0 not in (0,1) or lag1 not in (0,1):
        raise ValueError("Expected the two directly received one-bit lag selectors")
    half=np.r_[119+lag0+np.arange(56),211-lag1-np.arange(100)]
    return np.r_[half,half[::-1]]
