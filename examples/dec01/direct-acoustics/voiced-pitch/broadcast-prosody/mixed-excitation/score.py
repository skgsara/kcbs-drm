"""Score the sealed mixed-excitation signed PCM against held stock speech and independent AM."""
from pathlib import Path

import numpy as np
import soundfile as sf

from mix import FIELD, HERE, PIN, ROOT, checked, pcm, read, save, sha, target
from score_mix import COHORT, PANELS, broadcast, readings


def main():
    checked(HERE/"protocol.md",PIN)
    seal=HERE/"forecasts.json"
    frozen=read(seal)
    checked(HERE/"training.json",frozen["training"])
    fit=read(HERE/"training.json")
    # Verify the complete archived signed waves, native schedules and gap conditions first.
    inputs={}
    levels={}
    for name,row in frozen["files"].items():
        checked(ROOT/row["projection"]["path"],row["projection"]["sha256"])
        base=pcm(checked(ROOT/row["baseline"]["path"],row["baseline"]["sha256"]))
        assert base.size==row["words"]*640
        silent=~base.reshape(-1,640).any(1)
        waves={"baseline":base}
        levels[name]={}
        for arm,meta in row["arms"].items():
            y=pcm(checked(ROOT/meta["path"],meta["sha256"]))
            assert y.shape==base.shape
            health=dict(peak=max(-int(y.min()),int(y.max())),
                        rails=int(np.count_nonzero((y==-32768)|(y==32767))),
                        filled_silent_words=int(y.reshape(-1,640)[silent].any(1).sum()))
            assert all(meta[k]==v for k,v in health.items()) and health["peak"]<=31456
            assert health["rails"]==health["filled_silent_words"]==0
            waves[arm]=y
            levels[name][arm]=health
        with np.load(checked(ROOT/row["fields"]["path"],row["fields"]["sha256"]),allow_pickle=False) as fields:
            active=fields["native_word"]-int(fields["first"])
            hz=fields["hz"]
            assert np.array_equal(fields["rotated"],np.roll(fields["received"],len(active)//2,axis=0))
            assert np.allclose(fields["constant"],fields["constant"][0])
            inputs[name]=(waves,active,hz)
    cohorts={}
    for name in ("kss","fleurs"):
        waves,active,hz=inputs[name]
        row=readings(name,waves)
        rows=list(row["estoi"].values())
        row["paired_median_against"]={a:float(np.median([r["received"]-r[a] for r in rows]))
                                      for a in ("baseline","rotated","constant")}
        folder=FIELD/COHORT[name][0]
        src=read(checked(folder/"frozen.json",COHORT[name][1]))["files"]["stock"]
        stock,rate=sf.read(checked(folder/src["path"],src["sha256"]),dtype="float64")
        assert rate==32000 and len(stock)==len(waves["baseline"])
        expected=target(stock,active,hz)
        row["signed_aperiodicity_mae_by_band"]={a:np.mean(abs(target(y,active,hz)-expected),axis=0).tolist()
                                                for a,y in waves.items()}
        cohorts[name]=row
        print(name,row["paired_median_against"],flush=True)
    radio=broadcast(inputs["nov28"][0])
    arms=("baseline","constant","rotated")
    main_panels=[radio[f"{a}-{b}"] for a,b in PANELS[:2]]
    other=[radio[f"{a}-{b}"] for a,b in PANELS[2:]]
    primary_gain=float(np.mean([s["gain"] for s in main_panels]))
    additional=float(np.average([s["gain"] for s in other],weights=[s["seconds"] for s in other]))
    gates=dict(studio_estoi=fit["ranking"][str(fit["strength"])]["median"]>0,
               held_beats_comparisons=all(min(row["paired_median_against"].values())>0 for row in cohorts.values()),
               primary_beats_comparisons=all(s["estoi"]["received"]>s["estoi"][a] for s in main_panels for a in arms),
               primary_mean_gain=primary_gain>=.005,additional_gain=additional>0,headroom_and_gaps=True)
    save(HERE/"results.json",dict(forecasts=sha(seal),protocol=PIN,scorer=sha(Path(__file__)),cohorts=cohorts,
                 radio=radio,primary_mean_gain=primary_gain,additional_weighted_gain=additional,
                 levels=levels,gates=gates,recommended=all(gates.values())))


if __name__=="__main__":
    main()
