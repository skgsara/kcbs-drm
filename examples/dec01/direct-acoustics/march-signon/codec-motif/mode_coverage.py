"""Explain the cross-source mode coverage at the previously pinned waveform times."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from calibrate import DIRECT_COLUMNS, features, HERE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("authored_scratch",type=Path)
    parser.add_argument("new_result",type=Path)
    args = parser.parse_args()
    measured = json.loads((HERE/"calibration.json").read_bytes())
    inventory = json.loads((HERE.parent/"reference/working-controls.json").read_bytes())["records"]
    result = {}
    for name in ("williams","reiff"):
        receipt = measured["inputs"][name]
        n = receipt["direct_word_count"]
        full = np.memmap(args.authored_scratch/(name+".192"),dtype="<u2",mode="r").reshape(-1,266)
        direct = np.packbits(full[:n,2:][:,np.repeat(DIRECT_COLUMNS,8)]==129,axis=1)
        if sha256(direct.tobytes()).hexdigest()!=receipt["visible_octets_sha256"]:
            raise ValueError("Projection changed")
        words = np.zeros((n,33),dtype=np.uint8)
        words[:,DIRECT_COLUMNS]=direct
        data,_,_ = features(np.arange(n),words)
        info = inventory[name]
        starts = [info["first_slice_seconds"][0]]
        if name=="reiff":
            starts.extend(info["additional_starts_seconds"])
        result[name] = []
        for sec in starts:
            i = int(np.floor(10*sec+.5))
            mode = words[5*i:5*(i+105),0] & 252
            modes,counts = np.unique(mode,return_counts=True)
            result[name].append(dict(start_seconds=i/10,words=len(mode),
                mode_groups={f"0x{m:02x}":int(count) for m,count in zip(modes,counts)},
                nonconstant_pitch_columns=int((np.var(data[i:i+105,232:],axis=0)>1.e-12).sum())))
    with args.new_result.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
