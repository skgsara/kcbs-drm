"""Fit registered fifteen-band responses and the donor-shuffled negative control."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from prepare import CODEC, EST, HERE, OUT, digest, prepare, state
from screen import PIN, load, save
fit = load("station_archived_fit",EST/"train.py").fit


def train():
    assert digest(HERE/"protocol.md")==PIN
    screened=json.loads((HERE/"screen.json").read_bytes())
    assert screened["protocol"]==PIN
    parity=json.loads((HERE/"carrier-check.json").read_bytes())
    assert parity["signed_identical"]==parity["samples"]
    props=state()
    data,examples,excluded=[],[],[]
    for row in screened["selected"]:
        if row["role"]!="train":
            continue
        assert row["day"]==15
        clock = 4*3600 + 15*60 + 1 + row["t"]
        if clock < 5*3600 + 3*60 and clock+24 > 5*3600:
            excluded.append(row["t"])
            continue
        with TemporaryDirectory(dir=OUT) as scratch:
            record,proof=prepare(row,Path(scratch),props)
            data.append({k:record[k] for k in ("x","active","residual")})
            examples.append(proof)
        print("fitted source prepared",row["t"],flush=True)
    assert len(data)==7 and excluded==[2820]
    original=fit(data,True)
    shuffled=[]
    for d in data:
        y=d["residual"].copy()
        a=d["active"]
        y[a]=np.roll(y[a],a.sum()//2,axis=0)
        shuffled.append(dict(**{k:d[k] for k in ("x","active")},residual=y))
    null=fit(shuffled,True)
    f=HERE/"weights.npz"
    np.savez_compressed(f,**{"base_"+k:v for k,v in original.items()},**{"null_"+k:v for k,v in null.items()})
    save(HERE/"training.json",dict(opening_guard=digest(HERE/"opening-guard.md"),excluded_source_seconds=excluded,protocol=PIN,screen=digest(HERE/"screen.json"),preparation=digest(HERE/"prepare.py"),
                trainer=digest(Path(__file__)),earlier_estimator=digest(EST/"estimate.py"),earlier_fit=digest(EST/"train.py"),
                codec={p:digest(CODEC/p) for p in ("EVS_cod","EVS_dec")},weights=digest(f),examples=examples,
                donor_active_hops=[int(d["active"].sum()) for d in data]))


if __name__=="__main__":
    train()
