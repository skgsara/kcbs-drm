"""Seal independent Korean decoder outputs from physical and shuffled IQ waveforms."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
AC=HERE.parents[4]
PREVIOUS=AC/"korean-ctc/multilingual-radio/continuous/voiced-recheck"
REG="9339f1db455f4d7f4bf528cbdef4375224a5d7bc9bc3bf16a7db92384a1643dd"
HELD="d19ca099673ad9dc78438777509a6cf00e862bb80cc60aeef4536a0766640032"


def emit(arm):
    import json
    sys.path.insert(0,str(HERE.parent))
    from freeze_station import rawhash, render
    wave, _ = render("nov28",arm)
    expected=json.loads((HERE.parent/"held.json").read_bytes())["files"]["nov28"]["arms"][arm]["pcm"]
    assert rawhash(wave)==expected
    for start,end in ((6,12),(38,51),(54,114)):
        sys.stdout.buffer.write(wave[start*32000:end*32000].astype("<i2",copy=False).tobytes())


def main():
    sys.path.insert(0,str(PREVIOUS))
    from recognize import WINDOWS, controls, models, raw, strong
    raw.checked(HERE/"protocol.md",REG)
    seal=strong.read(raw.checked(HERE.parent/"held.json",HELD))
    arms,records={},{}
    recognize,signatures=models()
    for arm in ("received","rotated","shuffled"):
        params=[sys.executable,"-B",str(Path(__file__).resolve()),"--emit",arm]
        output=subprocess.check_output(params)
        signed=np.frombuffer(output,dtype="<i2")
        sections=np.cumsum([0,*[32000*(b-a) for a,b in WINDOWS]])
        assert sections[-1]==len(signed) and len(WINDOWS)==3
        panels={}
        for i,(a,b) in enumerate(WINDOWS):
            x=signed[sections[i]:sections[i+1]].astype(float)/32768
            panels[a]=recognize(x)
            print(arm,a,b,flush=True)
        doc=dict(protocol=REG,held=HELD,code=raw.digest(Path(__file__)),models=signatures,
                 waveform=seal["files"]["nov28"]["arms"][arm]["pcm"],panels=panels)
        path=HERE/f"{arm}-hypotheses.json"
        strong.save(path,doc)
        records[arm]=raw.digest(path)
    refs=strong.read(PREVIOUS/"hypothesis-seals.json")
    baseline=strong.read(raw.checked(raw.FIELD/"multilingual-radio/continuous/voiced-recheck/selected-hypotheses.json",
                                     refs["selected"]["sealed_hypotheses_sha256"]))
    old=baseline["arms"]["received"]
    rec=seal["files"]["nov28"]["baseline"]
    raw.checked(raw.ROOT/rec["path"],rec["sha256"])
    assert rec["sha256"]==old["waveform"] and baseline["models"]==signatures
    stock=controls(recognize)
    strong.save(HERE/"hypotheses.json",dict(protocol=REG,held=HELD,code=raw.digest(Path(__file__)),
        models=signatures,arms=records,baseline_sha256=refs["selected"]["sealed_hypotheses_sha256"],
        positive_controls=stock))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit",choices=("received","rotated","shuffled"))
    args=parser.parse_args()
    emit(args.emit) if args.emit else main()
