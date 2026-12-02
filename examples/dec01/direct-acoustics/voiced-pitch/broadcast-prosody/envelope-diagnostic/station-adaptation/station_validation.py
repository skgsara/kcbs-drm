"""Freeze predictions on unused archive excerpts and check them against stock."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from prepare import HERE, OUT, digest, prepare, state
from freeze_station import adjusted, rawhash
from screen import PIN, save
from voiced_score import estoi


def validate():
    screen=json.loads((HERE/"screen.json").read_bytes())
    training=json.loads((HERE/"training.json").read_bytes())
    assert training["protocol"]==PIN and training["screen"]==digest(HERE/"screen.json")
    trained={r["source"] for r in training["examples"]}
    props=state()
    forecasts,inputs,receipts={},{},{}
    for row in screen["selected"]:
        if row["role"]=="train":
            continue
        assert row["pcm"] not in trained
        key=f'nov{row["day"]}-{row["t"]}'
        with TemporaryDirectory(dir=OUT) as scratch:
            d,identity=prepare(row,Path(scratch),props)
            inputs[key]=(d["stock"],d["carrier"])
            forecasts[key]={}
            receipts[key]=dict(identity=identity,arms={})
            for arm in ("received","rotated","shuffled"):
                val,health=adjusted(d["x"],d["active"],d["pitch"],d["carrier"],arm)
                assert health["rails"]==health["filled_silent_words"]==0
                forecasts[key][arm]=val
                receipts[key]["arms"][arm]=dict(pcm=rawhash(val),**health)
        print("froze station holdout",key,flush=True)
    assert receipts
    seal=HERE/"station-seal.json"
    save(seal,dict(protocol=PIN,weights=digest(HERE/"weights.npz"),screen=digest(HERE/"screen.json"),cases=receipts))
    results={}
    for key,(target,base) in inputs.items():
        assert rawhash(target)==receipts[key]["identity"]["stock"] and rawhash(base)==receipts[key]["identity"]["receiver"]
        scores={"baseline":estoi(target,base)}
        for arm,val in forecasts[key].items():
            assert rawhash(val)==receipts[key]["arms"][arm]["pcm"]
            scores[arm]=estoi(target,val)
        results[key]=dict(estoi=scores,gain=scores["received"]-scores["baseline"],
                gain_vs_rotated=scores["received"]-scores["rotated"],
                gain_vs_shuffled=scores["received"]-scores["shuffled"])
    gains=np.array([v["gain"] for v in results.values()])
    save(HERE/"station-results.json",dict(seal=digest(seal),code=digest(Path(__file__)),cases=results,
            median_gain=float(np.median(gains)),mean_gain=float(gains.mean()),improved=int((gains>0).sum())))
    print("held archive results",gains,flush=True)


if __name__=="__main__":
    validate()
