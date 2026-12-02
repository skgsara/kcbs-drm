"""Compare blind time-stamped Korean hypotheses with independent, signed AM evidence."""
import importlib.util
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

from decode_station import AC, HELD, HERE, PREVIOUS, REG

BUNDLED=AC/"voiced-pitch/broadcast-prosody/bundled-harmonics/readback"
sys.path.insert(0,str(BUNDLED))
from score_words import (AM_SEAL, METHODS, OUT, WINDOWS, INTERVALS, confirm_sidebands, corroborated, count,
                         decode_row, displaced, independent_am, metrics, positives, prior, raw, strong, time_streams)


def open_receiver():
    seal=strong.read(HERE/"hypotheses.json")
    assert seal["protocol"]==REG and seal["held"]==HELD
    raw.checked(HERE/"protocol.md",REG)
    raw.checked(HERE/"decode_station.py",seal["code"])
    registered=strong.read(raw.checked(HERE.parent/"held.json",HELD))
    arms={}
    for arm,file_sha in seal["arms"].items():
        records=strong.read(raw.checked(HERE/f"{arm}-hypotheses.json",file_sha))
        assert records["models"]==seal["models"] and records["protocol"]==REG and records["held"]==HELD
        assert records["waveform"]==registered["files"]["nov28"]["arms"][arm]["pcm"]
        arms[arm]=records["panels"]
    old=strong.read(raw.checked(OUT/"voiced-recheck/selected-hypotheses.json",seal["baseline_sha256"]))
    assert old["models"]==seal["models"]
    assert old["arms"]["received"]["waveform"]==registered["files"]["nov28"]["baseline"]["sha256"]
    arms["baseline"]=old["arms"]["received"]["panels"]
    return seal,arms


def main():
    seal,arms=open_receiver()
    am=strong.read(raw.checked(OUT/"am/hypotheses.json",AM_SEAL))
    independent,pins=independent_am(am)
    assert all(seal["models"][k]==v for k,v in pins.items())
    vosk=prior.module("station_stock_vosk",AC/"open-korean-recognition/recognize.py")
    with patch.dict(sys.modules,{"recognize":vosk}):
        corpus=prior.module("station_stock_text",AC/"korean-ctc/score.py")
    positive=positives(seal,corpus)
    rng=np.random.default_rng(20261204)
    displacements={a:rng.uniform(2,b-a-2,199) for a,b in WINDOWS}
    nulls=[set() for _ in range(199)]
    null_am=[set() for _ in range(199)]
    reports,hits={},{}
    for arm,rows in arms.items():
        joint={}
        for a,b in WINDOWS:
            reference=time_streams(am,OUT/"am",f"am-{a}")
            assert rows[str(a)]["samples"]==(b-a)*16000
            hyp=decode_row(rows[str(a)],b-a,corpus.metric.hangul)
            local=metrics(reference,independent[a],hyp)
            for name,seq in local.items():
                joint.setdefault(name,[]).extend((word,a+t) for word,t in seq)
            if arm=="received":
                witness=independent[a]["ctc"]+independent[a]["vosk"]
                for i,shift in enumerate(displacements[a]):
                    moved={m:displaced(hyp[m],b-a,shift) for m in METHODS}
                    nulls[i].update(w for w,_ in corroborated(reference["ko"],reference["auto"],witness,
                                                               moved["ctc"],moved["vosk"]))
                    null_am[i].update(w for w,_ in corroborated(reference["ko"],reference["auto"],displaced(witness,b-a,shift)))
        hits[arm]=joint["strict"]
        reports[arm]=dict(total={k:count(v) for k,v in joint.items()},intervals={
            f"{a}-{b}":{k:count([(w,t) for w,t in v if a<=t<b]) for k,v in joint.items()} for a,b in INTERVALS})
    tested={w for w,_ in hits["received"]}
    controls=[{w for w,_ in v} for k,v in hits.items() if k!="received"]+nulls
    eligible=tested-set.union(*controls) if len(tested)>max(map(len,controls)) else set()
    sidebands=confirm_sidebands([(w,t) for w,t in hits["received"] if w in eligible])
    verified=sorted({w for row in sidebands.values() for w,t in row["lower"] if (w,t) in row["upper"]})
    doc=dict(protocol=REG,hypotheses=raw.digest(HERE/"hypotheses.json"),held=HELD,am=AM_SEAL,
             scorer=raw.digest(Path(__file__)),timed_word_methods=raw.digest(BUNDLED/"score_words.py"),
             registered_analogue_offset_s=-5.28546875,seconds=79,arms=reports,
             max_displaced_receiver_distinct=max(map(len,nulls)),max_displaced_am_witnesses=max(map(len,null_am)),
             stock_controls=positive,eligible_before_sidebands=sorted(eligible),sideband_checks=sidebands,verified=verified)
    strong.save(HERE/"results.json",doc)
    print("verified",len(verified),"weak pairs",reports["received"]["total"]["ctc_with_am"],reports["received"]["total"]["vosk_with_am"])


if __name__=="__main__":
    main()
