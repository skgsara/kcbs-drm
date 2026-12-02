"""Verify the four publisher-shared audio controls and compare their nominated slices."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from templates import features, HOP, RATE


HERE = Path(__file__).resolve().parent
PIN = "f06e03e3c265ffb8056a904813713898c753bddc64aa1184b88c9e1766da81ec"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory",type=Path)
    parser.add_argument("new_result",type=Path)
    args = parser.parse_args()
    manifest = (HERE / "working-controls.json").read_bytes()
    if sha256(manifest).hexdigest() != PIN:
        raise ValueError("Pinned source inventory changed")
    records = json.loads(manifest)["records"]
    clips = {}
    for name, info in records.items():
        path = args.source_directory / Path(info["file"]).name
        if sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("Reference changed: " + name)
        start = info["first_slice_seconds"][0]
        sec = [start, *info["additional_starts_seconds"]]
        command = ["ffmpeg", "-loglevel", "error", "-i", str(path), "-t", str(max(sec)+11),
                   "-map", "0:a:0", "-ar", str(RATE), "-ac", "1", "-f", "f32le", "pipe:1"]
        data = subprocess.run(command,capture_output=True,check=True).stdout
        y = np.frombuffer(data, "<f4")
        clips[name] = []
        for t in sec:
            sample = round(t * RATE)
            feature = features(y[sample:sample+round(10.5*RATE)])
            if len(feature) != 209:
                raise ValueError("Incomplete reference slice")
            clips[name].append(feature)
    master = clips["williams"][0]
    result = {"working_controls_sha256":PIN, "frames":len(master), "hop_seconds":HOP/RATE,
              "mean_spectral_cosine_to_williams":{
                  key: [round(float(np.mean(np.sum(master * target,axis=1))),6) for target in targets]
                  for key,targets in clips.items()}}
    with args.new_result.open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
