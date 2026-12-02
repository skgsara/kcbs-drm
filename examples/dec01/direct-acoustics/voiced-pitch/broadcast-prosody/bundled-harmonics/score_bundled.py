"""Check whole signed files and evaluate fixed stock and independently timed AM references."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.io import wavfile

from freeze import AC, FIELD, HERE, OUT, PROSODY, ROOT, checked, read, save, sha
from evaluate import load_module
from forecast import PANELS
from score_mix import readings
from voiced_score import estoi

def checked_pcm(meta):
    rate,w=wavfile.read(checked(ROOT/meta["path"],meta["sha256"]),mmap=True)
    assert rate==32000 and w.ndim==1 and w.dtype==np.int16
    return w

def main():
    seal=read(HERE/"forecasts.json")
    checked(HERE/"protocol.md",seal["protocol"])
    checked(HERE/"freeze.py",seal["code"])
    checked(ROOT/"scripts/kcbs_harmonic_speech.py",seal["engine"])
    waves={}
    health={}
    for name,row in seal["sources"].items():
        waves[name]={k:checked_pcm(m) for k,m in dict(baseline=row["baseline"],**row["arms"],graph=row["current_graph"]).items()}
        w=waves[name]; shape=w["baseline"].shape
        assert all(a.shape==shape for a in w.values())
        gap=~w["baseline"].reshape(-1,640).any(1)
        health[name]={}
        for arm,x in w.items():
            health[name][arm]=dict(rails=int(np.sum((x==-32768)|(x==32767))),
                peak=max(-int(x.min()),int(x.max())),added_at_silence=int(np.count_nonzero(x.reshape(-1,640)[gap])))
    studio={}
    donors=read(PROSODY/"envelope-diagnostic/estimator/studio.json")["sources"]
    for name,rec in donors.items():
        target=checked_pcm(rec["stock"])
        studio[name]={k:estoi(target,x) for k,x in waves[name].items()}
    held={name:readings(name,waves[name]) for name in ("kss","fleurs")}
    for name,r in held.items():
        t=r["estoi"].values()
        r["compared_to_rotated"]=float(np.median([q["received"]-q["rotated"] for q in t]))
        r["compared_to_graph"]=float(np.median([q["received"]-q["graph"] for q in t]))
    sys.path.append(str(FIELD/"open-speech/python"))
    am=load_module("bundled_harmonics_reference",AC/"simulcast-validation/sideband-reference/listening/compare.py")
    info=read(ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json")
    full,sr=sf.read(checked(FIELD/"simulcast-validation/comparison/6100.wav",info["am_sha256"]))
    assert sr==12000
    radio={}
    for label,w in (("full",full),("lower",am.sidebands()["lower"])):
        panels={}
        for a,b in PANELS:
            n=(b-a)*32000
            target=am.aligned(w,a,n)
            shifted=am.aligned(w,a+5,n)
            pieces={k:x[a*32000:b*32000] for k,x in waves["nov28"].items()}
            scores={k:estoi(target,x) for k,x in pieces.items()}
            panels[f"{a}-{b}"]=dict(scores=scores, gain=scores["received"]-scores["baseline"],
                  shifted={k:estoi(shifted,pieces[k]) for k in ("baseline","received")})
        primary=[panels[f"{a}-{b}"] for a,b in PANELS[:2]]
        transfer=[panels[f"{a}-{b}"]["gain"] for a,b in PANELS[2:]]
        radio[label]=dict(panels=panels,primary_mean_gain=float(np.mean([p["gain"] for p in primary])),
            primary_support=all(p["gain"]>=.005 and p["scores"]["received"]>p["scores"]["rotated"] for p in primary),
            secondary_weighted_gain=float(np.average(transfer,weights=[b-a for a,b in PANELS[2:]])))
    gates=dict(held=all(r["paired_median"]>0 for r in held.values()),studio=sum(v["received"]>v["baseline"] for v in studio.values())>=6,
               main=all(r["primary_support"] and r["primary_mean_gain"]>=.015 for r in radio.values()),
               transfer=all(r["secondary_weighted_gain"]>0 for r in radio.values()),
               levels=all(v[k]["rails"]==v[k]["added_at_silence"]==0 and v[k]["peak"]<=31456 for v in health.values() for k in ("received","rotated")))
    forecasts=sha(HERE/"forecasts.json")
    publication={}
    for a,b in PANELS[:2]:
        x=waves["nov28"]["received"][a*32000:b*32000]
        path=HERE/f"nov28-{a}-{b}-bundled-harmonic.flac"
        sf.write(path,x,32000,subtype="PCM_16")
        test,rate=sf.read(path,dtype="int16")
        assert rate==32000 and np.array_equal(x,test)
        publication[path.name]=dict(sha256=sha(path),samples=len(x),start_sample=a*32000)
    save(HERE/"results.json",dict(forecasts=forecasts,score=sha(Path(__file__)),studio=studio,held=held,radio=radio,
         health=health,gates=gates,qualified=all(gates.values()),references=dict(am=info["am_sha256"],iq=am.am.IQ),
         excerpts=publication))
if __name__=="__main__":
    main()
