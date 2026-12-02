"""Verify whether the two new 3205 kHz packets corroborate or extend the independent restarts."""
from pathlib import Path

import numpy as np

from replay import DEST, HERE, WORK, checked_snapshot, confirmed, new_snapshot, read, save, sha, stats


def packets(folder):
    with np.load(folder/"packets.npz") as z:
        ticks,good,body=z["ticks"],z["packet_ok"],z["packets"]
    return {(int(ticks[i]),int(j)):body[i,j].tobytes() for i,j in zip(*np.nonzero(good),strict=True)}


def main():
    root=DEST/"3205"
    choices={"prior":WORK/"delivered/3205/radio/diversity/transport",
             "restarts":WORK/"targeted/3205/all/transport","filtered":root/"combined/transport"}
    maps={k:packets(v) for k,v in choices.items()}
    changed={(k,p) for k,v in maps.items() for p in v.keys()&maps["prior"].keys() if v[p]!=maps["prior"][p]}
    if changed:
        raise ValueError("Disagreeing native packet data")
    both=maps["restarts"].keys() & maps["filtered"].keys()
    if any(maps["restarts"][p]!=maps["filtered"][p] for p in both):
        raise ValueError("Method-dependent packet values")
    wires = sorted({Path(r[0]) for kind in ("restarts","filtered") for rows in read(choices[kind]/"provenance.json").values() for r in rows})
    for path in wires:
        if confirmed(path.parent.parent)!=path:
            raise ValueError("Wire path lacks independent KCBS service identity")
    cache={}
    prior=checked_snapshot(choices["prior"],cache)
    union=new_snapshot(root/"all",wires,prior,cache)
    extras={k:sorted(p for p in m if p not in maps["prior"]) for k,m in maps.items() if k!="prior"}
    save(DEST/"union.json",dict(verification=sha(Path(__file__)),sources={k:sha(v/"packets.npz") for k,v in choices.items()},
        checked_shared_packets=len(both),same_shared_bytes=True,distinct_added_packets=extras,union=union))
    print(union["all_direct_words"],extras)


if __name__=="__main__":
    main()
