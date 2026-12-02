"""Check disjoint native pitch bits against the discovery-only archive timing nominations."""
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
import json
import subprocess
import sys

import numpy as np

from cache import ARCHIVE,HERE,WORK,digest
from search import CLEAN,ORIGIN,PROTOCOL,SPEAKERS,dump

PITCH=HERE.parents[2]/"nov15-reference/pitch"
sys.path.insert(0,str(PITCH))
spec=spec_from_file_location("day_original_pitch",PITCH/"score.py")
pitch=module_from_spec(spec)
spec.loader.exec_module(pitch)

def load_audio(path,start=None,duration=None):
    args=["ffmpeg","-v","error"]
    if start is not None:args+=["-ss",f"{start:.8f}"]
    args+=["-i",path]
    if duration is not None:args+=["-t",str(duration)]
    raw=subprocess.check_output([*args,"-ac","1","-ar","12800","-f","f32le","-"])
    return np.frombuffer(raw,"<f4").astype(float)

def compare_at(a,b,loc,t,hz,donors):
    select=(t>=a)&(t<b)
    times=t[select]-a
    f=hz[select]
    if not len(f):
        return dict(archive_s=loc,observations=0,passes=False)
    start=max(0.,loc-12)
    span=b-a
    audio=load_audio(ARCHIVE,start,span+24)
    shifts=[s for s in (0,-10,-5,-2,2,5,10) if (loc-start+times[0]+s)*12800>=256
            and (loc-start+times[-1]+s)*12800+256<len(audio)]
    estimates=pitch.references(audio,loc-start,times,shifts)
    scores={}
    for method,vs in estimates.items():
        controls={str(k):v for k,v in vs.items()}
        controls["rotated_observations"]=np.roll(vs[0],len(f)//2)
        for k,source in donors.items():
            controls[k]=pitch.f0(source[method],12+times%12)
        def assess(vals):
            valid=np.isfinite(vals)
            hits=valid&(np.abs(1200*np.log2(vals/f))<=100)
            return dict(n=int(valid.sum()),hits=int(hits.sum()),all_rate=float(hits.mean()))
        results={k:assess(v) for k,v in controls.items()}
        best=max((v["all_rate"],k) for k,v in results.items() if k!="0")
        observed=results["0"]["all_rate"]
        scores[method]=dict(scores=results,margin=observed-best[0],strongest_control=best[1],
                            passes=len(f)>=25 and observed>=.25 and observed-best[0]>=.08)
    return dict(archive_s=loc,observations=len(f),scores=scores,passes=bool(all(r["passes"] for r in scores.values())))

def main():
    assert digest(HERE/"protocol.md")==PROTOCOL
    discover=json.loads((HERE/"discovery.json").read_bytes())
    assert digest(HERE/"search.py")==discover["script"]
    seal=json.loads((PITCH/"queries.json").read_bytes())
    assert digest(PITCH/"queries.npz")==seal["archive"]
    with np.load(PITCH/"queries.npz",allow_pickle=False) as z:
        t=z["original_word"]/50+.0175
        hz=z["original_hz"]
    donors={}
    for k in SPEAKERS:
        x=np.tile(load_audio(CLEAN/k/"source.wav",0,12),4)
        donors[k]={"raw":x,"whitened":pitch.whiten(x)}
    output={}
    for stage in ("calibration","prospective"):
        rows=[]
        for row in discover[stage]:
            a,b=row["start"],row["end"]
            if not row["eligible"]:
                rows.append(dict(start=a,end=b,eligible=False)); continue
            picks={r["archive_s"] for r in row["trained"] if r["passes"]}
            picks.add(row["held_strongest"]["archive_s"])
            if stage=="calibration":picks.add(ORIGIN+a)
            physical=[compare_at(a,b,loc,t,hz,donors) for loc in sorted(picks)]
            true={r["archive_s"] for r in row["trained"] if r["passes"]}
            kept=[r["archive_s"] for r in physical if r["passes"] and r["archive_s"] in true]
            rows.append(dict(start=a,end=b,eligible=True,measurements=physical,corroborated=kept))
            print(stage,a,b,[(r["archive_s"],r["observations"],r["passes"]) for r in physical],flush=True)
        output[stage]=rows
    out=dict(protocol=PROTOCOL,script=digest(Path(__file__)),discovery=digest(HERE/"discovery.json"),
             sealed_query=seal["archive"],pitch_scorer=digest(PITCH/"score.py"),**output)
    dump(HERE/"corroboration.json",out)

if __name__=="__main__":
    main()
