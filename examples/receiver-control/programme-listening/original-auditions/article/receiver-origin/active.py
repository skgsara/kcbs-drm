"""Check how much of the original spectral clock survives removal of quiet frames."""
import json
from pathlib import Path
import numpy as np
from scipy.signal import oaconvolve

from evaluate import HERE, FIELD, ARTICLE, MASKS, DATES, FS, TILES, pcm, features, digest

REG = "356e50985dbb6e34fa17f22188c033e2cebe312858b921b36d891808e4d2a30e"
CLOCK = 109.17


def active(path):
    data = pcm(path,FS)
    logbands = features(data)["spectrum"]
    bands = logbands-logbands.mean(axis=0)
    diff = bands[:,2:]-bands[:,:-2]
    windows = np.lib.stride_tricks.sliding_window_view(data.astype(float)/32768,320)[::160]
    energy = np.mean(windows*windows,axis=1)>10**(-45/10)
    norms = np.linalg.norm(diff,axis=0)
    valid = energy[2:]&energy[:-2]&(norms>1e-12)
    out = np.zeros_like(bands)
    out[:,2:] = np.divide(diff,norms,out=np.zeros_like(diff),where=valid)
    return out, np.r_[0.,0.,valid.astype(float)]


def measure(article, target):
    reference, mask = target
    rows = []
    for second in TILES:
        i = round(50*second)
        query = article[0][:,i:i+200]
        shared = np.rint(oaconvolve(mask,article[1][i:i+200][::-1],mode="valid")).astype(int)
        fixed = int(np.floor((second+CLOCK)*50+.5000001))
        if fixed>=len(shared) or shared[fixed]<60:
            rows.append(dict(second=second,shared=int(shared[fixed]) if fixed<len(shared) else None))
            continue
        similarities = sum(oaconvolve(t,q[::-1],mode="valid") for t,q in zip(reference,query,strict=True))
        valid = shared>=60
        scores = np.divide(similarities,shared,out=np.zeros_like(similarities),where=valid)
        outside = valid&(abs(np.arange(len(scores))-fixed)>50)
        rival = int(np.argmax(np.where(outside,scores,-np.inf)))
        measured, wrong = float(scores[fixed]),float(scores[rival])
        rows.append(dict(second=second,shared=int(shared[fixed]),score=measured,wrong=wrong,wrong_offset=rival/50-second,
                         qualifies=measured>=.10 and measured-wrong>=.04))
    discovery = [r["second"] for r in rows[::2] if r.get("qualifies")]
    held = [r["second"] for r in rows[1::2] if r.get("qualifies")]
    return dict(qualified=len(discovery)>=2 and len(held)>=2 and max(discovery+held)-min(discovery+held)>=18,
                discovery=discovery,held=held,tiles=rows)


def main():
    assert digest(HERE/"active-protocol.md")==REG
    base=json.loads((HERE/"results.json").read_bytes())
    tracks={name:active(ARTICLE/name_pin[0]) for name,name_pin in MASKS.items()
            if digest(ARTICLE/name_pin[0])==name_pin[1]}
    assert set(tracks)==set(MASKS)
    result={}
    for source in DATES:
        for name in ("music","speech"):
            key=source+"/"+name
            path=FIELD/source/(name+"-001.wav")
            assert digest(path)==base["targets"][key]["file_sha256"]
            target=active(path)
            result[key]={track:measure(data,target) for track,data in tracks.items()}
    doc=dict(protocol=REG,blind_search=digest(HERE/"results.json"),code=digest(Path(__file__)),targets=result)
    (HERE/"active-results.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
