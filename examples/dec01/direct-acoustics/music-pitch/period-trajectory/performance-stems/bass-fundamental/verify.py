"""Verify event arithmetic, catalogue exclusion, signed clocks, RF silence and previous controls."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile

import events
import study as s


def synthetic():
    ids = np.repeat([40,42,43,38],12)
    hz = 440*2.**((ids-69)/12)
    table = dict(first=123000,received=np.ones(len(hz),bool),bass=hz,label="known four notes",signed=hz,
                 previous_ordered=hz/2,previous_signed=hz/2)
    np.testing.assert_allclose(events.midi(hz),ids,atol=1e-12)
    assert events.name(69)=="A4" and events.name(40)=="E2"
    case,_ = events.controls([table])
    assert [r["note_name"] for r in case["event_details"]]==["E2","F♯2","G2","D2"]
    assert case["matched"]["novel"]==[[0,1],[2,3]]
    # Loss of a single physical word divides the event and cannot be bridged.
    table["received"][5] = False
    rows,_ = events.events([table])
    assert rows[0]["first"]==123006
    return dict(known_midi=[40,42,43,38],signed_novel_pairs=case["matched"]["novel"],gap_split_verified=True)


def audit():
    official = s.read(s.HERE/"scores.json")
    fit = s.read(s.HERE/"fit.json")
    seal = s.read(s.HERE/"forecasts.json")
    stock = s.read(s.HERE/"studio.json")
    ev = s.read(s.HERE/"events.json")
    for name,pin in (("protocol.md",s.PROTO),("events-protocol.md",fit["events"]),("model.npz",fit["model"]),
         ("forecasts.json",official["forecast"]),("score.py",official["scorer"]),("events.json",official["event_results"]),
         ("notes.py",fit["forecaster"]),("fit.json",seal["fit"]),("forecast.py",seal["code"]),
         ("events.py",ev["scorer"]),("studio.json",seal["studio"])):
        s.checked(s.HERE/name,pin)
    split = {k:{r["artist"] for r in stock["sources"] if r["part"]==k} for k in ("train","test")}
    assert not split["train"]&split["test"] and len(split["test"])==16
    counts = {}
    for group,capture in (("duet","170940"),("solo","173139")):
        pin = seal["forecasts"][group]
        with np.load(s.checked(s.WORK/"forecasts"/pin["file"],pin["sha256"])) as z:
            heard,obs = z["new_pcm"],z["received"]
            assert len(heard)==pin["timeline"]*640 and len(obs)==pin["timeline"]
            assert not heard.reshape(-1,640)[~obs].any()
            assert np.count_nonzero(obs)==pin["received"]
            assert len(z["coords"])==pin["received"] and np.array_equal(np.flatnonzero(obs),z["coords"]-pin["first"])
            dest = s.FIELD/f"nov19-received-period/{capture}/estimated-repeat-rate"
            previous, = s.read(dest/"report.json")["files"]
            rate,old = wavfile.read(s.checked(dest/previous["file"],pin["existing_signed"]))
            assert rate==32000 and np.array_equal(old,z["original_pcm"])
            assert np.array_equal(np.isfinite(z["new"]),obs)
            counts[group] = dict(signed_samples=len(heard),silence_samples=int((~obs).sum()*640),
                max_magnitude=int(np.max(np.abs(heard.astype(int)))),original_full_signed_reproduced=True)
        reported = ev["programmes"][group]
        legit = {"signed":[],"previous_signed":[],"previous_ordered":[]}
        for row in reported["event_details"]:
            for key in legit:
                good = row["hits"][key]>=4 and 5*row["hits"][key]>=3*row["words"]
                legit[key].append(good)
        for a,b in reported["matched"]["novel"]:
            assert all(legit["signed"][k] and not (legit["previous_signed"][k] or legit["previous_ordered"][k]) for k in (a,b))
    out = dict(protocol=s.PROTO,fit=s.digest(s.HERE/"fit.json"),scores=s.digest(s.HERE/"scores.json"),
               code=s.digest(Path(__file__)),training_artists=len(split["train"]),test_artists=len(split["test"]),
               synthetic=synthetic(),native=counts,decision=official["gates"])
    s.save(s.HERE/"verification.json",out)


if __name__=="__main__":
    audit()
