"""Score the sealed change of carrier against the original station-study gates."""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.io import wavfile

from freeze_transfer import (ARMS, HERE, OUT, PINS, SOURCES, STATION, checked, digest,
                             held_station, load, native, output, rawhash, read, station_forecasts, treatments)


def main():
    seal=HERE/"forecasts.json"
    frozen=read(seal)
    for key,file in (("protocol","protocol.md"),("code","freeze_transfer.py")):
        checked(HERE/file,frozen[key])
    for name,pin in PINS.items():
        checked(STATION/name,pin)
    checked(STATION/"freeze_station.py",frozen["station_application"])
    original=read(HERE.parent/"results.json")
    graph=read(STATION/"results.json")
    station_eval=load("transfer_reference_code",STATION/"evaluate_station.py")
    evaluator=station_eval.scorer()
    cohorts,qual,station={},{},{}
    for name in SOURCES:
        x,active,pitch,base,meta=native(name)
        waves,arms=treatments(x,active,pitch,base)
        record=frozen["native_sources"][name]
        if record["inputs"]!=meta or record["arms"]!=arms or record["baseline_pcm"]!=rawhash(base):
            raise ValueError(f"Unsealed source or waveform {name}")
        if name=="nov28":
            source=checked(OUT/"nov28.wav",record["signed_wav_sha256"])
            if not np.array_equal(waves["received"],wavfile.read(source,mmap=True)[1]):
                raise ValueError("Invalid stored signed forecast")
            radio,refs=evaluator.radio_scores(waves)
            for side,scores in radio.items():
                for panel,r in scores["panels"].items():
                    np.testing.assert_allclose(r["estoi"]["baseline"],original["radio"][side]["panels"][panel]["scores"]["received"],rtol=0,atol=1e-10)
                    r["gain_vs_shuffled"]=r["estoi"]["received"]-r["estoi"]["shuffled"]
                    r["graph_station_estoi"]=graph["radio"][side]["panels"][panel]["estoi"]["received"]
                    r["gain_vs_station_graph"]=r["estoi"]["received"]-r["graph_station_estoi"]
                scores["all_six_above_both_controls"]=all(r["gain_vs_rotated"]>0 and r["gain_vs_shuffled"]>0 for r in scores["panels"].values())
                scores["primary_above_shuffled"]=all(scores["panels"][f"{a}-{b}"]["gain_vs_shuffled"]>0 for a,b in evaluator.PANELS[:2])
                scores["received_at_060"]=sum(r["estoi"]["received"]>=.6 for r in scores["panels"].values())
        else:
            result=evaluator.held_scores(name,waves)
            rows=result["estoi"]
            for k,v in rows.items():
                np.testing.assert_allclose(v["baseline"],original["held"][name]["estoi"][k]["received"],rtol=0,atol=1e-10)
            result["paired_median_vs_shuffled"]=float(np.median([w["received"]-w["shuffled"] for w in rows.values()]))
            result["paired_median_vs_graph_station"]=float(np.median([v["received"]-graph["cohorts"][name]["estoi"][k]["received"] for k,v in rows.items()]))
            cohorts[name]=result
        qual[name]=all(arm["filled_silent_words"]==arm["rails"]==0 and arm["peak"]<=31456 for arm in arms.values())
        print("scored",name,flush=True)
        del waves,x,active,pitch,base
    station_labels=read(STATION/"station-seal.json")["cases"]
    for row in held_station():
        k=f'nov{row["day"]}-{row["t"]}'
        waves,data=station_forecasts(row)
        if data!=frozen["station_holdouts"][k] or rawhash(waves["stock"])!=data["identity"]["stock"]:
            raise ValueError(f"Different station candidate {k}")
        for key in ("day","t","role","source","encoded","masked","stock","signalled_bandwidth","released","harmonic_words"):
            if station_labels[k]["identity"][key]!=data["identity"][key]:
                raise ValueError(f"Station control differs at {k}/{key}")
        target=waves.pop("stock")
        scores={arm:evaluator.estoi(target,val) for arm,val in waves.items()}
        graph_score=read(STATION/"station-results.json")["cases"][k]["estoi"]["received"]
        station[k]=dict(estoi=scores,gain=scores["received"]-scores["baseline"],
                        gain_vs_graph_station=scores["received"]-graph_score)
        qual[k]=all(arm["rails"]==arm["filled_silent_words"]==0 and arm["peak"]<=31456 for arm in data["arms"].values())
        print("scored",k,flush=True)
    gains=[r["gain"] for r in station.values()]
    t=float(np.median(gains))
    gates=dict(primary_beats_baseline_and_both_controls=all(s["primary_beats_both"] and s["primary_above_shuffled"] for s in radio.values()),
               primary_mean_gain_at_least_005=all(s["primary_mean_gain"]>=.005 for s in radio.values()),
               secondary_weighted_gain_positive=all(s["secondary_duration_weighted_gain"]>0 for s in radio.values()),
               held_readings_positive_paired_medians=all(c["paired_median"]>0 for c in cohorts.values()),
               held_station_positive_paired_median=t>0,preserves_gaps_and_headroom=all(qual.values()))
    output(HERE/"results.json",dict(forecasts=digest(seal),scorer=digest(Path(__file__)),
           original_bundled=digest(HERE.parent/"results.json"),graph_station=digest(STATION/"results.json"),
           references=refs,radio=radio,cohorts=cohorts,station=station,station_median_gain=t,
           station_improved=sum(v>0 for v in gains),station_at_060=sum(r["estoi"]["received"]>=.60 for r in station.values()),
           gates=gates,qualified=all(gates.values())))
    if all(gates.values()):
        _,audio=wavfile.read(OUT/"nov28.wav",mmap=True)
        for a,b in evaluator.PANELS[:2]:
            name=HERE/f"nov28-{a}-{b}.flac"
            sf.write(name,audio[a*32000:b*32000],32000,subtype="PCM_16")
            signed,rate=sf.read(name,dtype="int16")
            if rate!=32000 or not np.array_equal(signed,audio[a*32000:b*32000]):
                raise ValueError("Signed excerpt differs from sealed transfer")


if __name__=="__main__":
    main()
