"""Seal signed bass note forecasts before loading any held pitch labels."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

import notes
import study as s
from fit import EVENTS
from estimate_kcbs_speech import observed

PANELS = {"duet":[(f"duet-{a}",a,500 if a<60 else 300) for a in (20,30,40,50,60)],
          "solo":[("first-half",0,2750),("second-half",55,2750)]}
TAKES = {"duet":"170940","solo":"173139"}
KINDS = ("new","original","prior")


def panel_measures(waves,panels):
    out = {}
    for kind in KINDS[:2]:
        heard = resample_poly(waves[kind].astype(float)/32768,1,2).astype("f4")
        for label,t,n in panels:
            out[kind+"_"+label] = s.pitches(heard,t,n,"query")
    return out


def run():
    s.checked(s.HERE/"events-protocol.md",EVENTS)
    fit = s.read(s.HERE/"fit.json")
    assert fit["forecaster"]==s.digest(s.HERE/"notes.py")
    old = s.period.load_model(s.checked(s.ROOT/"models/kcbs-music-repeat-rate-v1.npz",s.PERIOD))
    with np.load(s.checked(s.HERE/"model.npz",fit["model"]),allow_pickle=False) as z:
        new = dict(z)
    folder = s.WORK/"forecasts"
    folder.mkdir(exist_ok=True)
    rows = {}
    for r in s.read(s.HERE/"studio.json")["sources"]:
        if r["part"]!="test":
            continue
        with np.load(s.checked(s.WORK/"studio-inputs"/r["file"],r["sha256"])) as z:
            assert z.files==["words"]
            words = z["words"]
        pred = notes.predict(words,old,new)
        waves = {k:notes.tone(pred[k]) for k in KINDS}
        probes = panel_measures(waves,[("full",0,len(words))])
        out = folder/r["file"]
        np.savez_compressed(out,**pred,**probes,**{k+"_pcm":v for k,v in waves.items()})
        rows[r["id"]] = dict(file=out.name,sha256=s.digest(out),words=len(words),artist=r["artist"],input=r["sha256"])
    for group,take in TAKES.items():
        base = s.FIELD/("programme-listening/nov19-"+group+"-reacquire")
        rep = s.read(base/"report.json")
        radio = s.read(base/"radio/report.json")
        branch = radio.get("diversity",{})
        native = (branch if branch.get("status")=="combined" else radio)["direct_slots"]["file"]
        projection = s.checked(base/"radio"/native,rep["music"]["projection_sha256"])
        coords,words = observed(projection)
        row, = rep["music"]["files"]
        first,n = row["first_native_tick"]*20+row["first_slot"],row["timeline_slots"]
        count = np.zeros(n,bool)
        for start,k in row["received_ranges"]:
            count[start:start+k] = True
        delta = coords-first
        np.testing.assert_array_equal(np.flatnonzero(count),delta)
        pred = {k:np.full(n,np.nan) for k in KINDS}
        waves = {k:np.zeros(n*640,"<i2") for k in KINDS}
        support = np.zeros(n,bool)
        for ix in np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1):
            piece = notes.predict(words[ix],old,new)
            position = delta[ix]
            support[position] = piece["both_layouts"]
            for k in KINDS:
                pred[k][position] = piece[k]
                waves[k][position[0]*640:(position[-1]+1)*640] = notes.tone(piece[k])
        historic = s.FIELD/f"nov19-received-period/{take}/estimated-repeat-rate"
        previous = s.read(historic/"report.json")
        assert s.digest(projection)==previous["projection_sha256"]
        oldrow, = previous["files"]
        rate,old_audio = wavfile.read(s.checked(historic/oldrow["file"],oldrow["sha256"]))
        assert rate==32000
        np.testing.assert_array_equal(old_audio,waves["original"])
        probes = panel_measures(waves,PANELS[group])
        out = folder/(group+".npz")
        np.savez_compressed(out,coords=coords,first=first,received=count,both_layouts=support,
             **pred,**probes,**{k+"_pcm":v for k,v in waves.items()})
        rows[group] = dict(file=out.name,sha256=s.digest(out),first=first,timeline=n,received=len(coords),
                  native_projection=s.digest(projection),iq=rep["iq_sha256"],native_pairs=rep["consumed_sample_pairs"],
                  existing_signed=oldrow["sha256"],new_pcm=s.raw(waves["new"]),panels=PANELS[group])
    seal = dict(protocol=s.PROTO,events=EVENTS,fit=s.digest(s.HERE/"fit.json"),code=s.digest(Path(__file__)),
                model=fit["model"],studio=s.digest(s.HERE/"studio.json"),forecasts=rows)
    s.save(s.HERE/"forecasts.json",seal)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
