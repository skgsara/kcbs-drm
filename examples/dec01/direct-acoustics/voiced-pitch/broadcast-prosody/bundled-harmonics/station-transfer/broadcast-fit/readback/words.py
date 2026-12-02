"""Read the sealed held-word predictions on November 28 with the locked Korean readers."""
import argparse
from pathlib import Path
import re
import sys
import unicodedata

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import train
from model import checked, digest, rawhash, read
from freeze_transfer import OUT, output
import lexical_transfer as older

SEAL = "0f8b30f52af4f7e25fd41dcbe686fb9b459711c66c991114d04ef2e7222c0244"
BASE = "f268b851d444c72c2c843567ddc6a9e7ec2632b19a92343c3bf0ae9c9a5135f0"
WORK = OUT / "broadcast-fit-panels.npz"


def prepare():
    seal = read(checked(HERE.parent/"seal.json",SEAL))
    _,waves,_,_,_,_,signed,_ = train.prepare()
    if signed != seal["signed"]:
        raise ValueError("Cross-fitted signed source changed")
    panels = {}
    for arm in train.ARMS:
        for a,b in older.WINDOWS:
            panels[f"{arm}_{a}"] = waves[arm][a*32000:b*32000]
    np.savez_compressed(WORK,**panels)
    for a,b in ((57,76),(95,114)):
        y = waves["received"][32000*a:32000*b]
        path = HERE/f"nov28-{a}-{b}.flac"
        sf.write(path,y,32000,subtype="PCM_16")
        back,rate = sf.read(path,dtype="int16")
        assert rate == 32000 and rawhash(back) == seal["signed"]["received"][f"{a}-{b}"]
    output(HERE/"panels.json",dict(protocol=digest(HERE/"protocol.md"),code=digest(Path(__file__)),
            seal=SEAL,archive=digest(WORK),contexts={k:rawhash(v) for k,v in panels.items()}))


def decode():
    panel = read(HERE/"panels.json")
    checked(HERE/"protocol.md",panel["protocol"])
    checked(Path(__file__),panel["code"])
    checked(HERE.parent/"seal.json",panel["seal"])
    recognize,pins = older.models()
    result = {}
    with np.load(checked(WORK,panel["archive"]),allow_pickle=False) as z:
        for name in (*train.ARMS,"noise"):
            rows = {}
            for a,b in older.WINDOWS:
                key = f'{"received" if name=="noise" else name}_{a}'
                samples = z[key]
                assert rawhash(samples) == panel["contexts"][key] and len(samples)==(b-a)*32000
                pcm = samples.astype(float)/32768.
                rows[a] = recognize(older.without_phase(pcm,a) if name=="noise" else pcm)
            result[name] = rows
            print("Recognized",name,flush=True)
    output(HERE/"hypotheses.json",dict(panels=digest(HERE/"panels.json"),models=pins,records=result))


def score():
    doc = read(HERE/"hypotheses.json")
    panel = read(checked(HERE/"panels.json",doc["panels"]))
    checked(HERE/"protocol.md",panel["protocol"])
    checked(Path(__file__),panel["code"])
    ordinary = read(checked(HERE.parents[1]/"word-hypotheses.json",BASE))
    assert ordinary["models"] == doc["models"]
    am_seal = older.strong.read(older.raw.checked(older.AM_FOLDER/"am/hypotheses.json",older.AM_SEAL))
    secondary,pins = older.independent_am(am_seal)
    assert all(doc["models"][k] == v for k,v in pins.items())
    def normalize(s):
        return "".join(re.findall("[가-힣]",unicodedata.normalize("NFC",s)))
    def tile(streams,a,b):
        return older.summarize({k:[(w,t) for w,t in seq if a<=t<b] for k,seq in streams.items()})
    rng = np.random.default_rng(20261204)
    shifts = {a:rng.uniform(2,b-a-2,199) for a,b in older.WINDOWS}
    false = [set() for _ in range(199)]
    records = {**doc["records"],"baseline":ordinary["records"]["received"]["panels"]}
    reports = {}
    for k,panels in records.items():
        merged = {}
        for a,b in older.WINDOWS:
            ref = older.time_streams(am_seal,older.AM_FOLDER/"am",f"am-{a}")
            hyp = older.decode_row(panels[str(a)],b-a,normalize)
            for label,tokens in older.metrics(ref,secondary[a],hyp).items():
                merged.setdefault(label,[]).extend((w,t+a) for w,t in tokens)
            if k=="received":
                for i,dt in enumerate(shifts[a]):
                    shifted = {m:older.displaced(v,b-a,dt) for m,v in hyp.items()}
                    false[i].update(w for w,_ in older.corroborated(ref["ko"],ref["auto"],
                        secondary[a]["ctc"]+secondary[a]["vosk"],shifted["ctc"],shifted["vosk"]))
        reports[k] = dict(total=older.summarize(merged),intervals={f"{a}-{b}":tile(merged,a,b) for a,b in older.INTERVALS},
                          strict=merged["strict"],weaker={m:merged[m] for m in ("iq_reader_overlap","ctc_with_am","vosk_with_am")})
    obs = reports["received"]["strict"]
    tokens = {w for w,_ in obs}
    wrong = [{w for w,_ in row["strict"]} for k,row in reports.items() if k!="received"] + false
    survivors = tokens-set.union(*wrong) if len(tokens)>max(map(len,wrong)) else set()
    sides = older.confirm_sidebands([(w,t) for w,t in obs if w in survivors])
    verified = sorted({w for v in sides.values() for w,t in v["lower"] if (w,t) in v["upper"]})
    output(HERE/"results.json",dict(protocol=panel["protocol"],hypotheses=digest(HERE/"hypotheses.json"),
        baseline=BASE,am_tokens=older.AM_SEAL,positive_and_am_controls=digest(older.READBACK/"results.json"),
        seconds=79,arms=reports,wrong_clock_max=max(map(len,false)),wrong_clocks_at_least_observed=sum(len(v)>=len(tokens) for v in false),
        candidates_before_sidebands=sorted(survivors),sidebands=sides,verified=verified))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stage",choices=("prepare","decode","score"))
    {"prepare":prepare,"decode":decode,"score":score}[cli.parse_args().stage]()
