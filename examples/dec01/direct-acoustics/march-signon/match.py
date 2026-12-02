"""Apply the registered motif and wrong-source controls after native evidence is sealed."""
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.ndimage import maximum_filter1d
from analysis import ROOT,HERE,WORK,BASE,PROTO,CONTROL,Scorer,features,read,save,digest,reference

N=525
REGISTER="c91c6003ea4bff1d76e3a32cc89f06e1d0848f1cd9dea6894589a7c2516b77a2"


def excerpt(feature, seconds):
    begin=round(seconds*50)
    return feature[begin:begin+N]


def peaks(score,limit=3):
    working=score.copy()
    result=[]
    while len(result)<limit and np.isfinite(working).any():
        i=int(np.argmax(working))
        result.append(dict(start_word=i,seconds=i/50,r=float(working[i])))
        working[max(0,i-N):i+N+1]=-np.inf
    return result


def quantile(values,q):
    values=np.asarray(values)
    return float(np.quantile(values[np.isfinite(values)],q))


def window_top(scores,lo,hi):
    left=max(0,round(lo*50)); right=min(len(scores),round(hi*50)+1)
    if right<=left or not np.isfinite(scores[left:right]).any(): return None
    idx=left+int(np.argmax(scores[left:right]))
    return dict(relative_seconds=idx/50,r=float(scores[idx]))


def confirm(scores):
    # At i, hold the repetition's clock at i+14.60 within a 0.60 s bound.
    repeated=maximum_filter1d(scores,size=61,mode="constant",cval=-np.inf)
    coupled=np.full_like(scores,-np.inf)
    coupled[:-730]=np.minimum(scores[:-730],repeated[730:])
    return coupled


def calibration(source, template,wrong_template,placements):
    x,valid=features(source)
    scorer=Scorer(x,valid,N)
    a=scorer.apply(template); b=scorer.apply(wrong_template)
    best=peaks(a,6)
    top_error=min(abs(best[0]["seconds"]-t) for t in placements)
    return dict(words=len(x), top=best, wrong_tune_best=peaks(b,1), top_distance_to_nearest_mark_seconds=top_error,
                positive_pass=bool(top_error<=.60), marks=[dict(mark=t,best=window_top(a,t-.6,t+.6)) for t in placements])


def main():
    frozen=read(WORK/"frozen.json")
    if digest(WORK/"frozen.npz")!=frozen["frozen_sha256"] or frozen["protocol_sha256"]!=PROTO or frozen["controls_sha256"]!=CONTROL:
        raise ValueError("changed closed inputs")
    if digest(HERE/"reference/templates.json")!=REGISTER: raise ValueError("source-only interval registration changed")
    registry=read(HERE/"reference/templates.json")
    if digest(HERE/"reference/working-controls.json")!="f06e03e3c265ffb8056a904813713898c753bddc64aa1184b88c9e1766da81ec":
        raise ValueError("changed negative control registry")
    other=read(HERE/"reference/working-controls.json")
    paths={}
    for k in ("williams","reiff","fahey-6140","fahey-3205"):
        item=registry["sources"][k];p=WORK/"references"/item["file"]
        if digest(p)!=item["sha256"]:raise ValueError("changed archive "+k)
        paths[k]=p
    for k,name in (("wrong","pyongyang-fm-fahey.mp3"),("same-tune","vok-sraa.mp3")):
        p=WORK/"references"/name
        if digest(p)!=other["records"][p.stem]["sha256"]:raise ValueError("source control hash not registered "+name)
        paths[k]=p
    primary=excerpt(features(reference(paths["williams"]))[0],1.)
    wrong=excerpt(features(reference(paths["wrong"]))[0],491.65)
    refpos=[57.4,72.05,89.,103.1,120.45]
    results={}
    for name,times in (("reiff",refpos),("same-tune",[5.55,21.7,36.25]),
                       ("fahey-3205",[item["seconds"] for item in registry["sources"]["fahey-3205"]["strongest_separated_positions_seconds"][:2]]),
                       ("fahey-6140",[1.45,18.90])):
        results[name]=calibration(reference(paths[name]),primary,wrong,times)
    positive=read(WORK/"positive.json");p=WORK/positive["file"]
    if digest(p)!=positive["renderer_music_sha256"]:raise ValueError("changed transferred source")
    results["stock-and-receiver"]=calibration(reference(p),primary,wrong,refpos)
    results["stock-and-receiver"]["provenance"]=positive
    save(HERE/"controls.json",results)
    with np.load(WORK/"frozen.npz",allow_pickle=False) as z:
        x,v,orig=z["features"],z["valid"],int(z["native_origin"])
    if orig!=BASE:raise ValueError("this registration's native array base changed")
    scorer=Scorer(x,v,N)
    scores=scorer.apply(primary); other_scores=scorer.apply(wrong)
    start=220*50
    post=np.arange(len(scores))>=start
    target=np.where(post,scores,-np.inf)
    wrong_post=np.where(post,other_scores,-np.inf)
    winners=peaks(target,3)
    winner=winners[0]["start_word"]; repeat=window_top(target,winner/50+14.,winner/50+15.2)
    wrong_time={f"{a}-{b}":window_top(scores,a,b-N/50) for a,b in ((20,80),(100,220))}
    joint=confirm(target)[winner]
    rng=np.random.default_rng(20260316)
    parts=np.split(primary,np.arange(25,N,25))
    null=[]
    for j in range(199):
        shuffled=np.concatenate([parts[k] for k in rng.permutation(len(parts))])
        s=np.where(post,scorer.apply(shuffled),-np.inf)
        null.append((np.max(s),np.max(confirm(s))))
    null=np.array(null)
    q99=np.quantile(null,.99,axis=0)
    wrong99=quantile(wrong_post,.99)
    gates=dict(known_historical=results["reiff"]["positive_pass"],known_receiver_transfer=results["stock-and-receiver"]["positive_pass"],
               first_above_max_null=bool(target[winner]>q99[0]),first_above_wrong_tune_max=bool(target[winner]>np.max(wrong_post)),
               repeat_above_wrong_tune_q99=bool(repeat and repeat["r"]>wrong99),
               both_above_preprogramme=bool(repeat and min(repeat["r"],target[winner])>max(z["r"] for z in wrong_time.values() if z)),
               pair_above_joint_null=bool(joint>q99[1]))
    result=dict(protocol_sha256=PROTO,control_protocol_sha256=CONTROL,frozen_sha256=frozen["frozen_sha256"],
                historical_control_sha256=digest(HERE/"controls.json"),completed_controls=bool(gates["known_historical"] and gates["known_receiver_transfer"]),
                eligible_start_positions=int(np.isfinite(target).sum()),nominated=winners,first_valid_words=int(scorer.count[winner]),
                repeat=repeat,wrong_tune=peaks(wrong_post,3),wrong_tune_q99=wrong99,preprogramme=wrong_time,
                null_q99=q99.tolist(),null_max=null.max(axis=0).tolist(),anchor_and_repeat=float(joint),
                exceedance_count=[int((null[:,0]>=target[winner]).sum()),int((null[:,1]>=joint).sum())],
                permutations=199,gates=gates,named_march_motif=all(gates.values()))
    save(HERE/"match.json",result)


if __name__=="__main__":main()
