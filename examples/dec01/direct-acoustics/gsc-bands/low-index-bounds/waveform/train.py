"""Select the transfer exclusively on held-out development speakers."""
import json
import sys

import numpy as np
from model import HERE, ROOT, FIELD, PROSODY, LAB, ARMS, aggregate, err, fit, geometry, levels, pcm, predict, render, render_arms, schedules, sha, truth

STUDIO=PROSODY/"envelope-diagnostic/estimator/studio.json"


def read(path):
    return json.loads(path.read_text())


def save(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")


def checked(path,pin):
    if sha(path)!=pin:
        raise ValueError("File hash differs: "+str(path))
    return path


def dataset():
    records=read(STUDIO)["sources"]
    speakers={}
    for name,spec in records.items():
        inp=lambda key:checked(ROOT/spec[key]["path"],spec[key]["sha256"])
        base=pcm(inp("carrier"))
        d=geometry(inp("direct"),spec["first"],base)
        manifest=read(inp("source_manifest"))
        full=checked(FIELD/"speaker-diversity/holdouts"/name/"speech.192",manifest["files"]["speech.192"])
        exc,target=truth(d,full,base,pcm(inp("stock")))
        speakers[name]=dict(**d,exc=exc,target=target,base=base)
    return speakers


def test(src, params, tau, strength, all_arms=True):
    est,correct,raw,lim=predict(src,params,tau)
    sched=schedules(src,correct,strength)
    scores={}
    rendered,level_error=render_arms(src["base"],src,sched)
    for arm,(wave,clipped) in rendered.items():
        if not all_arms and arm!="received":
            continue
        scores[arm]=dict(pcm_rmse_db=err(levels(wave),src["target"]),limited_words=clipped,
                         excitation_rmse_db=err(est[arm],src["exc"]) if arm in est else None)
    actual=aggregate(raw)
    scores["baseline"]=dict(pcm_rmse_db=err(src["db"],src["target"]),excitation_rmse_db=err(raw,src["exc"]))
    return dict(eligible=len(actual), level_match_error=level_error, raw_proxy_outside_joint=int(((actual<lim[:,0])|(actual>lim[:,1])).sum()),arms=scores)


def main():
    LAB.mkdir(parents=True,exist_ok=True)
    speakers=dataset()
    held={n:fit([v for k,v in speakers.items() if n!=k]) for n in speakers}
    configurations=[]
    for tau in (1.5,3,6):
        row_cache={n:predict(s,held[n],tau)[1]["received"] for n,s in speakers.items()}
        for strength in (.25,.5,1):
            errors={}
            for n,s in speakers.items():
                result,_=render(s["base"],s["row"],row_cache[n]*strength)
                errors[n]=err(levels(result),s["target"])
            configurations.append(dict(tau=tau,strength=strength,median=float(np.median(list(errors.values()))),per_source=errors))
    best=min(configurations,key=lambda r:(r["median"],r["strength"],r["tau"]))
    results={k:test(s,held[k],best["tau"],best["strength"]) for k,s in speakers.items()}
    final=fit(list(speakers.values()))
    arrays={part+"_"+k:v for part,line in final.items() for k,v in line.items()}
    np.savez(HERE/"weights.npz",**arrays)
    save(HERE/"development.json", dict(protocol_sha256=sha(HERE/"protocol.md"),model_sha256=sha(HERE/"model.py"),
         trainer_sha256=sha(HERE/"train.py"),studio_sha256=sha(STUDIO),weights_sha256=sha(HERE/"weights.npz"),
         chosen=dict(tau=best["tau"],strength=best["strength"]), grid=configurations,source_excluded=results))
    print(best["tau"],best["strength"],{k:r["eligible"] for k,r in results.items()})


if __name__=="__main__":
    main()
