"""Select at most two 64-second source windows using witnessed DRM packet times."""
import json
from pathlib import Path

import numpy as np


def choose(transport, duration):
    with np.load(transport/"direct-slots.npz",allow_pickle=False) as z:
        rows,slots=np.nonzero(np.count_nonzero(z["direct_octet_mask"],axis=2)==22)
        native=z["ticks"].astype("i8")[rows]*20+slots
    if not len(native):
        return dict(selected=[],origin_source_seconds_bounds=None,missing_words=0)
    start=int(native[0])
    witnesses=json.loads((transport/"provenance.json").read_bytes())
    extents={}
    for coordinate,origins in witnesses.items():
        counter,phase,_=map(int,coordinate.split(","))
        tick=3*counter+phase
        for name,_ in origins:
            if name in extents:
                first,last=extents[name]
                extents[name]=(min(first,tick),max(last,tick))
            else:
                extents[name]=(tick,tick)
    lower,upper=-np.inf,np.inf
    for name,(first,last) in extents.items():
        rec=json.loads((Path(name).parent/"manifest.json").read_bytes())
        seconds=rec["start_seconds"]
        lower=max(lower,seconds-.02*(20*first-start)-.4)
        upper=min(upper,seconds+rec["duration_seconds"]-.02*(20*last-start)+.4)
    if not np.isfinite([lower,upper]).all() or upper<lower:
        return dict(selected=[],origin_source_seconds_bounds=None,missing_words=None)
    gaps=np.setdiff1d(np.arange(start,native[-1]+1),native)
    delta=.02*(gaps-start)
    pending=np.ones(len(delta),bool)
    selected=[]
    for _ in range(2):
        largest=0
        best=None
        for t in range(0,int(duration)-63,4):
            included=pending&(delta+lower>=t+6)&(delta+upper<t+58)
            count=int(included.sum())
            if count>largest:
                largest=count;best=(t,included)
        if largest<75:
            break
        t,included=best
        pending[included]=False
        selected.append(dict(start=t,covered_missing=largest))
    return dict(selected=selected,origin_source_seconds_bounds=[lower,upper],missing_words=len(gaps))
