"""Pin the three completed ordered PCM files and 117 control waveforms' feature archives."""
import argparse
import json
from pathlib import Path

from study import HERE, PROTOCOL, digest, write_json


def freeze(work, out):
    if digest(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("protocol mismatch")
    rows = {}
    for name, folder in (("speech-pulse", "speech"), ("speech-noise", "speech"), ("music", "music")):
        base = work / folder
        rows[name] = {ext: digest(base / (name + "." + ext)) for ext in ("npz","wav")}
    write_json(out, dict(protocol_sha256=PROTOCOL, arms=rows, renderer_receipts={
        folder: digest(work / folder / (folder+".json")) for folder in ("speech","music")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    freeze(args.work, args.out)
