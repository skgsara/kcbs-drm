"""Freeze the original station predictor on the graph-free harmonic carrier."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
STATION = HERE.parents[1]/"envelope-diagnostic/station-adaptation"
sys.path.insert(0,str(STATION))
from freeze_station import adjusted, design, digest, rawhash
from screen import ROOT, FIELD, load

prep = load("transfer_station_preparation",STATION/"prepare.py")

ARMS = ("received","rotated","shuffled")
SOURCES = ("nov28","kss","fleurs")
PINS = {
    "weights.npz":"62a8c3a217b8fb98955f0fe6a692b6de9bdad1e3eb8fcd1ab187cc1e6f9f6a2f",
    "training.json":"75276b9aa2f7b0177b8e92e1404d28df298436bea46170a4902927e4a3d119ab",
    "held.json":"d19ca099673ad9dc78438777509a6cf00e862bb80cc60aeef4536a0766640032",
}
BUNDLE = "f040f016a785f5093d8a51e10047cfec73ab03bcea7641036ec20400ce8a03fe"
OUT = FIELD/"broadcast-prosody/bundled-harmonics/station-transfer"


def read(path,pin=None):
    if pin is not None and digest(path) != pin:
        raise ValueError(f"Different input {path}")
    return json.loads(path.read_text())


def checked(path,pin):
    if digest(path)!=pin:
        raise ValueError(f"Invalid source {path}")
    return path


def station_baseline():
    # The upstream carrier builder's pass-through preserves the signed released
    # waveform and still calls the unchanged production harmonic synthesizer.
    return SimpleNamespace(equalize_range=lambda wave:wave),()


def native(name):
    bundle = read(HERE.parent/"forecasts.json",BUNDLE)
    source = bundle["sources"][name]
    baseline = source["arms"]["received"]
    prior = read(STATION/"held.json",PINS["held.json"])["files"][name]["direct"]
    expected = bundle["replay"]["direct"] if name=="nov28" else source["pitch_source"]
    if prior["sha256"] != expected:
        raise ValueError(f"Different projection in the bundled and graph carrier at {name}")
    bundled = checked(ROOT/baseline["path"],baseline["sha256"])
    direct = checked(ROOT/prior["path"],prior["sha256"])
    x,active,pitch,_,base = design(bundled,direct,source["first"])
    return x,active,pitch,base,dict(baseline=baseline,direct=prior,first=source["first"])


def treatments(x,active,pitch,base):
    waves,receipts = {"baseline":base},{}
    silent = ~base.reshape(-1,640).any(axis=1)
    for arm in ARMS:
        y,report = adjusted(x,active,pitch,base,arm)
        if not (y.shape==base.shape and np.all(y.reshape(-1,640)[silent]==0) and
                report["peak"]<=31456 and report["rails"]==report["filled_silent_words"]==0):
            raise ValueError(f"Invalid signed treatment {arm}")
        waves[arm] = y
        receipts[arm] = dict(pcm=rawhash(y),samples=len(y),**report)
    return waves,receipts


def check_studio():
    stud = read(STATION.parent/"estimator/studio.json")["sources"]["s05"]
    bundle_source = read(HERE.parent/"forecasts.json",BUNDLE)["sources"]["s05"]
    simple = bundle_source["arms"]["received"]
    src = checked(ROOT/stud["direct"]["path"],stud["direct"]["sha256"])
    with np.load(src,allow_pickle=False) as z:
        w,m=(z[k].reshape(-1,33) for k in ("direct_octets","direct_octet_mask"))
    with TemporaryDirectory(dir=OUT) as folder:
        path,_ = prep.carrier(Path(folder),src,w,m,bundle_source["first"],station_baseline())
        a = wavfile.read(path,mmap=True)[1]
        b = wavfile.read(checked(ROOT/simple["path"],simple["sha256"]),mmap=True)[1]
        if not np.array_equal(a,b):
            raise ValueError("Station preparation differs from already frozen bundled s05 carrier")
        return dict(source=simple["sha256"],pcm=rawhash(a),samples=len(a))


def held_station():
    train = read(STATION/"training.json",PINS["training.json"])
    screen = read(STATION/"screen.json",train["screen"])
    trained = {r["source"] for r in train["examples"]}
    for row in screen["selected"]:
        if row["role"] != "train":
            if row["pcm"] in trained:
                raise ValueError("Station donor overlap")
            yield row


def station_forecasts(row):
    with TemporaryDirectory(dir=OUT) as folder:
        record,identity=prep.prepare(row,Path(folder),station_baseline())
        waves,arms=treatments(record["x"],record["active"],record["pitch"],record["carrier"])
        return {"stock":record["stock"],**waves},dict(identity=identity,arms=arms)


def output(path,data):
    with path.open("x") as f:
        json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")


def main():
    for name,pin in PINS.items():
        checked(STATION/name,pin)
    OUT.mkdir(parents=True,exist_ok=True)
    parity = check_studio()
    radio,station = {},{}
    for name in SOURCES:
        x,active,pitch,base,inputs=native(name)
        waves,records=treatments(x,active,pitch,base)
        radio[name]=dict(inputs=inputs,arms=records,baseline_pcm=rawhash(base))
        if name=="nov28":
            target=OUT/"nov28.wav"
            wavfile.write(target,32000,waves["received"])
            radio[name]["signed_wav_sha256"]=digest(target)
        del waves,x,active,pitch,base
        print("froze", name, flush=True)
    for row in held_station():
        key=f'nov{row["day"]}-{row["t"]}'
        waves,station[key]=station_forecasts(row)
        print("froze", key, flush=True)
    output(HERE/"forecasts.json",dict(protocol=digest(HERE/"protocol.md"),code=digest(Path(__file__)),
           model=PINS,bundle=BUNDLE,station_application=digest(STATION/"freeze_station.py"),studio_parity=parity,
           native_sources=radio,station_holdouts=station))


if __name__=="__main__":
    main()
