"""Compare the two fixed archive passages against one another, with displaced times."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import correlate

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import acoustic

REG="aadab51b62f1af7969aaf3d2a6fc66ea68a1b3d6ea524c1aea2d34109d537c60"
SOURCE="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
A,B=64551.35,56563.75
SR=12000
CELL=600
STEP=1365/11025
DELAY=28666/11025
ZERO=627964279
SHIFTS=(0,-60,-15,-5,5,15,60,311)


def readpcm(path,start,duration):
    output=subprocess.run(["ffmpeg","-nostdin","-v","error","-ss",f"{start:.3f}","-i",str(path),
        "-t",f"{duration:.3f}","-map","0:a:0","-ac","1","-ar","12000","-f","s16le","pipe:1"],
        check=True,stdout=subprocess.PIPE).stdout
    samples=np.frombuffer(output,"<i2")
    if len(samples)!=round(duration*SR):
        raise ValueError("Archive excerpt length differs from its registered media clock")
    pcm=samples.astype(float)/32768
    active=np.mean(pcm.reshape(-1,CELL)**2,axis=1)>10**(-55/10)
    envelope,valid,_=acoustic.features(pcm,SR)
    return pcm,active,envelope,valid


def corr(a,b):
    a=a-a.mean(axis=0)
    b=b-b.mean(axis=0)
    den=np.sqrt((a*a).sum(axis=0)*(b*b).sum(axis=0))
    return np.divide((a*b).sum(axis=0),den,out=np.zeros_like(den),where=den>0)


def near(x,y,active):
    radius=round(.3*SR)
    a=x[radius:-radius]
    m=active[radius:-radius].astype(float)
    if m.sum()<10:
        return None
    a=(a-np.average(a,weights=m))*m
    num=correlate(y,a,mode="valid",method="fft")
    sums=correlate(y,m,mode="valid",method="fft")
    sums2=correlate(y*y,m,mode="valid",method="fft")
    den=np.sqrt(np.maximum(0,sums2-sums*sums/m.sum())*np.dot(a,a))
    r=np.divide(num,den,out=np.zeros_like(num),where=den>1e-12)
    i=int(np.abs(r).argmax())
    return dict(shift_b_samples=i-radius,shift_b_seconds=(i-radius)/SR,correlation=float(r[i]))


def metric(first,second,reference,start,length,d):
    ia=round((1+start)*SR)
    ib=round((61+start+d)*SR)
    n=round(length*SR)
    x,y=first[0][ia:ia+n],second[0][ib:ib+n]
    ca,cb=ia//CELL,ib//CELL
    nc=n//CELL
    active=first[1][ca:ca+nc]&second[1][cb:cb+nc]
    useful=np.repeat(active,CELL)
    envmask=active[:-1] & first[3][ca:ca+nc-1] & second[3][cb:cb+nc-1]
    e1,e2=first[2][ca:ca+nc-1][envmask],second[2][cb:cb+nc-1][envmask]
    env=corr(e1,e2) if len(e1)>=2 else None
    i,j=round((A+start)/STEP),round((B+start+d)/STEP)
    count=max(0,int(np.floor((length-DELAY)/STEP)))
    u,v=reference[i:i+count],reference[j:j+count]
    retain=(u!=ZERO)&(v!=ZERO)
    u,v=u[retain],v[retain]
    unique=(len(np.unique(u)),len(np.unique(v)))
    eligible=len(u)>=max(12,.6*count) and min(unique)>=4
    bits=len(u)*32
    diff=int(np.bitwise_count(u^v).sum())
    return dict(active_cells=int(active.sum()),cells=nc,envelope_cells=int(envmask.sum()),
         active_fraction=float(active.mean()),pcm=float(corr(x[useful],y[useful])) if useful.any() else None,
         near_sample_diagnostic=near(x,y,useful),envelope_by_band=env.tolist() if env is not None else None,
         envelope=float(env.mean()) if env is not None else None,codes=count,valid_pairs=len(u),distinct=unique,
         differing_bits=diff,bits=bits,bit_error=diff/bits if bits else None,
         eligible=bool(eligible and active.mean()>=.6 and env is not None))


def main():
    if acoustic.digest(HERE/"protocol.md")!=REG:
        raise ValueError("Registration changed")
    source=acoustic.ARCHIVE/"kcbs2.2026-11-15.04_15_01.complete.m4a"
    if acoustic.digest(source)!=SOURCE:
        raise ValueError("Full archive differs")
    path=acoustic.ARCHIVE/"full-day-fingerprint/daily-codes.npy"
    previous=json.loads((HERE.parent/"full-day-fingerprint/profile-seal.json").read_text())
    if acoustic.digest(path)!=previous["daily_codes"] or previous["archive_sha256"]!=SOURCE:
        raise ValueError("Prior continuous reference codes differ")
    reference=np.load(path,mmap_mode="r")
    first=readpcm(source,A-1,198.8)
    second=readpcm(source,B-61,569.8)
    # Check clock, PCM sign and the complete workflow's positive and displacement responses.
    probe=first[0][SR:11*SR]
    m=np.ones(len(probe),bool)
    shifted=np.roll(probe,137)
    verification=near(probe,shifted,m)
    if abs(float(corr(probe,probe))-1)>1e-10 or verification["shift_b_samples"]!=137 or verification["correlation"]<.99999:
        raise ValueError("Signed-correlation lag control failed")
    panels={}
    for duration in (10,20):
        tab=[]
        for t in range(0,197,duration):
            length=min(duration,196.8-t)
            tests={str(d):metric(first,second,reference,t,length,d) for d in SHIFTS}
            primary=tests["0"]
            alternatives=[m for k,m in tests.items() if k!="0" and m["eligible"]]
            fp_margin=min(m["bit_error"] for m in alternatives)-primary["bit_error"] if alternatives and primary["eligible"] else None
            env_margin=primary["envelope"]-max(m["envelope"] for m in alternatives) if alternatives and primary["eligible"] else None
            passes=(fp_margin is not None and primary["bit_error"]<=.18 and fp_margin>=.05
                    and primary["envelope"]>=.60 and env_margin>=.15)
            tab.append(dict(start=t,seconds=length,fingerprint_margin=fp_margin,envelope_margin=env_margin,
                            fixed_clock_repeat=bool(passes),signed_confirmation=bool(passes and primary["pcm"]>=.5),
                            times=tests))
        panels[str(duration)]=tab
    sustained=[]
    for i,row in enumerate(panels["20"]):
        children=panels["10"][2*i:2*i+2]
        if row["fixed_clock_repeat"] and len(children)==2 and all(r["fixed_clock_repeat"] for r in children):
            sustained.append([row["start"],row["start"]+row["seconds"]])
    acoustic.record(HERE/"results.json",dict(protocol=REG,code=acoustic.digest(Path(__file__)),archive_sha256=SOURCE,
        daily_reference_codes=previous["daily_codes"],origins=[A,B],sample_rate=SR,near_sample_control=verification,
        panels=panels,sustained_intervals=sustained,sustained_seconds=sum(b-a for a,b in sustained)))


if __name__=="__main__":
    main()
