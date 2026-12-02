"""Test the fixed seed ensemble on labelled held stock before any broadcast scoring."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np

from ensemble import AC,HERE,ROOT,STATION,checked,digest,load,masked_source,output,prep,rawhash,read,render,station_baseline
from freeze_transfer import held_station
from voiced_score import estoi

ARMS=("seed0","seed1","seed2","seed3","mean","shuffled")


def gains(rows):
    values=list(rows.values())
    result=dict(count=len(values),median={k:float(np.median([r[k] for r in values])) for k in ARMS},
                at_060=sum(r["mean"]>=.60 for r in values))
    for key in ("seed0","singles_average","shuffled"):
        differences=[r["mean"]-(sum(r[f"seed{i}"] for i in range(4))/4 if key=="singles_average" else r[key]) for r in values]
        result[key]=dict(paired_median=float(np.median(differences)),improved=sum(v>0 for v in differences))
    result["passed"]=(result["seed0"]["paired_median"]>=.005 and result["seed0"]["improved"]>len(values)/2
                      and result["singles_average"]["paired_median"]>0 and result["shuffled"]["paired_median"]>0)
    return result


def main():
    before=read(HERE.parent/"forecasts.json")
    stocks={}
    waves={}
    forecasts={}
    with TemporaryDirectory() as td:
        taskdir=Path(td)
        for name in ("kss","fleurs"):
            native,first,original=masked_source(name)
            ordinary=before["native_sources"][name]["arms"]["received"]["pcm"]
            waves[name],forecasts[name]=render(native,first,original,ordinary,taskdir)
            print("sealed cohort",name,flush=True)
        for row in held_station():
            name=f'nov{row["day"]}-{row["t"]}'
            with TemporaryDirectory(dir=taskdir) as sub:
                d,identity=prep.prepare(row,Path(sub),station_baseline())
                if identity!=before["station_holdouts"][name]["identity"]:
                    raise ValueError(f"Changed independently prepared station control {name}")
                stocks[name]=d["stock"]
                del d
                ordinary=before["station_holdouts"][name]["arms"]["received"]["pcm"]
                waves[name],forecasts[name]=render(Path(sub)/"direct.npz",0,Path(sub)/"released/estimate-001.wav",ordinary,taskdir)
                forecasts[name]["stock_ref_sha256"]=rawhash(stocks[name])
            print("sealed clip",name,flush=True)
        # Persist every signed hash before invoking the held scoring functions.
        out=HERE/"forecasts.json"
        output(out,dict(protocol=digest(HERE/"protocol.md"),engine=digest(HERE/"ensemble.py"),driver=digest(Path(__file__)),
                        ordinary_station=digest(HERE.parent/"forecasts.json"),sources=forecasts))
        seal=read(out)
        for name,sigs in forecasts.items():
            for k in ARMS:
                if rawhash(waves[name][k])!=seal["sources"][name]["arms"][k]["pcm"]:
                    raise ValueError("Unsealed held waveform")
        evaluator=load("seed_envelope_evaluation",STATION/"evaluate_station.py").scorer()
        groups={}; rows={}
        for name in ("kss","fleurs"):
            packaged={"baseline":waves[name]["seed0"],"received":waves[name]["mean"],**waves[name]}
            result=evaluator.held_scores(name,dict(packaged,rotated=waves[name]["shuffled"]))
            rows[name]={label:{k:r[k] for k in ARMS} for label,r in result["estoi"].items()}
            groups[name]=gains(rows[name])
        rows["station"]={k:{arm:estoi(target,waves[k][arm]) for arm in ARMS} for k,target in stocks.items()}
        groups["station"]=gains(rows["station"])
        output(HERE/"held.json",dict(forecasts=digest(out),score_code=digest(Path(__file__)),cohorts=groups,
               all_held_gates_pass=all(r["passed"] for r in groups.values()),scores=rows))


if __name__=="__main__":
    main()
