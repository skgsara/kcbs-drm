"""Freeze actual signed IQ-only held predictions before acoustic comparisons."""
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

from screen import HERE, ROOT, PIN, digest, load, save

EST=HERE.parent/"estimator"
sys.path.insert(0,str(EST))
from estimate import design, waveform
calibration = load("station_frozen_calibration",EST/"train.py")
predict, schedule = calibration.predict, calibration.schedule

FORECASTS="531f8e83381b1a6e88d0f11e0ae5dee2df5040730198e1fef9458a3687092c8e"


def rawhash(samples):
    from hashlib import sha256
    return sha256(np.ascontiguousarray(samples,dtype="<i2").tobytes()).hexdigest()


@lru_cache(maxsize=1)
def weights():
    fit=json.loads((HERE/"training.json").read_bytes())
    file=HERE/"weights.npz"
    assert digest(file)==fit["weights"]
    with np.load(file,allow_pickle=False) as store:
        return {key:{k.removeprefix(prefix):store[k] for k in store if k.startswith(prefix)}
                for key,prefix in (("received","base_"),("shuffled","null_"))}


@lru_cache(maxsize=1)
def native(name):
    assert digest(EST/"forecasts.json")==FORECASTS
    row=json.loads((EST/"forecasts.json").read_bytes())["files"][name]
    paths={}
    for k in ("baseline","direct"):
        path=ROOT/row[k]["path"]
        assert digest(path)==row[k]["sha256"]
        paths[k]=path
    x,active,pitch,_,base=design(paths["baseline"],paths["direct"],row["first"])
    return x,active,pitch,base


def adjusted(x,active,pitch,base,arm):
    model=weights()["shuffled" if arm=="shuffled" else "received"]
    gains=schedule(predict(x,model),active,pitch,.5,1.)
    if arm=="rotated":
        gains[active]=np.roll(gains[active],active.sum()//2,axis=0)
    return waveform(base,gains,active)


def render(name,arm):
    assert name in ("kss","fleurs","nov28") and arm in ("received","rotated","shuffled")
    return adjusted(*native(name),arm)


def freeze():
    docs=json.loads((EST/"forecasts.json").read_bytes())["files"]
    cases={}
    for name in ("kss","fleurs","nov28"):
        case=dict(baseline=docs[name]["baseline"],direct=docs[name]["direct"],arms={})
        for arm in ("received","rotated","shuffled"):
            y,health=render(name,arm)
            assert health["rails"]==health["filled_silent_words"]==0
            case["arms"][arm]=dict(pcm=rawhash(y),**health)
        cases[name]=case
        print("froze",name,flush=True)
    save(HERE/"held.json",dict(protocol=PIN,weights=digest(HERE/"weights.npz"),training=digest(HERE/"training.json"),
                earlier=FORECASTS,code=digest(Path(__file__)),files=cases))


if __name__=="__main__":
    freeze()
