"""Choose bounded correction restarts using packet evidence on the native clock."""
import argparse
import json
from math import ceil
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run as study

REG="633983e9ea696bb5419700763e241835768ed8dd61c423eaab8bca2a2d8de65c"
BASE=study.WORK/"targeted"


def verify_file(p,pin):
    if study.sha(p)!=pin:
        raise ValueError(f"Unexpected registered input: {p}")
    return p


def paths_for(name):
    root=study.WORK/"delivered"/name/"radio"
    report=study.read(root/"report.json")
    rec=report["diversity"]["fade_recovery"]
    if rec["status"]!="combined":
        raise ValueError("Pilot-centered baseline missing")
    prep=study.WORK/"repeat"/name
    source=verify_file(Path(report["source"]),study.PINS[name][0])
    ch_source=prep/"centered.wav" if (prep/"centered.wav").exists() else source
    treated=verify_file(prep/"constant/treated.wav",rec["centered_iq_sha256"])
    return root,source,ch_source,treated


def select(name):
    root,src,channel,centered=paths_for(name)
    tr=root/"diversity/transport"
    with np.load(tr/"direct-slots.npz",allow_pickle=False) as z:
        ticks=z["ticks"].astype("i8")
        rows,slots=np.nonzero(z["direct_octet_mask"].sum(axis=2)==22)
        coords=20*ticks[rows]+slots
    missing=np.setdiff1d(np.arange(coords[0],coords[-1]+1),coords)
    origins=study.read(tr/"provenance.json")
    limits={}
    for key,observations in origins.items():
        counter,phase,_=map(int,key.split(","))
        tick=counter*3+phase
        for filename,_ in observations:
            if filename not in limits:
                limits[filename]=[tick,tick]
            interval=limits[filename]
            interval[0]=min(interval[0],tick)
            interval[1]=max(interval[1],tick)
    lo,hi=-np.inf,np.inf
    for filename,(first,last) in limits.items():
        manifest=study.read(Path(filename).parent/"manifest.json")
        a,b=manifest["start_seconds"],manifest["start_seconds"]+manifest["duration_seconds"]
        lo=max(lo,a-(20*first-int(coords[0]))*.02-.4)
        hi=min(hi,b-(20*last-int(coords[0]))*.02+.4)
    if not np.isfinite([lo,hi]).all() or hi<lo:
        raise ValueError("Inconsistent physical start bounds")
    length=sf.info(channel).duration
    if sf.info(centered).frames!=sf.info(channel).frames or sf.info(centered).samplerate!=sf.info(channel).samplerate:
        raise ValueError("Corrected and baseline clocks differ")
    rel=(missing-coords[0])*.02
    chosen=[]
    for _ in range(2):
        candidates=[]
        for a in range(0,max(0,int(length)-64)+1,4):
            use=(rel+lo>=a+6)&(rel+hi<a+58)
            candidates.append((int(use.sum()),-a,use))
        if not candidates:
            break
        count,negstart,used=max(candidates,key=lambda v:v[:2])
        if count<75:
            break
        chosen.append(dict(start=-negstart,covered_missing=count))
        rel=rel[~used]
    return dict(source_sha=study.sha(src),channel_sha=study.sha(channel),centered_sha=study.sha(centered),
        transport_sha=study.sha(tr/"direct-slots.npz"),native_origin=int(coords[0]),origin_source_seconds_bounds=[lo,hi],
        extent_words=int(coords[-1]-coords[0]+1),missing_words=len(missing),selected=chosen)


def plan():
    BASE.mkdir(parents=True,exist_ok=False)
    record={name:select(name) for name in study.PINS}
    study.save(BASE/"selection.json",dict(protocol=REG,sources=record,selector=study.sha(Path(__file__))))
    print(record,flush=True)


def demod(name):
    seal=study.read(BASE/"selection.json")
    row=seal["sources"][name]
    if select(name)!=row or seal["protocol"]!=REG:
        raise ValueError("Source or selection changed before the test")
    root,src,channel,centered=paths_for(name)
    tr=root/"diversity/transport"
    metadata=study.read(root/"report.json")["diversity"]
    passes=metadata["passes"]+metadata["reacquisition_windows"]+metadata["fade_recovery"]["passes"]
    originals=[study.confirmed(root/p["directory"]) for p in passes if p["native_rows"] and p.get("identity_accepted",True)]
    cache={}
    original=study.checked_snapshot(tr,cache)
    folder=BASE/name;folder.mkdir()
    result=dict(source=row["source_sha"],baseline=study.stats(tr,original),arms={})
    extra={}
    for mode,signal in [("raw",channel),("centered",centered)]:
        dest=folder/mode;dest.mkdir()
        traces=[];accepted=[]
        for position in row["selected"]:
            start=position["start"]
            window=dest/f"start-{start}"
            window.mkdir()
            _,report=study.native_pass(signal,window,study.ROOT/"work/dream-clear-control/dream","wiener",1,window_start=start)
            identified=study.kcbs_identity(report["services"])
            if identified and report["native_rows"]:
                accepted.append(study.confirmed(window))
            traces.append(dict(start=start,service_identified=identified,msc=study.sha(window/"rf/msc.bin") if (window/"rf/msc.bin").exists() else None,
                       fac=study.sha(window/"rf/signalling.bits") if (window/"rf/signalling.bits").exists() else None))
        outcome=study.new_snapshot(dest/"combined",originals+accepted,original,cache)
        extra[mode]=accepted
        result["arms"][mode]=dict(traces=traces,counts=outcome)
        study.save(folder/"results.json",result)
    result["arms"]["both"]=study.new_snapshot(folder/"all",originals+extra["raw"]+extra["centered"],original,cache)
    for mode,paths in extra.items():
        source=channel if mode=="raw" else centered
        if not result["arms"][mode]["counts"]["retention"]["gains"]["units"]:
            continue
        for path in paths:
            previous=path.parents[1]
            start=int(previous.name.split("-")[1])
            replay=folder/(mode+f"-repeat-{start}");replay.mkdir()
            _,report=study.native_pass(source,replay,study.ROOT/"work/dream-clear-control/dream","wiener",1,window_start=start)
            if not study.kcbs_identity(report["services"]):
                raise ValueError("Cannot repeat accepted service")
            for f in ("rf/msc.bin","rf/signalling.bits"):
                if study.sha(replay/f)!=study.sha(previous/f):
                    raise ValueError("Native deterministic repeat differs")
    study.save(folder/"results.json",result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=["select",*study.PINS])
    args=parser.parse_args()
    verify_file(HERE/"protocol.md",REG)
    if args.step=="select":
        plan()
    else:
        demod(args.step)
