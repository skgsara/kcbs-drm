"""Read the preselected archive and reference controls only after checking the complete IQ seal."""
from pathlib import Path
import json
import subprocess
import sys

import numpy as np

from recognize import BUNDLES, EXE, FIELD, HERE, IQ_DIGEST, MODELS, ROOT, STORE, prepare_iq, read, records, render, save, sha

ARCHIVE=FIELD/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
ARCHIVE_HASH="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
STARTS={"clean":31545.7,"previous_hour":31545.7-3600,"other_hour":31545.7+25200}
ENGLISH=ROOT/"work/dec01-iq/issue4-acelp/run1/librivox-en-spc160-anticipation/encoder-input.pcm"
CALIBRATION=BUNDLES/"strong-model/readback"
CALIBRATION_HASH="f36b1bf696056afac0d990b5193f32aadb5a5862600c7400b0f789c649a2d7e8"


def check_seal():
    seal=HERE/"iq-seal.json"
    obj=json.loads(seal.read_bytes())
    assert obj["protocol"]==sha(HERE/"protocol.md") and obj["source_sha256"]==IQ_DIGEST
    for model in MODELS:
        assert obj["models"][model]["trials"]=={lang:json.loads(json.dumps(records(STORE/("iq-"+model+"-"+lang),lang))) for lang in ("auto","ko")}
    return sha(seal)


def archive_clip(label):
    assert sha(ARCHIVE)==ARCHIVE_HASH
    offset=STARTS[label]
    bits=subprocess.check_output(["ffmpeg","-nostdin","-loglevel","error","-ss",f"{offset:.2f}","-i",str(ARCHIVE),
                                  "-t","18","-ac","1","-ar","32000","-f","f32le","pipe:1"])
    pcm=np.frombuffer(bits,"<f4").astype(float)
    assert len(pcm)==18*32000
    return render(label,pcm,32000)


def calibration(label):
    assert sha(CALIBRATION/"hypotheses.json")==CALIBRATION_HASH
    catalogue=json.loads((CALIBRATION/"hypotheses.json").read_bytes())
    name={"am":"am-57","korean":"control-stock"}[label]
    path=CALIBRATION/(name+".wav")
    source=json.loads((CALIBRATION/"inputs.json").read_bytes())["files"][name]
    assert sha(path)==source["wav_sha256"]
    old={}
    for lang in ("auto","ko"):
        old_record=catalogue["files"][name][lang]
        pref=CALIBRATION/(name+"-"+lang)
        assert sha(pref.with_suffix(".json"))==old_record["sha256"] and sha(pref.with_suffix(".log"))==old_record["log_sha256"]
        old[lang]=records(pref,lang)
    return path,dict(wav_sha256=sha(path),model_sha256=MODELS["large"][1],recognizer_sha256=sha(EXE),
                     cached_catalogue_sha256=CALIBRATION_HASH,trials=old)


def run(label):
    sealed=check_seal()
    models={}
    if label in STARTS:
        path=archive_clip(label)
    elif label=="wrong_iq":
        path=render(label,prepare_iq(109.16),32000)
    elif label=="reverse_iq":
        path=render(label,prepare_iq(169.16,True),32000)
    elif label=="english":
        data=np.memmap(ENGLISH,"<i2","r")[:18*32000]
        assert len(data)==18*32000
        path=render(label,data,32000)
    elif label in ("am","korean"):
        path,models["large"]=calibration(label)
    else:
        raise ValueError(label)
    models["base"]=read(label,path,"base")
    if label=="clean":
        models["large"]=read(label,path,"large")
    save(STORE/(label+"-hypotheses.json"),dict(initial_iq_seal=sealed,wav_sha256=sha(path),
        source_interval=([STARTS[label],STARTS[label]+18] if label in STARTS else None),models=models))


if __name__=="__main__":
    for label in sys.argv[1:]:
        run(label)
