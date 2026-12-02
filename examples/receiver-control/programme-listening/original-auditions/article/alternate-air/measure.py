"""Test a single fixed alternate-hour air-check hypothesis using native fields."""
import json
from pathlib import Path
import subprocess
import sys
import hashlib

import numpy as np
from scipy import signal

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"native-clock"))
from measure import BASE, FIELD, extract, digest

PIN="2327b78143797535984eed41cd01d6110f843a3e61c329a52188824c24936cd2"
ARCHIVE=FIELD/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
CANDIDATE = 31376.54
PANELS = [(0,30),(30,60),(60,90),(90,109.16),(111.16,127.16),(127.16,143.16),
          (143.16,159.16),(159.16,169.16),(169.16,179.16),(179.16,187.16)]


def levels(path,start=None):
    cmd=["ffmpeg","-v","error"]
    if start is not None:
        cmd+=["-ss",format(start,".2f")]
    cmd+=["-i",str(path),"-map","0:a:0","-t","240","-ac","1","-ar","12000","-f","f64le","-"]
    buf=subprocess.check_output(cmd)
    wave=np.frombuffer(buf,"<f8")
    filt=signal.sosfiltfilt(signal.butter(5,(200,3000),btype="bandpass",fs=12000,output="sos"),wave)
    power=np.mean(filt[:len(filt)//240*240].reshape(-1,240)**2,axis=1)
    return 10*np.log10(np.maximum(power,1.e-22)),hashlib.sha256(buf).hexdigest()


def fit(e,c,r,lo,hi,lag):
    ids=np.arange(lo,hi)
    idx=ids[(ids+lag>=0)&(ids+lag<len(r))&(c[ids]>=0)]
    if len(idx)<2:
        return dict(n=len(idx),r=None)
    x=e[idx].copy()
    y=r[idx+lag].copy()
    for mode in np.unique(c[idx]):
        mask=c[idx]==mode
        x[mask]-=x[mask].mean()
        y[mask]-=y[mask].mean()
    norm=np.linalg.norm(x)*np.linalg.norm(y)
    return dict(n=len(idx),r=float(x@y/norm) if norm>0 else None)


def main():
    assert digest(HERE/"protocol.md")==PIN
    assert digest(ARCHIVE)=="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
    partial=BASE/"receiver.mp3"
    assert digest(partial)=="95c1bb39e60dfef082b43e578e30f340e561e4a2cd0ecee098b73b2db56523a9"
    e,c=extract()
    alt,alt_hash=levels(ARCHIVE,CANDIDATE-20)
    other,other_hash=levels(ARCHIVE,CANDIDATE+7*3600-20)
    rx,rx_hash=levels(partial)
    rows=[]
    for a,b in PANELS:
        lo,hi=round(50*a),round(50*b)
        mid=(lo+hi)//2
        ref=fit(e,c,alt,lo,hi,1000)
        halves=[fit(e,c,alt,x,y,1000) for x,y in [(lo,mid),(mid,hi)]]
        displaced={str(d):fit(e,c,alt,lo,hi,1000+d*50)["r"]
                   for d in (*range(-12,-1),*range(2,13))}
        repeat=fit(e,c,other,lo,hi,1000)
        known=fit(e,c,rx,lo,hi,-5458)
        eligible=ref["n"]>=100 and min(v["n"] for v in halves)>=30
        good=eligible and all(v is not None for v in displaced.values()) and repeat["r"] is not None
        threshold=float(np.quantile(list(displaced.values()),.99)) if good else None
        passed=(good and ref["r"]>=.25 and min(v["r"] for v in halves)>=.10
                and ref["r"]>=max(repeat["r"],threshold)+.05)
        rows.append(dict(start_s=a,end_s=b,score=ref,halves=halves,local_displacements=displaced,
                         local_q99=threshold,seven_hours_later=repeat,
                         article_partial_positive=known,eligible=eligible,passed=bool(passed)))
    pairs=[[x["start_s"],y["end_s"]] for x,y in zip(rows,rows[1:])
           if x["passed"] and y["passed"] and x["end_s"]==y["start_s"] and y["end_s"]<=169.16]
    out=dict(code=digest(Path(__file__)),protocol=PIN,archive=digest(ARCHIVE),
             archive_candidate_s=CANDIDATE,decoded_12khz_sha256=[alt_hash,other_hash,rx_hash],
             partial_receipt=digest(HERE.parent/"native-clock/results.json"),panels=rows,
             consecutive_undiscovered_matches=pairs)
    (HERE/"results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
