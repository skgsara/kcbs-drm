"""Package only the accepted inference arrays and verify the released model identity."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
EXPECTED = "577385dc5124e7ca460497826e773b6055183a94d6b9696a9a7b65018e872110"


def fingerprint(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data,"sha256").hexdigest()


def pack(destination):
    research = HERE/"weights.npz"
    assert fingerprint(research) == json.loads((HERE/"training.json").read_bytes())["weights"]
    keys = ("columns","mean","scale","basis","bias","coef","offset")
    with np.load(research,allow_pickle=False) as trained:
        arrays = {key:trained["base_"+key] for key in keys}
    with TemporaryDirectory(dir=destination.parent) as scratch:
        target = Path(scratch)/"model.npz"
        np.savez_compressed(target,**arrays)
        assert fingerprint(target) == EXPECTED
        if destination.exists():
            if fingerprint(destination) != EXPECTED:
                raise ValueError("Destination already contains another model")
        else:
            target.replace(destination)
    print(EXPECTED,destination)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    pack(parser.parse_args().destination)
