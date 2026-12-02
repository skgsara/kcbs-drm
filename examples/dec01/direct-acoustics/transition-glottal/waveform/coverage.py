"""Count directly supported onsets among the exact slots passed to playback."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from onset import HERE,ROOT
sys.path.insert(0,str(ROOT/"scripts"))
from estimate_kcbs_speech import observed


def coverage(base,out):
    expected=json.loads((ROOT/"examples/receiver-control/estimated-speech/replays.json").read_bytes())
    records={}
    for name in ("3205","6140","nov19"):
        native=base/(name+"-estimated")
        path=native/"diversity/transport/direct-slots.npz"
        coords,w=observed(path)
        digest=sha256(path.read_bytes()).hexdigest()
        if digest!=expected[name]["projection_sha256"]:
            raise ValueError("wrong reception")
        eligible=(w[:,0]&0xfe)==0x62
        runs=np.split(np.arange(len(w)),np.flatnonzero(np.diff(coords)!=1)+1)
        records[name]=dict(playback_slots=len(w),observed_onsets=int(eligible.sum()),modified_extent_seconds=int(eligible.sum())*.008,
              at_run_start=sum(int(eligible[g[0]]) for g in runs),at_run_end=sum(int(eligible[g[-1]]) for g in runs),
              affected_contiguous_runs=sum(bool(eligible[g].any()) for g in runs),source_sha256=expected[name]["source_sha256"],projection_sha256=digest)
    with out.open("x") as f:
        json.dump(records,f,indent=2);f.write("\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("receiver",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args();coverage(args.receiver,args.out)
