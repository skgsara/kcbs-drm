"""Freeze all waveform interventions from direct projections, then score stock reference PCM."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt
from pystoi import stoi

from onset import HERE,HOP,PROTOCOL,RATE,ROOT,SPAN,render
from sources import load_estimate,load_reference

A1=("librivox-ko-hyun-01","librivox-en-spc160-duringmusic","librivox-en-spc160-withaflower",
    "librivox-en-spc160-anticipation")
SEOUL=("s02","s11","s27","s36")
NAMES=A1+SEOUL


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def array_hash(x):
    return sha256(x.astype("<i2",copy=False).tobytes()).hexdigest()


def save(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write("\n")


def freeze(out):
    if digest(HERE/"protocol.md")!=PROTOCOL:
        raise ValueError("different registration")
    out.mkdir(parents=True,exist_ok=False)
    records={}
    for name in NAMES:
        words,bands,baseline,meta=load_estimate(name)
        rows,waves,audit=render(words,bands,baseline)
        waves["baseline"]=baseline
        if not np.array_equal(rows,np.flatnonzero((words[:,0]&0xfe)==0x62)):
            raise ValueError("incomplete direct transition observations")
        roi=np.zeros(len(words)*HOP,bool)
        for row in rows:
            roi[row*HOP:row*HOP+SPAN]=True
        for est in waves.values():
            if not np.array_equal(est[~roi],baseline[~roi]):
                raise ValueError("baseline changed outside observed frame insertions")
        path=out/(name+".npz")
        np.savez_compressed(path,rows=rows,**waves)
        records[name]=dict(source=meta,n=len(words),onsets=len(rows),eligible_samples=int(roi.sum()),
                           file_sha256=digest(path),wave_sha256={k:array_hash(v) for k,v in waves.items()},**audit)
    save(out/"manifest.json",dict(protocol_sha256=PROTOCOL,renderer_sha256=digest(HERE/"onset.py"),
                                  production_onset_sha256=digest(ROOT/"scripts/kcbs_glottal_waveform.py"),
                                  loader_sha256=digest(HERE/"sources.py"),sources=records))


def local(wave,ref,span,seed):
    filt=butter(4,(200,4000),fs=RATE,btype="bandpass",output="sos")
    x=sosfiltfilt(filt,wave.astype(float))[span]
    y=sosfiltfilt(filt,ref.astype(float))[span]
    xx=(x*x).sum(axis=1)
    yy=(y*y).sum(axis=1)
    error=10*np.log10((np.square(x-y).sum(axis=1)+1)/(yy+1))
    corr=(x*y).sum(axis=1)/np.maximum(1e-20,np.sqrt(xx*yy))
    np.random.seed(seed)
    intelligibility=float(stoi(ref.astype(float),wave.astype(float),RATE,extended=True))
    return dict(median_normalized_error_db=float(np.median(error)),median_cosine=float(np.median(corr)),
                whole_estoi=intelligibility, rail_samples=int((np.abs(wave.astype(int))>=32767).sum()))


def score(frozen,out):
    m=json.loads((frozen/"manifest.json").read_bytes())
    if m["protocol_sha256"]!=PROTOCOL or digest(HERE/"protocol.md")!=PROTOCOL:
        raise ValueError("protocol mismatch")
    results={}
    for ordinal,name in enumerate(NAMES):
        path=frozen/(name+".npz")
        info=m["sources"][name]
        if digest(path)!=info["file_sha256"]:
            raise ValueError("frozen waveform changed")
        ref=load_reference(name)
        with np.load(path,allow_pickle=False) as z:
            span=z["rows"][:,None]*HOP+np.arange(SPAN)
            arms={}
            if ref.dtype!=np.int16 or ref.shape!=z["baseline"].shape:
                raise ValueError("unexpected reference shape/rate")
            for arm in ("baseline","ordered","shuffled"):
                wave=z[arm]
                if array_hash(wave)!=info["wave_sha256"][arm]:
                    raise ValueError("unexpected waveform hash")
                arms[arm]=local(wave,ref,span,20261206+ordinal)
        results[name]=dict(n=info["n"],onsets=info["onsets"],stock_pcm_sha256=array_hash(ref),arms=arms)
    summaries={}
    for cohort,members in (("A1",A1),("Seoul",SEOUL)):
        summary={}
        estoi=[]
        for control in ("baseline","shuffled"):
            gains=[]
            for name in members:
                arms=results[name]["arms"]
                gains.append(arms[control]["median_normalized_error_db"]-arms["ordered"]["median_normalized_error_db"])
                if control=="baseline":
                    estoi.append(arms["ordered"]["whole_estoi"]-arms["baseline"]["whole_estoi"])
            summary[control]=dict(sources_improved=int(np.sum(np.array(gains)>0)),median_error_gain_db=float(np.median(gains)))
        summary["median_estoi_change"]=float(np.median(estoi))
        summary["passed"]=bool(summary["median_estoi_change"]>=-.002 and all(summary[c]["sources_improved"]>=3
                                  and summary[c]["median_error_gain_db"]>=.20 for c in ("baseline","shuffled")))
        summaries[cohort]=summary
    save(out,dict(protocol_sha256=PROTOCOL,manifest_sha256=digest(frozen/"manifest.json"),scorer_sha256=digest(Path(__file__)),
                  sources=results,cohorts=summaries,passed=all(row["passed"] for row in summaries.values())))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    f=sub.add_parser("freeze");f.add_argument("out",type=Path)
    s=sub.add_parser("score");s.add_argument("frozen",type=Path);s.add_argument("out",type=Path)
    args=p.parse_args()
    if args.action=="freeze":
        freeze(args.out)
    else:
        score(args.frozen,args.out)
