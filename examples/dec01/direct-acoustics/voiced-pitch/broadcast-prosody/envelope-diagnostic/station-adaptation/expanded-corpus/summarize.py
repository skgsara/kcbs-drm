"""Recheck the larger donor corpus decision using sealed quality measurements."""
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def digest(name):
    return sha256((HERE/name).read_bytes()).hexdigest()


def summarize():
    train,held,station=read("training.json"),read("results.json")["held"],read("station-results.json")
    assert read("results.json")["forecasts"]==digest("held.json") and station["seal"]==digest("station-seal.json")
    grades=dict(at_least_24_donors=train["count"]>=24)
    for band,entry in held["nov28"]["sides"].items():
        primary=[entry["panels"][name] for name in ("57-76","95-114")]
        other=[v for name,v in entry["panels"].items() if name not in ("57-76","95-114")]
        mean=sum(r["estoi"]["received"]-r["estoi"]["seven_donors"] for r in primary)/2
        secondary=sum((r["estoi"]["received"]-r["estoi"]["seven_donors"])*r["seconds"] for r in other)/sum(r["seconds"] for r in other)
        assert abs(mean-entry["primary_mean_over_seven"])<1e-10 and abs(secondary-entry["secondary_weighted_over_seven"])<1e-10
        grades[band+"_programmes"]=all(r["estoi"]["received"]>max(r["estoi"][a] for a in ("seven_donors","rotated","shuffled")) for r in primary) and mean>=.002 and secondary>0
    grades["kss"]=held["kss"]["median_over_seven"]>0
    grades["fleurs"]=held["fleurs"]["median_over_seven"]>0
    grades["new_station_holdouts"]=station["median_new_over_seven"]>0
    forecast=read("held.json")
    grades["preserved_gaps_and_headroom"]=all(row["peak"]<=31456 and row["filled_silent_words"]==row["rails"]==0
                                for modes in forecast["files"].values() for row in modes.values())
    summary=dict(training=digest("training.json"),held=digest("results.json"),station=digest("station-results.json"),
                 accepted=all(grades.values()),gates=grades)
    (HERE/"decision.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(summary)


if __name__=="__main__":
    summarize()
