"""Compare transmitted upper-band levels and exact native pitches to the two fixed post-repeat clocks."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]
sys.path.insert(0,str(STUDY/"high-band"))
import measure as high
sys.path.insert(0,str(STUDY/"pitch"))
spec=spec_from_file_location("original_pitch_scoring",STUDY/"pitch/score.py")
pitch=module_from_spec(spec)
spec.loader.exec_module(pitch)
REG="8c980c4d8d67d5c79528953854ec7ffb8675b7735c9e7ceac68348f3293f3fac"
SHA="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
ORIGINS={"A":64551.35, "B":56563.75}
SHIFTS=(0,-20,-5,5,20)
REGIONS=((30,98.4),(98.4,196.8))
LEAD=21


def read(path):
    return json.loads(path.read_bytes())


def extract(source,origin):
    clip=subprocess.run(["ffmpeg","-v","error","-nostdin","-ss",f"{origin-LEAD:.3f}","-i",str(source),
             "-t","238.800","-map","0:a:0","-ar","48000","-ac","2","-f","s16le","pipe:1"],
             check=True,stdout=subprocess.PIPE).stdout
    left_right=np.frombuffer(clip,"<i2").reshape(-1,2)
    assert len(left_right)==round(238.8*48000)
    return left_right.mean(1,dtype=np.float32)/32768


def joint_null(rf,power_a,power_b,words,classes):
    levels=20*np.log10(np.maximum(rf,.5))
    x=high.ranks(levels-levels.mean(1,keepdims=True))
    targets=[]
    for power in (power_a,power_b):
        db=10*np.log10(np.maximum(power,1e-10))
        targets.append(high.ranks(db-db.mean(1,keepdims=True)))
    truth=np.array([(x*y).sum()/3 for y in targets])
    groups=[np.flatnonzero((words//500==b)&(classes==c)) for b in np.unique(words//500) for c in np.unique(classes)]
    perm=[]
    rng=np.random.default_rng(20261115)
    for _ in range(499):
        order=np.arange(len(x))
        for g in groups:
            if len(g)>1:
                order[g]=rng.permutation(g)
        perm.append([(x[order]*y).sum()/3 for y in targets])
    null=np.array(perm)
    tol=1e-12
    one=(1+(null>=truth-tol).sum(axis=0))/500
    maximum=(1+(null.max(axis=1)[:,None]>=truth-tol).sum(axis=0))/500
    contrast=abs(truth[0]-truth[1])
    paired=(1+(np.abs(null[:,0]-null[:,1])>=contrast-tol).sum())/500
    return dict(ordinary_p=one.tolist(),max_two_origins_p=maximum.tolist(),two_sided_difference_p=float(paired),
                absolute_A_B_difference=float(contrast),max_null_min_median_p95_max=np.percentile(null.max(axis=1),[0,50,95,100]).tolist())


def fd_bwe(data,powers):
    out={}
    for lo,hi in REGIONS:
        w=data["word"]
        take=(w>=round(lo*50))&(w<round(hi*50))
        word,rf,classes=w[take],data["levels"][take],data["classes"][take]
        if not len(word):
            out[f"{lo}-{hi}"]=dict(words=0,seconds=hi-lo,native_coverage=0,scores={},shuffles=None,
                gates={k:dict(passes=False,reason="no directly received FD-BWE vectors") for k in ORIGINS})
            continue
        scores={k:high.compare(rf,v[take],classes,word,False) for k,v in powers.items()}
        null=joint_null(rf,powers["A/0"][take],powers["B/0"][take],word,classes)
        gates={}
        for i,key in enumerate(ORIGINS):
            ordered=key+"/0"
            rival=max((name for name in scores if name!=ordered),key=lambda n:scores[n]["mean"])
            m=scores[ordered]["mean"]-scores[rival]["mean"]
            gates[key]=dict(strongest_alternate=rival,margin=m,
                      passes=bool(len(word)>=50 and scores[ordered]["mean"]>=.15 and m>=.05
                           and null["max_two_origins_p"][i]<=.01 and null["two_sided_difference_p"]<=.01))
        out[f"{lo}-{hi}"]=dict(words=len(word),seconds=hi-lo,native_coverage=len(word)/round((hi-lo)*50),
                             class_counts={str(c):int((classes==c).sum()) for c in np.unique(classes)},
                             scores=scores,shuffles=null,gates=gates)
    return out


def pitch_scores(hz,words,found,prior_passed):
    out={}
    for lo,hi in REGIONS:
        use=(words>=round(lo*50))&(words<round(hi*50))
        t=hz[use]
        if not len(t):
            out[f"{lo}-{hi}"]=dict(eligible=0,reason="no exact directly received pitch periods")
            continue
        all_words=np.ones(len(t),bool)
        result={}
        for version in ("raw","whitened"):
            scores={}
            for key in ORIGINS:
                for d in SHIFTS:
                    f=found[key][version][d][use]
                    scores[f"{key}/{d}"]=pitch.counts(f,t,all_words)[0]
                scores[key+"/rotated"]=pitch.counts(found[key][version][0][use],np.roll(t,len(t)//2),all_words)[0]
            gates={}
            for key in ORIGINS:
                main=key+"/0"
                s=scores[main]
                rival=max((n for n in scores if n!=main),key=lambda n:scores[n]["all_rate"])
                margin=s["all_rate"]-scores[rival]["all_rate"]
                gates[key]=dict(strongest_alternate=rival,all_rate_margin=margin,
                      passes=bool(prior_passed and s["measured"]>=75 and (s["measured_rate"] or 0)>=.25 and margin>=.05))
            result[version]=dict(scores=scores,gates=gates)
        out[f"{lo}-{hi}"]=result
    return out


def main():
    assert high.a.digest(HERE/"protocol.md")==REG
    ctrl,seal=high.source("s05")
    stock=high.a.ROOT/seal["studio_wave"]["path"]
    assert high.a.digest(stock)==seal["studio_wave"]["sha256"]
    x,fs=sf.read(stock)
    reference=high.energy(x,fs,ctrl["word"],0)
    check=high.compare(ctrl["levels"],reference,ctrl["classes"],ctrl["word"],True)
    original_check=read(STUDY/"high-band/control.json")
    if check!=original_check["positive"] or not original_check["passes"]:
        raise ValueError("Authored high-band positive control failed")
    native,highseal=high.source("original")
    info=read(STUDY/"pitch/queries.json")
    p=STUDY/"pitch/queries.npz"
    assert pitch.sha(p)==info["archive"] and info["sources"]["original"]["projection"]==highseal["projection"]
    with np.load(p) as z:
        words,hz=z["original_word"],z["original_hz"]
    prior=read(STUDY/"pitch/control.json")
    assert prior["code"]==pitch.sha(STUDY/"pitch/score.py")
    source=high.a.ARCHIVE/"kcbs2.2026-11-15.04_15_01.complete.m4a"
    assert high.a.digest(source)==SHA
    powers,found={},{}
    for name,absolute in ORIGINS.items():
        samples=extract(source,absolute)
        for d in SHIFTS:
            powers[f"{name}/{d}"]=high.energy(samples,48000,native["word"],LEAD+d)
        low=resample_poly(samples.astype(float),4,15)
        found[name]=pitch.references(low,LEAD,words/50+.0175,SHIFTS)
    high_result=fd_bwe(native,powers)
    pitch_result=pitch_scores(hz,words,found,prior["passes"])
    high.a.record(HERE/"results.json",dict(protocol=REG,code=high.a.digest(Path(__file__)),archive=SHA,
       candidate_origins=ORIGINS,rf_projection=highseal["projection"],levels_query=highseal["queries"]["original"]["sha256"],
       pitch_query=info["archive"],highband_positive=check,highband_positive_passed=True,
       pitch_control_sha256=pitch.sha(STUDY/"pitch/control.json"),pitch_control_passed=prior["passes"],
       high_band=high_result,pitch=pitch_result,continuous_high_band={k:all(r["gates"][k]["passes"] for r in high_result.values()) for k in ORIGINS}))


if __name__=="__main__":
    main()
