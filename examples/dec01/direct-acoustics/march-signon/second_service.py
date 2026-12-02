"""Check a previously measured KCBS-2 daily repetition against a frozen March receiver."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import resample_poly

from analysis import BASE, HERE, ROOT, WORK, Scorer, digest, features, read, reference, save
from transfer import stock_control

sys.path.insert(0,str(ROOT/"examples/receiver-control/repeated-programme"))
import archive_audio

PROTOCOL = "c2723670708dd15b5e24fe0f946eeebfa9b86b6794797c60ca0748d6607bd709"
LENGTH = 500
OFFSETS = (0, -500, -2000)
CLOCKS = (100, 90, 60)


def pcm_source(day, fetch):
    path, origin = archive_audio.get_source(day, WORK/"references", fetch)
    start = {"19": 2559, "20": 2548}[day]
    _, checked = archive_audio.decode(path, start, 300)
    # Re-open at original bandwidth. The prior parser checked the entire required
    # packet-byte extent, including decoder history and padding on either side.
    audio = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror","-ss",str(start),
                                     "-i",str(path),"-t","300","-ac","1","-ar","32000",
                                     "-f","s16le","-"])
    if len(audio)!=300*32000*2:
        raise ValueError("incomplete original audio control")
    return np.frombuffer(audio,"<i2"), dict(clock05_file_s=start, source=origin, verified=checked,
                                           native32_sha256=sha256(audio).hexdigest())


def template_features(pcm):
    return features(resample_poly(pcm.astype(float)/32768,2,5))[0]


def joint(scores):
    result=np.full((len(scores[0]),3),-np.inf)
    for i,offset in enumerate(OFFSETS):
        result[-offset:,i]=scores[i][:len(result)+offset]
    return np.min(result,axis=1)


def outcome(scorer, templates, radio):
    values=np.array([scorer.apply(t) for t in templates])
    expected=round((100-9.317375)*50)
    start=220*50 if radio else 0
    domain=np.arange(values.shape[1])>=start
    eligible=np.isfinite(joint(np.where(domain,values,-np.inf)))
    if not np.any(eligible):
        raise ValueError("no common-clock comparison")
    original=joint(values)
    # The largest eligible anchor chooses the clock without access to the other
    # two correlation values; their support alone controls possible offsets.
    # Choose among all starts after 220s, including early starts with missing
    # held-out support. A high anchor cannot be replaced by the next best clock.
    first=int(np.argmax(np.where(domain,values[0],-np.inf)))
    at=first if radio else expected
    q99=[]
    for score in values:
        q99.append(float(np.quantile(score[domain&np.isfinite(score)],.99)))
    strips=[]
    for i,offset in enumerate(OFFSETS):
        k=at+offset
        val=values[i,k] if 0<=k<len(domain) and domain[k] else -np.inf
        strips.append(dict(nov19_seconds=CLOCKS[i],source_seconds=k/50,
                           r=float(val) if np.isfinite(val) else None,own_q99=q99[i],
                           valid_words=int(scorer.count[k]) if 0<=k<len(domain) else 0,
                           above_own_q99=bool(val>q99[i])))
    j=original[at] if eligible[at] else -np.inf
    best=int(np.argmax(np.where(eligible,original,-np.inf)))
    q=float(np.quantile(original[eligible],.99))
    same=dict(eligible_anchors=int(eligible.sum()),selected_anchor_seconds=at/50,
              global_anchor_seconds=first/50,global_anchor_r=float(values[0,first]),
              common_clock_strips=strips,maximum_joint_seconds=best/50,
              maximum_joint_r=float(original[best]),joint_at_anchor=float(j) if np.isfinite(j) else None,
              joint_q99=q,joint_above_q99=bool(j>q))
    if not radio:
        same["global_anchor_error_from_positive_seconds"]=abs(first/50-(100-9.317375))
        same["known_anchor_within_1_second"]=bool(same["global_anchor_error_from_positive_seconds"]<=1)
        return same
    earlier={}
    better=[]
    for i,score in enumerate(values):
        maxima=[]
        for lo,hi in ((20,80),(100,220)):
            chunk=score[lo*50:hi*50-LENGTH+1]
            maxima.append(float(np.max(chunk)) if np.isfinite(chunk).any() else None)
        earlier[str(CLOCKS[i])]=maxima
        better.append(bool(strips[i]["r"] is not None and all(x is not None and strips[i]["r"]>x for x in maxima)))
    rng=np.random.default_rng(20260319)
    null=[]
    for _ in range(199):
        wrong=[]
        for t in templates:
            blocks=t.reshape(-1,25,t.shape[1])
            s=scorer.apply(blocks[rng.permutation(len(blocks))].reshape(t.shape))
            wrong.append(np.where(domain,s,-np.inf))
        null.append(float(np.max(joint(wrong))))
    same.update(wrong_time_maxima=earlier,each_beats_both_earlier_maxima=better,
                max_null_q99=float(np.quantile(null,.99)),max_null_max=float(np.max(null)),
                max_null_exceedances=int(np.sum(np.asarray(null)>=j)),permutations=len(null),
                joint_above_max_null_q99=bool(j>np.quantile(null,.99)))
    return same


def main(fetch, reuse_control):
    if digest(HERE/"second-service.md")!=PROTOCOL:
        raise ValueError("changed registered protocol")
    frozen=read(WORK/"frozen.json")
    if digest(WORK/"frozen.npz")!=frozen["frozen_sha256"]:
        raise ValueError("radio has changed")
    inputs={}
    a, inputs["19"]=pcm_source("19",fetch)
    b, inputs["20"]=pcm_source("20",fetch)
    h=template_features(a)
    parts=[h[k*50:k*50+LENGTH] for k in CLOCKS]
    raw=template_features(b)
    pad=np.ones(len(raw),bool)
    pad[[0,-1]]=False
    positives={"original":outcome(Scorer(raw,pad,LENGTH),parts,False)}
    dest=WORK/"second-positive"
    if reuse_control:
        record=read(HERE/"second-controls.json")
        if record["protocol_sha256"]!=PROTOCOL or record["registrations"]!=json.loads(json.dumps(inputs)):
            raise ValueError("previous validation sources differ")
        control=record["receiver_transfer"]
        for path,key in (("source.pcm","source_pcm_sha256"),("encoded.192","stock_sha256"),("projected.npz","projection_sha256")):
            if digest(dest/path)!=control[key]:
                raise ValueError("invalid retained calibration file "+path)
    else:
        control=stock_control(b,dest)
    out=WORK/control["file"]
    if digest(out)!=control["renderer_music_sha256"]:
        raise ValueError("stale stock control")
    xx, vv=features(reference(out))
    positives["stock-and-receiver"]=outcome(Scorer(xx,vv,LENGTH),parts,False)
    ctrl=dict(protocol_sha256=PROTOCOL,registrations=inputs,receiver_transfer=control,results=positives)
    save(HERE/"second-controls.json",ctrl)
    with np.load(WORK/"frozen.npz",allow_pickle=False) as z:
        if int(z["native_origin"])!=BASE:
            raise ValueError("changed radio origin")
        radio=outcome(Scorer(z["features"],z["valid"],LENGTH),parts,True)
    gates=dict(calibration=all(c["joint_above_q99"] and c["known_anchor_within_1_second"] for c in positives.values()),
               all_timed_strips=all(k["above_own_q99"] for k in radio["common_clock_strips"]),
               earlier=all(radio["each_beats_both_earlier_maxima"]),
               natural_order_max_null=radio["joint_above_max_null_q99"])
    save(HERE/"second-result.json",dict(protocol_sha256=PROTOCOL,features_sha256=frozen["frozen_sha256"],
                                         control_sha256=digest(HERE/"second-controls.json"),
                                         march=radio,gates=gates,cross_date_pass=all(gates.values())))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="fetch missing public pinned AAC ranges")
    parser.add_argument("--reuse-control",action="store_true",help="verify and reuse the registered, completed stock control")
    args=parser.parse_args()
    main(args.fetch,args.reuse_control)
