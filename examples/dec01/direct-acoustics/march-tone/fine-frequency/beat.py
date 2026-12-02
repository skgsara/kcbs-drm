"""Measure folded frame-clock lines using only ordered, fully observed direct bits."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import measure as trial

PROTOCOL = "e0b26082fb7d047bd4cfa2d1b00ddf92d1515ef84a927457bc1ae40bb2859316"


def line(words, coords):
    bits=np.unpackbits(words,axis=1)
    counts=bits.sum(axis=0)
    bits=bits[:,(counts>=5)&(counts<=len(words)-5)]
    row=dict(words=len(words),varying_bits=bits.shape[1],called=False)
    if len(words)<75 or bits.shape[1]<8:
        return row
    x=bits-bits.mean(axis=0)
    x/=np.linalg.norm(x,axis=0)
    def power(samples):
        grid=np.zeros((100,samples.shape[1]))
        grid[coords]=samples
        return np.mean(abs(np.fft.rfft(grid,axis=0)[1:])**2,axis=1)
    ordered=power(x)
    best=int(np.argmax(ordered))
    rng=np.random.default_rng(2026120244)
    null=max(power(x[rng.permutation(len(words))]).max() for _ in range(39))
    row.update(called=bool(ordered[best]>null),peak_hz=(best+1)*.5,
               peak_power=float(ordered[best]),max_randomized_peak_power=float(null))
    return row


def folded(hz):
    return abs(hz-50*round(hz/50))


def controls(encoder,tmp):
    rng=np.random.default_rng(trial.SEED)
    rows=[]
    for hz in trial.FREQUENCIES:
        for rate in (32000,44100,48000):
            phase=rng.uniform(-np.pi,np.pi)
            level=rng.uniform(-31,-10)
            pcm=trial.signal(hz,rate,phase,level,rng)
            found=line(trial.encode(encoder,tmp,pcm),np.arange(100))
            harmonics=[h for h in (1,2,3,4) if found["called"] and abs(found["peak_hz"]-folded(h*hz))<=.5]
            rows.append(dict(hz=hz,source_rate=rate,true_folded_hz=folded(hz),matching_harmonics=harmonics,**found))
    nulls=[]
    for i in range(6):
        x=np.zeros(96000,dtype="<i2") if i<3 else np.rint(rng.normal(0,1000,96000)).astype("<i2")
        nulls.append(line(trial.encode(encoder,tmp,x),np.arange(100)))
    valid=[r for r in rows if r["true_folded_hz"]>=1]
    exact=[r for r in rows if r["true_folded_hz"]==0]
    correct=sum(1 in r["matching_harmonics"] for r in valid)
    calls=sum(r["called"] for r in exact)
    false=sum(r["called"] for r in nulls)
    return dict(encoder_sha256=trial.digest(encoder),tones=rows,background=nulls,
                tested_nonzero=len(valid),correct_nonzero=correct,
                matched_any_harmonic=sum(bool(r["matching_harmonics"]) for r in valid),
                synchronous_trials=len(exact),synchronous_false=calls,background_false=false,
                passed=correct>=.75*len(valid) and calls<=.05*len(exact) and false==0)


def radio(projection):
    with np.load(projection,allow_pickle=False) as z:
        valid=z["direct_octet_mask"][...,trial.VISIBLE].all(axis=-1).ravel()
        coords=(20*z["ticks"][:,None]+np.arange(20)).ravel()[valid]-trial.ORIGIN
        words=z["direct_octets"][...,trial.VISIBLE].reshape(-1,22)[valid]
    passages={}
    for a,b in ((20,80),(100,220)):
        rows=[]
        for s in range(a,b,2):
            ix=(coords>=50*s)&(coords<50*(s+2))
            rows.append(dict(start_second=s,**line(words[ix],coords[ix]-50*s)))
        peaks=[r["peak_hz"] for r in rows if r["called"]]
        median=float(np.median(peaks)) if peaks else None
        passages[str(a)]=dict(windows=rows,accepted=len(peaks),median_peak_hz=median,
                              within_half_hz=sum(abs(v-median)<=.5 for v in peaks))
    return dict(passages=passages,passed=passages["20"]["within_half_hz"]>=24 and passages["100"]["accepted"]<=1)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("receiver",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if trial.digest(trial.HERE/"beat-protocol.md")!=PROTOCOL:
        raise ValueError("temporal protocol changed")
    cases={}
    with TemporaryDirectory() as tmp:
        for name,path in (("float","work/evs_gcc_independent/EVS_cod"),("fixed","work/dec02-spectrum/independent/fixed-src/EVS_cod")):
            cases[name]=controls(trial.ROOT/path,Path(tmp))
            print(name,cases[name]["correct_nonzero"],cases[name]["tested_nonzero"],flush=True)
    receiver=json.loads((args.receiver/"report.json").read_bytes())
    projection=args.receiver/receiver["direct_slots"]["file"]
    air=radio(projection)
    out=dict(protocol_sha256=PROTOCOL,code_sha256=trial.digest(Path(__file__)),stimulus_code_sha256=trial.digest(trial.HERE/"measure.py"),
             source_iq_sha256=trial.digest(Path(receiver["source"])),projection_sha256=trial.digest(projection),
             synthetic=cases,radio=air,passed=all(r["passed"] for r in cases.values()) and air["passed"])
    with args.output.open("x") as f:
        f.write(json.dumps(out,indent=2,allow_nan=False)+"\n")
