import json
from pathlib import Path
import numpy as np

from register import HERE, HOP, RATE, find_features, levels, sha, source

def main():
    stream,_=source("stream")
    receiver,_=source("receiver")
    rows,curves=find_features(levels(receiver),levels(stream),len(receiver)/RATE)
    offsets=np.arange(-250,251)*HOP/RATE
    grid={}
    for name,lo,hi in (("before",0,24),("after",28,80)):
        record={}
        for label,pick in (("discovery",True),("held",False)):
            chosen=[(r,c) for r,c in zip(rows,curves,strict=True) if lo<=r["receiver_s"]<hi
                    and r["discovery"]==pick and 5<=r["receiver_s"] and r["receiver_s"]+4+5<=len(stream)/RATE]
            curves_at=np.array([c[np.rint((r["receiver_s"]+offsets)*RATE/HOP).astype(int)] for r,c in chosen])
            aggregate=np.median(curves_at,axis=0)
            j=int(np.argmax(aggregate))
            if label=="discovery": target=j
            wrong=abs(offsets-offsets[target])>=1
            b=int(np.argmax(np.where(wrong,aggregate,-np.inf)))
            agrees=abs(offsets[j]-offsets[target])<=.1600001
            ok=len(chosen)>=2 and aggregate[target]>=.2 and aggregate[target]-aggregate[b]>=.08 and agrees
            record[label]=dict(tile_starts=[r["receiver_s"] for r,_ in chosen],best_s=float(offsets[j]),
                       peak=float(aggregate[j]),target_s=float(offsets[target]),target=float(aggregate[target]),
                       target_per_tile=curves_at[:,target].tolist(),rival_s=float(offsets[b]),rival=float(aggregate[b]),
                       margin=float(aggregate[target]-aggregate[b]),near_article=float(aggregate[238]),
                       zero=float(aggregate[250]),passed=bool(ok))
        grid[name]=record
    result=dict(protocol=sha((HERE/"pooled-protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                source_receipt=sha((HERE/"results.json").read_bytes()),phases=grid)
    print(json.dumps(grid))
    (HERE/"pooled.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
