"""Check conditional integer-harmonic compatibility against directly measured TCX lag ranges."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import measure as trial
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields

GRID = np.arange(1000,14001)/4
SPECIAL = (1000.,1081.163,1082.,1085.,1088.)
PROTOCOL = "563dcb218d28a11b367b7d87f5f849239ae29a93d0e981346080ec17b959c889"


def harmonic(compact, truth=None):
    words = np.zeros((len(compact),33),np.uint8)
    words[:,trial.VISIBLE] = compact
    intervals = Counter()
    for row in words:
        fields = tcx_ltp_pitch_fields(row,trial.VISIBLE)
        if fields:
            intervals[fields["short_lag_samples"]+fields["long_lag_samples"]] += 1
    n=sum(intervals.values())
    out=dict(observed_words=len(words),tcx_ltp_words=n,supported=n>=30,
             lag_intervals=[[list(k),v] for k,v in sorted(intervals.items())])
    if n<30:
        return out
    frequencies=np.r_[GRID,SPECIAL,truth if truth is not None else []]
    count=np.zeros(len(frequencies),int)
    for (lo1,hi1,lo2,hi2),weight in intervals.items():
        def possible(lo,hi):
            minimum=np.maximum(1,np.ceil((lo-.5)*frequencies/trial.CORE))
            return minimum <= np.floor((hi+.5)*frequencies/trial.CORE)
        count += weight*(possible(lo1,hi1)|possible(lo2,hi2))
    good=count*10>=9*n
    accepted=GRID[good[:len(GRID)]]
    runs=np.split(accepted,np.flatnonzero(np.diff(accepted)>.25)+1)
    out.update(grid_count=len(accepted),grid_ranges_hz=[[float(r[0]),float(r[-1])] for r in runs if len(r)],
               span_hz=float(np.ptp(accepted)) if len(accepted) else None,
               probe_fraction={str(f):int(c)/n for f,c in zip(SPECIAL,count[len(GRID):])})
    if truth is not None:
        out["true_hz_compatible"]=bool(good[-1])
    return out


def controls(encoder,tmp):
    rng=np.random.default_rng(trial.SEED)
    rows=[];nulls=[]
    for hz in trial.FREQUENCIES:
        for rate in (32000,44100,48000):
            phase=rng.uniform(-np.pi,np.pi)
            level=rng.uniform(-31,-10)
            signal=trial.signal(hz,rate,phase,level,rng)
            words=trial.encode(encoder,tmp,signal)
            rows.append(dict(hz=hz,source_rate=rate,**harmonic(words,hz)))
    for i in range(6):
        signal=np.zeros(96000,dtype="<i2") if i<3 else np.rint(rng.normal(0,1000,96000)).astype("<i2")
        nulls.append(harmonic(trial.encode(encoder,tmp,signal)))
    valid=[r for r in rows if r["supported"]]
    n=len(valid)
    true=sum(r["true_hz_compatible"] for r in valid)
    narrow=sum(r["span_hz"] is not None and r["span_hz"]<=2 for r in valid)
    return dict(encoder_sha256=trial.digest(encoder),tones=rows,background=nulls,supported=n,truth_in_set=true,
                at_most_2_hz=narrow,gate=n>=len(rows)/2 and true>=.9*n and narrow>=.9*n)


def radio(path):
    with np.load(path,allow_pickle=False) as z:
        coords=(z["ticks"][:,None]*20+np.arange(20)).ravel()-trial.ORIGIN
        mask=z["direct_octet_mask"][...,trial.VISIBLE].all(axis=-1).ravel()
        direct=z["direct_octets"][...,trial.VISIBLE].reshape(-1,22)[mask]
    coords=coords[mask]
    passages={}
    for a,b in ((20,80),(100,220)):
        rows=[dict(start_second=s,**harmonic(direct[(coords>=50*s)&(coords<50*(s+2))])) for s in range(a,b,2)]
        valid=[r for r in rows if r["supported"]]
        narrow=sum(r["span_hz"] is not None and r["span_hz"]<=2 for r in valid)
        excludes=sum(all(r["probe_fraction"][str(freq)]<.90 for freq in SPECIAL[1:]) for r in valid)
        passages[str(a)]=dict(rows=rows,supported=len(valid),at_most_2_hz=narrow,excludes_all_four_aliases=excludes)
    return dict(passages=passages,gate=passages["20"]["at_most_2_hz"]>=24 and passages["20"]["excludes_all_four_aliases"]>=24)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("receiver",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if trial.digest(trial.HERE/"lag-protocol.md")!=PROTOCOL:
        raise ValueError("lag protocol changed")
    receiver=json.loads((args.receiver/"report.json").read_bytes())
    projection=args.receiver/receiver["direct_slots"]["file"]
    cases={}
    with TemporaryDirectory() as work:
        for name,path in (("float","work/evs_gcc_independent/EVS_cod"),("fixed","work/dec02-spectrum/independent/fixed-src/EVS_cod")):
            cases[name]=controls(trial.ROOT/path,Path(work))
            print(name,"supported",cases[name]["supported"],"narrow",cases[name]["at_most_2_hz"],flush=True)
    air=radio(projection)
    result=dict(protocol_sha256=PROTOCOL,code_sha256=trial.digest(Path(__file__)),
                stimulus_code_sha256=trial.digest(trial.HERE/"measure.py"),projection_sha256=trial.digest(projection),
                synthetic=cases,radio=air,passed=all(v["gate"] for v in cases.values()) and air["gate"])
    with args.output.open("x") as f:
        f.write(json.dumps(result,indent=2,allow_nan=False)+"\n")
