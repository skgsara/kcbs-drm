"""Seal and compare the station-transfer waveform with the fixed Korean readers."""
import argparse
from pathlib import Path
import sys

import numpy as np

from freeze_transfer import HERE, OUT, checked, digest, native, output, rawhash, read, treatments
READBACK=HERE.parent/"readback"
sys.path.insert(0,str(READBACK))
from decode import WINDOWS, models, raw, strong, without_phase
from score_words import (AM_SEAL, INTERVALS, METHODS, confirm_sidebands, corroborated,
                         decode_row, displaced, independent_am, metrics, summarize, time_streams)
from compare import OUT as AM_FOLDER
from score_words import AC, prior

BUNDLED_QUERIES="714ea431320f184ca819d909b76b4e70c6246c47314125bd34bda3ee48d788b4"


def decode():
    if not read(HERE/"results.json")["qualified"]:
        raise ValueError("Ineligible acoustic transfer")
    frozen=read(HERE/"forecasts.json")["native_sources"]["nov28"]
    x,active,pitch,base,_=native("nov28")
    waves,arms=treatments(x,active,pitch,base)
    if arms!=frozen["arms"]:
        raise ValueError("Candidate changed")
    recognize,pins=models()
    rows={}
    waves.pop("baseline")
    wav_path=checked(OUT/"nov28.wav",frozen["signed_wav_sha256"])
    rows["source_wav"]=digest(wav_path)
    for name in ("received","rotated","shuffled","noise"):
        y=waves["received" if name=="noise" else name]
        panels={}
        for a,b in WINDOWS:
            x=y[a*32000:b*32000].astype(float)/32768
            panels[a]=recognize(without_phase(x,a) if name=="noise" else x)
        rows[name]=dict(pcm=rawhash(y),panels=panels)
        print("decoded",name,flush=True)
    output(HERE/"word-hypotheses.json",dict(protocol=digest(HERE/"word-protocol.md"),
           code=digest(Path(__file__)),forecasts=digest(HERE/"forecasts.json"),models=pins,records=rows))


def score():
    hypotheses=read(HERE/"word-hypotheses.json")
    checked(HERE/"word-protocol.md",hypotheses["protocol"])
    checked(Path(__file__),hypotheses["code"])
    checked(HERE/"forecasts.json",hypotheses["forecasts"])
    base=read(READBACK/"hypotheses.json",BUNDLED_QUERIES)
    if base["models"]!=hypotheses["models"]:
        raise ValueError("Different Korean readers")
    refseal=strong.read(raw.checked(AM_FOLDER/"am/hypotheses.json",AM_SEAL))
    secondary,pins=independent_am(refseal)
    if any(hypotheses["models"][k]!=v for k,v in pins.items()):
        raise ValueError("Changed reference models")
    import re, unicodedata
    def normalize(word):
        return "".join(re.findall("[가-힣]",unicodedata.normalize("NFC",word)))
    rng=np.random.default_rng(20261204)
    offsets={a:rng.uniform(2,b-a-2,199) for a,b in WINDOWS}
    false=[set() for _ in range(199)]
    records=dict(hypotheses["records"])
    records.pop("source_wav")
    records["baseline"]=base["arms"]["received"]
    reports={}
    for arm,record in records.items():
        complete={}
        for a,b in WINDOWS:
            ref=time_streams(refseal,AM_FOLDER/"am",f"am-{a}")
            hyp=decode_row(record["panels"][str(a)],b-a,normalize)
            report=metrics(ref,secondary[a],hyp)
            for key,values in report.items():
                complete.setdefault(key,[]).extend((w,t+a) for w,t in values)
            if arm=="received":
                for i,shift in enumerate(offsets[a]):
                    h={m:displaced(v,b-a,shift) for m,v in hyp.items()}
                    false[i].update(w for w,_ in corroborated(ref["ko"],ref["auto"],
                                    secondary[a]["ctc"]+secondary[a]["vosk"],h["ctc"],h["vosk"]))
        parts={f"{a}-{b}":summarize({k:[(w,t) for w,t in seq if a<=t<b] for k,seq in complete.items()}) for a,b in INTERVALS}
        reports[arm]=dict(total=summarize(complete),intervals=parts,strict=complete["strict"],
                  weaker={k:complete[k] for k in ["iq_reader_overlap","ctc_with_am","vosk_with_am"]})
    obs=reports["received"]["strict"]
    wrong=[{w for w,t in v["strict"]} for k,v in reports.items() if k!="received"]+false
    candidates={w for w,t in obs}
    winners=candidates-set.union(*wrong) if len(candidates)>max(map(len,wrong)) else set()
    sides=confirm_sidebands([(w,t) for w,t in obs if w in winners])
    verified=sorted({w for v in sides.values() for w,t in v["lower"] if (w,t) in v["upper"]})
    output(HERE/"word-results.json",dict(protocol=hypotheses["protocol"],code=digest(Path(__file__)),
           hypotheses=digest(HERE/"word-hypotheses.json"),baseline=BUNDLED_QUERIES,
           stock_and_reference_controls=digest(READBACK/"results.json"),am_hypotheses=AM_SEAL,
           recognized_seconds=79,arms=reports,maximum_199_wrong_clocks=max(map(len,false)),
           wrong_clocks_at_least_observed=sum(len(x)>=len(candidates) for x in false),
           candidates_before_sideband_confirmation=sorted(winners),sidebands=sides,verified=verified))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("decode","score"))
    stage=p.parse_args().stage
    (decode if stage=="decode" else score)()
