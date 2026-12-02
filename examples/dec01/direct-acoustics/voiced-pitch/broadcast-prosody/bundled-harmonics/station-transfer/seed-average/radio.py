"""Evaluate the predeclared two-pass November 28 test only after held stocks pass."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from ensemble import HERE,ROOT,STATION,checked,digest,load,masked_source,output,read,rawhash,render


def main():
    held=read(HERE/"held.json")
    checked(HERE/"study.py",held["score_code"])
    if not held["all_held_gates_pass"]:
        raise SystemExit("The held stock gate stopped the preregistered radio experiment")
    study=read(HERE/"forecasts.json",held["forecasts"])
    checked(HERE/"ensemble.py",study["engine"])
    checked(HERE/"protocol.md",study["protocol"])
    previous=read(HERE.parent/"forecasts.json",study["ordinary_station"])
    native,first,released=masked_source("nov28")
    src=previous["native_sources"]["nov28"]["arms"]["received"]["pcm"]
    with TemporaryDirectory() as folder:
        waves,forecast=render(native,first,released,src,Path(folder))
        out=HERE/"radio-forecast.json"
        output(out,dict(protocol=study["protocol"],held=digest(HERE/"held.json"),source=forecast))
        sealed=read(out)
        for k,v in waves.items():
            if rawhash(v)!=sealed["source"]["arms"][k]["pcm"]:
                raise ValueError("Signed radio forecast changed")
        scorer=load("conditional_seed_scorer",STATION/"evaluate_station.py").scorer()
        radio,refs=scorer.radio_scores(dict(baseline=waves["seed0"],received=waves["mean"],rotated=waves["shuffled"],**waves))
        gates={}
        for side,results in radio.items():
            panels=results["panels"]
            all_primary=[]
            for a,b in scorer.PANELS:
                row=panels[f"{a}-{b}"]
                v=row["estoi"]
                row["gain_vs_avg_single"]=v["mean"]-sum(v[f"seed{i}"] for i in range(4))/4
                if (a,b) in scorer.PANELS[:2]:
                    all_primary.append(row["gain"]>0 and row["gain_vs_avg_single"]>0 and row["gain_vs_rotated"]>0)
            gates[side]=all(all_primary) and results["primary_mean_gain"]>=.005 and results["secondary_duration_weighted_gain"]>0
        output(HERE/"radio-scores.json",dict(forecasts=digest(out),code=digest(Path(__file__)),references=refs,
                  radio=radio,gates=gates,accepted=all(gates.values())))
        if all(gates.values()):
            directory=ROOT/"work/dec02-spectrum/broadcast-prosody/bundled-harmonics/station-transfer"
            wavfile.write(directory/"nov28-seed-mean.wav",32000,waves["mean"])


if __name__=="__main__":
    main()
