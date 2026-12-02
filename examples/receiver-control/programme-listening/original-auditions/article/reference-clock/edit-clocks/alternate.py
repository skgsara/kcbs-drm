import json
from pathlib import Path
import subprocess
import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

from edits import HERE, RATE, ROOT, levels, sha, source

MEDIA=ROOT/"work/dec02-spectrum/original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
ORIGIN=31485.70
PHASES=((0,24),(24,28),(28,60),(0,60),(60,70),(70,80))
SHIFTS=(0,-5,-1,1,5)
BAND=butter(4,[150,3700],btype="bandpass",fs=RATE,output="sos")

def corr(a,b):
    x=a-a.mean(1,keepdims=True)
    y=b-b.mean(1,keepdims=True)
    px=np.sum(x*x,1);py=np.sum(y*y,1)
    m=(px>len(a.T)*.01)&(py>len(a.T)*.01)
    return float(np.mean(np.sum(x[m]*y[m],1)/np.sqrt(px[m]*py[m]))) if m.sum()>=6 else -1.

def peak(a,b,start):
    j=round(start*RATE)
    pad=round(.08*RATE)
    signal=b[j-pad:j+len(a)+pad]
    en=np.r_[0.,np.cumsum(signal**2)]
    curve=fftconvolve(signal,a[::-1],"valid")/np.sqrt(np.maximum(1e-12,np.dot(a,a)*(en[len(a):]-en[:-len(a)])))
    ix=int(np.argmax(abs(curve)))
    return dict(r=float(curve[ix]),delay_s=(ix-pad)/RATE)

def main():
    rx,_=source("receiver")
    q=levels(rx)
    a=sosfiltfilt(BAND,rx)
    prior=json.loads((HERE.parent/"archive.json").read_bytes())
    candidates={}
    for hour in range(-23,24):
        t=ORIGIN+3600*hour
        if t<8 or t+88>prior["archive_seconds"]:
            continue
        packet=subprocess.check_output(["ffmpeg","-v","error","-ss",str(t-8),"-i",MEDIA,"-t","96","-ac","1","-ar",str(RATE),"-f","f32le","-"])
        x=np.frombuffer(packet,"<f4")
        lv=levels(x)
        b=sosfiltfilt(BAND,x)
        shifts={}
        for shift in SHIFTS if hour==0 else (0,):
            vals=[]
            for s in range(0,80,2):
                offset=round((s+8+shift)*50)
                vals.append(corr(q[:,50*s:50*s+99],lv[:,offset:offset+99]))
            peaks=[peak(a[s*RATE:(s+1)*RATE],b,s+8+shift) for s in range(80)]
            phases={f"{lo}-{hi}":float(np.mean(vals[lo//2:hi//2])) for lo,hi in PHASES}
            shifts[str(shift)]=dict(chips=vals,means=phases,wave=peaks)
        candidates[str(hour)]=shifts
    baseline=candidates["0"]["0"]
    held={}
    for lo,hi in PHASES:
        key=f"{lo}-{hi}"
        value=baseline["means"][key]
        other=max((r["0"]["means"][key],int(k)) for k,r in candidates.items() if k!="0")
        displaced=max((r["means"][key],int(k)) for k,r in candidates["0"].items() if k!="0")
        held[key]=dict(correlation=value,other=other,shift=displaced,passes=value>=.2 and value-max(other[0],displaced[0])>=.08)
    physical=[]
    for s,r in enumerate(baseline["wave"]):
        other,h=max((abs(p["0"]["wave"][s]["r"]),int(k)) for k,p in candidates.items() if k!="0")
        wrong,d=max((abs(p["wave"][s]["r"]),int(k)) for k,p in candidates["0"].items() if k!="0")
        keep=abs(r["r"])>=.35 and abs(r["r"])-max(other,wrong)>=.12
        physical.append(dict(start_s=s,**r,rival_hour=h,rival_abs=other,displaced_s=d,displaced_abs=wrong,passes=keep))
    # All hour-phase summaries retained; keep cross-hour chip maxima and nominal-hour chips rather than all waveforms.
    result=dict(protocol=sha((HERE/"alternate-protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                discovery=sha((HERE/"daily.json").read_bytes()),origin=ORIGIN,held=held,wave=physical,
                hourly={k:{d:p["means"] for d,p in v.items()} for k,v in candidates.items()},
                nominated_hour_modulation=baseline["chips"])
    print(held)
    print("Physical chips",[(r["start_s"],r["r"],r["delay_s"]) for r in physical if r["passes"]])
    (HERE/"alternate.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
