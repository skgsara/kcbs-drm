"""Separate held word errors inside the authored reading spans and in their padding."""
from pathlib import Path
import numpy as np
from evaluate_playback import COHORT, FIELD, HERE, ROOT, checked, geometry, levels, pcm, read, rms_error, save, sha, truth, verify


def cohort(name,r):
    waves,row,pred=verify(r)
    folder=FIELD/COHORT[name][0]
    meta=read(checked(folder/"frozen.json",COHORT[name][1]))
    base=waves["baseline"].reshape(-1,640)
    path=folder/("speech.192" if name=="kss" else "forced/speech.192")
    ref=meta["files"]["stock"]
    stock=pcm(checked(folder/ref["path"],ref["sha256"]))
    geo=geometry(ROOT/r["projection"],r["first"],base)
    exc,target=truth(geo,path,base,stock)
    centers=row*640+320
    inside=np.zeros(len(row),bool)
    counts={}
    for u in meta["utterances"]:
        selected=(u["start_sample"]<=centers)&(centers<u["end_sample"])
        assert not np.any(selected & inside)
        inside|=selected
        counts[u["filename"]]=int(selected.sum())
    result={}
    for label,sel in (("word_center_within_annotated_utterance",inside),("word_center_in_padding",~inside)):
        stats={}
        if sel.any():
            for arm,w in waves.items():
                stats[arm]=rms_error(levels(w.reshape(-1,640)[row[sel]]),target[sel])
        result[label]=dict(eligible=int(sel.sum()),acoustic=stats)
    return dict(**result,counts_by_reading=counts,readings_with_any_eligible=sum(x>0 for x in counts.values()))


if __name__=="__main__":
    f=read(HERE/"forecast.json")["files"]
    save(HERE/"exposure.json",dict(forecast_sha256=sha(HERE/"forecast.json"),scorer_sha256=sha(Path(__file__)),
                                  cohorts={n:cohort(n,f[n]) for n in ("kss","fleurs")}))
