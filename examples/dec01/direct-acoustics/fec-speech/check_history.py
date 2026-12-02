"""Check consecutive-frame class deductions against the unmodified stock class decisions."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from build_mask_benchmark import read_g192
from check_evs_origin import PROJECTED_OCTETS
from evs_direct_fec import generic_fec_class, generic_fec_history
from check import STOCK_CLASSES


def compare(directory, filename):
    stream = directory / filename
    words, good = read_g192(stream)
    known = np.zeros(words.shape, bool)
    known[:, PROJECTED_OCTETS] = good[:, None]
    # Stock inputs can end partway through a 20-slot transport unit.
    pad = -len(words) % 20
    words = np.pad(np.where(known, words, 0), ((0, pad), (0, 0))).reshape(-1, 20, 33)
    known = np.pad(known, ((0, pad), (0, 0))).reshape(words.shape)
    indices = generic_fec_class(words, known)
    result = generic_fec_history(np.arange(len(words)), words, known, indices).ravel()
    trace = {}
    for line in (directory / "decoder.log").read_text().splitlines():
        if line.startswith("FEC_CLASS "):
            _, frame, _, actual = line.split()
            trace[int(frame)] = STOCK_CLASSES[int(actual)]
    totals = Counter()
    for frame in np.flatnonzero(result != ""):
        if trace.get(frame) != result[frame]:
            raise ValueError(f"{directory.name} frame {frame}: derived {result[frame]}, stock {trace.get(frame)}")
        totals[result[frame]] += 1
    return dict(stream_sha256=sha256(stream.read_bytes()).hexdigest(), frames=len(good),
                directly_resolved=int(np.count_nonzero((indices == 0) | (indices == 3))),
                history_resolved=sum(totals.values()), by_stock_class=dict(sorted(totals.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_run", type=Path, help="output of the companion stock instrumentation check.py")
    args = parser.parse_args()
    parent = json.loads((args.stock_run / "result.json").read_bytes())
    out = {}
    for name in ("librivox-ko-hyun-01", "librivox-en-spc160-duringmusic", "librivox-en-spc160-withaflower",
                 "librivox-en-spc160-anticipation", "authored"):
        out[name] = compare(args.stock_run / name, "authored.192" if name == "authored" else "speech.192")
        if out[name]["stream_sha256"] != parent[name]["stream_sha256"]:
            raise ValueError(f"stock trace input mismatch for {name}")
    print(json.dumps(out, indent=2))
