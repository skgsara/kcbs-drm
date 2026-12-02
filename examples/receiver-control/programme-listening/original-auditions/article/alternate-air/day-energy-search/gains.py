"""Measure direct ACELP joint pitch gain against clean waveform periodicity at fixed nominations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

import numpy as np
from scipy.fft import rfft,irfft,next_fast_len

from cache import ARCHIVE,HERE,ROOT,digest
from search import CLEAN,NATIVE,ORIGIN,SPEAKERS,dump
from corroborate import load_audio
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gains import joint_gains

RATE=12800

def periodicity(audio,seconds):
    x=np.r_[audio[0],audio[1:]-.7*audio[:-1]]
    times=np.rint(seconds*RATE).astype(int)-128
    valid=(times>=196)&(times+256<=len(x))
    out=np.full(len(times),np.nan)
    ix=np.flatnonzero(valid)
    windows=np.lib.stride_tricks.sliding_window_view(x,452)
    fft_size=next_fast_len(452+256-1)
    for a in range(0,len(ix),256):
        use=ix[a:a+256]
        y=windows[times[use]-196]
        q=y[:,-256:]-y[:,-256:].mean(1)[:,None]
        corr=irfft(rfft(y,fft_size)*rfft(q[:,::-1],fft_size),fft_size)[:,255:420]
        sums=np.pad(np.cumsum(y,axis=1),((0,0),(1,0)))
        sq=np.pad(np.cumsum(y*y,axis=1),((0,0),(1,0)))
        total=sums[:,256:421]-sums[:,:165]
        var=sq[:,256:421]-sq[:,:165]-total*total/256
        norm=np.sqrt(np.maximum(var,0)*(q*q).sum(1)[:,None])
        out[use]=np.max(np.divide(corr,norm,out=np.zeros_like(corr),where=norm>1e-9),axis=1)
    return out

def observations(words,mask,positions):
    energy,_=scaled_innovation_energy(words,mask)
    gains=joint_gains(words,mask)[1]
    usable=np.isfinite(gains)&(energy>=0)[:,None]
    rows,sub=np.nonzero(usable)
    mode=words[rows,0]>>2
    bin4=energy[rows]//np.where(mode==20,4,8)
    strata=((mode.astype(int)*4+sub)*4+bin4)
    return positions[rows],sub,gains[rows,sub].astype(float),strata

def native():
    with np.load(NATIVE,allow_pickle=False) as z:
        pos=(20*z["ticks"].astype("i8")[:,None]+np.arange(20)-2580295440).ravel()
        return observations(z["direct_octets"].reshape(-1,33),z["direct_octet_mask"].reshape(-1,33),pos)

def control(k):
    f=CLEAN/k/"source.wav"
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",f,"-t","12","-ac","1","-ar","32000","-f","f32le","-"])
    x=np.frombuffer(raw,"<f4").astype(float)
    pcm=np.rint(x*.5/np.max(abs(x))*32768).astype("<i2")
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        pcm.tofile(d/"x.pcm")
        subprocess.run([ROOT/"work/evs_gcc_independent/EVS_cod","-q","-max_band","SWB","13200","32",d/"x.pcm",d/"bits"],capture_output=True,check=True)
        bits=np.fromfile(d/"bits","<u2").reshape(-1,266)
    assert np.all(bits[:,:2]==[0x6b21,264]) and np.isin(bits[:,2:],(0x7f,0x81)).all()
    words=np.packbits(bits[:,2:]==0x81,axis=1)
    return observations(words,np.ones_like(words,dtype=bool),np.arange(len(words)))

def pooled(x,y,strata,words):
    ok=np.isfinite(y)
    for k in np.unique(strata):
        m=(strata==k)&ok
        if m.sum()<2:
            ok[m]=False
    if not ok.any():
        return dict(words=0,subframes=0,r=None)
    a=x[ok].copy();b=y[ok].copy();c=strata[ok]
    for k in np.unique(c):
        m=c==k
        a[m]-=a[m].mean();b[m]-=b[m].mean()
    den=np.linalg.norm(a)*np.linalg.norm(b)
    return dict(words=len(np.unique(words[ok])),subframes=len(a),r=float(a@b/den) if den>1e-9 else None)

def evaluate(obs,start,stop,targets,aligned=False):
    word,sf,gain,strata=obs
    use=(word>=round(start*50))&(word<round(stop*50))
    word,sf,gain,strata=[a[use] for a in (word,sf,gain,strata)]
    t=word/50+sf*.005+.0025-start
    found={}
    for label,(signal,offset,repeat) in targets.items():
        where=offset+((t%12) if repeat else t)
        found[label]=pooled(gain,periodicity(signal,where),strata,word)
    ordered=found["ordered"]
    others={k:v["r"] for k,v in found.items() if k!="ordered" and v["r"] is not None}
    best=max(others,key=others.get) if others else None
    margin=ordered["r"]-others[best] if best and ordered["r"] is not None else None
    passed=margin is not None and ordered["words"]>=50 and ordered["r"]>=.15 and margin>=.05
    return dict(scores=found,rival=best,margin=margin,passes=passed)

def main():
    data=json.loads((HERE/"discovery.json").read_bytes())
    speakers={k:(np.tile(load_audio(CLEAN/k/"source.wav",0,12),4),12.,True) for k in SPEAKERS}
    positives={}
    for k in SPEAKERS:
        targets={n:x for n,x in speakers.items() if n!=k}
        positives[k]=evaluate(control(k),0,12,{"ordered":speakers[k],**targets})
    passed=sum(x["passes"] for x in positives.values())>=2
    native_fields=native()
    stages={}
    for group,rows in [(k,data[k]) for k in ("calibration","prospective")]:
        scored=[]
        for r in rows:
            if not r["eligible"]: continue
            a,b=r["start"],r["end"]
            candidates={r["held_strongest"]["archive_s"]}
            if group=="calibration": candidates.add(ORIGIN+a)
            for loc in sorted(candidates):
                start=max(0.,loc-12)
                clip=load_audio(ARCHIVE,start,b-a+24)
                targets={"ordered":(clip,loc-start,False),**speakers}
                for shift in (-10,-5,-2,2,5,10):
                    targets[str(shift)]=(clip,loc-start+shift,False)
                result=evaluate(native_fields,a,b,targets)
                scored.append(dict(start=a,end=b,archive_s=loc,**result))
        stages[group]=scored
    out=dict(protocol=digest(HERE/"gain-protocol.md"),script=digest(Path(__file__)),discovery=digest(HERE/"discovery.json"),
             stock_controls=positives,control_pass=passed,**stages)
    print("stock",[(k,v["scores"]["ordered"],v["margin"],v["passes"]) for k,v in positives.items()],flush=True)
    dump(HERE/"gain-check.json",out)

if __name__=="__main__":
    main()
