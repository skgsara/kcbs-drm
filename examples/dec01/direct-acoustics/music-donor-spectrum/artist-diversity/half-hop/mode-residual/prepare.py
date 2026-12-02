"""Apply the deployed 10 ms correction to the sealed 112-track training carriers."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import half_hop_runtime as runtime
import halfhop as h

OUT = h.OUT / "mode-residual"
PROTOCOL = "3ed31da810828ddb9d08865c6a57c6b4a24ed96e067d2320e300f305b06f2036"


def run():
    h.artist.checked(HERE / "protocol.md", PROTOCOL)
    old = h.read(h.HERE / "fit.json")
    registry = h.read(h.artist.checked(h.OUT / "training/sources.json", old["preparation"]))
    rows = registry["sources"]
    assert len(rows) == len({row["artist"] for row in rows}) == 112
    directory = OUT / "training"
    directory.mkdir(parents=True, exist_ok=True)
    with np.load(h.artist.checked(h.HERE / "weights.npz", runtime.WEIGHTS_SHA)) as z:
        model = dict(z)
    records = []
    for i, row in enumerate(rows, 1):
        name = row["name"]
        source = h.artist.checked(h.WORK / "stock" / (name + ".npz"), row["source"])
        previous = h.artist.checked(h.OUT / "training" / (name + ".npz"), row["prepared"])
        with np.load(source) as z, np.load(previous) as p:
            signed = np.concatenate(list(runtime.correct_signed(z["words"], p["baseline"], p["prior"], model)))
        assert signed.dtype == np.int16 and signed.shape == (row["words"], 640)
        path = directory / (name + ".npy")
        np.save(path, signed, allow_pickle=False)
        records.append(dict(**row, signed=h.digest(path)))
        if i % 16 == 0:
            print("Current signed training waveforms", i, flush=True)
    h.write(OUT / "prepared.json", dict(protocol=PROTOCOL, model=runtime.WEIGHTS_SHA,
            code=h.digest(Path(__file__)), production=h.digest(Path(runtime.__file__)), sources=records))


if __name__ == "__main__":
    run()
