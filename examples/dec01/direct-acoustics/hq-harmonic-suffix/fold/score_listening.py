"""Open the independent music references only after checking every signed forecast."""
import importlib.util
import json
from pathlib import Path

import numpy as np

from listen import HALF, HERE, N, ROOT, STUDY, WORK, save, sha, verified

def rows(w):
    # 40 ms gives a 25 Hz frequency grid; the upper interval is half-open.
    amp=abs(np.fft.rfft(w.astype(float)*np.hanning(1280), axis=1))[:,256:568]
    return 20*np.log10(1+amp)

def main():
    receipt=json.loads((HERE/"listening-seal.json").read_bytes())
    assert receipt["code"]==sha(HERE/"listen.py") and receipt["protocol"]==sha(HERE/"listening-protocol.md")
    allwaves={k:dict(np.load(verified(WORK/"listening"/(k+".npz"),r["records"]))) for k,r in receipt["sources"].items()}
    mod=importlib.util.spec_from_file_location("fold_held_targets",HALF/"evaluate.py")
    test=importlib.util.module_from_spec(mod)
    mod.loader.exec_module(test)
    targets={k:x.ravel() for k,x in test.fma_cases()}
    for name in ("duet","solo"):
        _,_,_,stock,origin,_=test.studio_master(name)
        # Duet stock time was sealed for the 6-second crop at native word
        # 2597253360; our 40-second performance crop starts 2000 words earlier.
        if name=="duet":
            origin+=(receipt["sources"][name]["first_native_word"]-2597253360)*640
        nwords=2000 if name=="duet" else 5500
        targets[name]=stock[origin:origin+nwords*640]
        assert len(targets[name])==nwords*640
    artists=[]
    per_source={}
    labels=("baseline","received","rotated")
    totals=np.zeros(3)
    count=0
    for name,observed in allwaves.items():
        target=targets[name]
        ix=observed["indices"]
        valid=ix[np.array([np.mean(target[i*N:(i+1)*N].astype(float)**2)>(32768*.001)**2 for i in ix],bool)]
        if not len(valid):
            per_source[name]=dict(eligible=len(ix),active=0)
            continue
        r=rows(np.array([target[t*N-320:t*N+960] for t in valid]))
        sel=np.searchsorted(ix,valid)
        square=np.array([(rows(observed[label][sel])-r)**2 for label in labels])
        errors=np.sqrt(square.mean((1,2)))
        by_word=np.sqrt(square.mean(2))
        per_source[name]=dict(eligible=len(ix),active=len(valid),indices=valid.tolist(),
            rms_log_distance_db=dict(zip(labels,errors.tolist())),word_gain_vs_baseline=(by_word[0]-by_word[1]).tolist(),
            word_gain_vs_rotation=(by_word[2]-by_word[1]).tolist())
        if name.startswith("fma-"):
            artists.append(errors[1]<min(errors[0],errors[2]))
            totals+=square.sum((1,2))
            count+=r.size
    pooled=np.sqrt(totals/count)
    gates=dict(four_held_artists=int(sum(artists))>=4,pooled_held_delta=bool(pooled[0]-pooled[1]>=.10),
               both_radio=all((x:=per_source[k]).get("active",0)>0 and
               x["rms_log_distance_db"]["received"]<min(x["rms_log_distance_db"][a] for a in ("baseline","rotated"))
               for k in ("duet","solo")))
    save(HERE/"listening.json",dict(protocol=receipt["protocol"],forecasts=sha(HERE/"listening-seal.json"),
         scorer=sha(Path(__file__)),prior_references=sha(HALF/"evaluate.py"),per_source=per_source,held_artists_with_data=len(artists),
         held_artists_beating_both=int(sum(artists)),held_pooled_rms_db=dict(zip(labels,pooled.tolist())),
         gates=gates,qualified=all(gates.values())))
if __name__=="__main__":
    main()
