"""Freeze and compare the expanded corpus against both prior speech profiles."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from expanded_train import HERE, OUT, PARENT, PIN, digest, read, save
from prepare import prepare, state
from freeze_station import EST, adjusted, native, predict, schedule, waveform, rawhash
from evaluate_station import scorer
from voiced_score import estoi

ARMS=("received","rotated","shuffled")
HELD=("kss","fleurs","nov28")


def weights():
    m=read(HERE/"training.json")
    source=HERE/"weights.npz"
    assert m["model"]==digest(source)
    with np.load(source,allow_pickle=False) as z:
        return {kind:{k.removeprefix(p):z[k] for k in z if k.startswith(p)}
                for kind,p in (("received","base_"),("shuffled","null_"))}


def render(x,a,p,b,model,arm):
    key="shuffled" if arm=="shuffled" else "received"
    db=schedule(predict(x,model[key]),a,p,.5,1.)
    if arm=="rotated":
        db[a]=np.roll(db[a],a.sum()//2,axis=0)
    y,stats=waveform(b,db,a)
    assert stats["rails"]==stats["filled_silent_words"]==0 and stats["peak"]<=31456
    return y,stats


def frozen():
    model=weights()
    files={}
    for name in HELD:
        entry={}
        for arm in ARMS:
            y,stats=render(*native(name),model,arm)
            entry[arm]=dict(pcm=rawhash(y),**stats)
        files[name]=entry
        print("froze IQ",name,flush=True)
    save(HERE/"held.json",dict(code=digest(Path(__file__)),protocol=PIN,model=digest(HERE/"weights.npz"),files=files))


def score_held():
    seal=read(HERE/"held.json")
    assert seal["code"]==digest(Path(__file__))
    previous=read(PARENT/"results.json")
    original=read(EST/"results.json")
    ev=scorer(); model=weights()
    result={}
    for name in HELD:
        data=native(name)
        waves={"baseline":data[-1]}
        for arm in ARMS:
            y,_=render(*data,model,arm)
            assert rawhash(y)==seal["files"][name][arm]["pcm"]
            waves[arm]=y
        if name=="nov28":
            r,refs=ev.radio_scores(waves)
            for side,record in r.items():
                for panel,values in record["panels"].items():
                    row=values["estoi"]
                    old=previous["radio"][side]["panels"][panel]["estoi"]
                    assert abs(row["baseline"]-old["baseline"])<=1e-10
                    row["seven_donors"]=old["received"]
                    row["seoul"]=original["radio"][side]["panels"][panel]["estoi"]["received"]
                    values["gain_over_seven"]=row["received"]-old["received"]
                principal,others=([record["panels"][f"{a}-{b}"] for a,b in group] for group in (ev.PANELS[:2],ev.PANELS[2:]))
                mean=float(np.mean([v["gain_over_seven"] for v in principal]))
                other=float(np.average([v["gain_over_seven"] for v in others],weights=[v["seconds"] for v in others]))
                record.update(primary_mean_over_seven=mean,secondary_weighted_over_seven=other,
                              passes=mean>=.002 and other>0 and all(v["gain_over_seven"]>0 and
                                v["estoi"]["received"]>max(v["estoi"]["rotated"],v["estoi"]["shuffled"]) for v in principal))
            result[name]=dict(sides=r,references=refs)
        else:
            r=ev.held_scores(name,waves)
            gains=[]
            for key,scores in r["estoi"].items():
                old=previous["cohorts"][name]["estoi"][key]
                assert abs(scores["baseline"]-old["baseline"])<=1e-10
                scores["seven_donors"]=old["received"]
                scores["seoul"]=original["cohorts"][name]["estoi"][key]["received"]
                gains.append(scores["received"]-scores["seven_donors"])
            r["median_over_seven"]=float(np.median(gains))
            r["improved_over_seven"]=sum(x>0 for x in gains)
            result[name]=r
    save(HERE/"results.json",dict(forecasts=digest(HERE/"held.json"),original=digest(PARENT/"results.json"),held=result))


def station():
    selected=[r for r in read(PARENT/"screen.json")["selected"] if r["role"]!="train"]
    selected += [r for r in read(HERE/"screen.json")["selected"] if r["role"]!="train"]
    donor=read(HERE/"training.json")
    restricted={r["source"] for r in donor["donors"]}
    assert not (restricted & {r["pcm"] for r in selected})
    model=weights(); props=state()
    items={}; waves={}
    for row in selected:
        key=f'nov{row["day"]}-{row["t"]}'
        with TemporaryDirectory(dir=OUT) as scratch:
            rec,proof=prepare(row,Path(scratch),props)
            data=tuple(rec[k] for k in ("x","active","pitch","carrier"))
            y={arm:render(*data,model,arm)[0] for arm in ARMS}
            y["seven_donors"]=adjusted(*data,"received")[0]
            y["baseline"]=data[-1]
            items[key]=dict(role=row["role"],identity=proof,pcm={k:rawhash(v) for k,v in y.items()})
            waves[key]=(y,rec["stock"])
        print("froze archive",key,flush=True)
    seal=HERE/"station-seal.json"
    save(seal,dict(protocol=PIN,model=donor["model"],items=items))
    scores={}; novel=[]
    for key,(y,target) in waves.items():
        info=items[key]
        assert rawhash(target)==info["identity"]["stock"]
        row={k:estoi(target,v) for k,v in y.items()}
        scores[key]=dict(quality=row,role=info["role"],gain_over_seven=row["received"]-row["seven_donors"])
        if info["role"]=="fresh-validation":
            novel.append(scores[key]["gain_over_seven"])
    baseline=read(PARENT/"station-results.json")["cases"]
    for key,saved in baseline.items():
        np.testing.assert_allclose(scores[key]["quality"]["seven_donors"],saved["estoi"]["received"],rtol=0,atol=1e-10)
    assert novel
    save(HERE/"station-results.json",dict(seal=digest(seal),rows=scores,median_new_over_seven=float(np.median(novel))))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("freeze","score","station"))
    {"freeze":frozen,"score":score_held,"station":station}[parser.parse_args().stage]()
