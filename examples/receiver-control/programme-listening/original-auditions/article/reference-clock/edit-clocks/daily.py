"""Register disjoint external audio chips against the entire independently archived day."""
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

from edits import HERE,RATE,ROOT,assessment,sha,source

OLD=HERE.parents[2]/"nov15-reference"
sys.path.insert(0,str(OLD))
from acoustic import features

REF=ROOT/"work/dec02-spectrum/original-nov15-comparison/full-day/levels.npy"
MEDIA=ROOT/"work/dec02-spectrum/original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
NHOP=19
STEP=.05


class StationArchive:
    def __init__(self,path):
        values=np.load(path,mmap_mode="r")
        self.bands=np.ascontiguousarray(values.T)
        self.norms=[]
        for band in self.bands:
            def totals(x):
                c=np.r_[0,np.cumsum(x,dtype=float)]
                return c[NHOP:]-c[:-NHOP]
            var=np.maximum(totals(band.astype(float)**2)-totals(band)**2/NHOP,0.)
            self.norms.append(np.sqrt(var).astype("f"))
        self.length=len(self.norms[0])-9*20

    def scan(self,pcm):
        table=[np.zeros(self.length,dtype="f") for _ in range(2)]
        for j in range(10):
            q,valid,_=features(pcm[j*RATE:(j+1)*RATE],RATE)
            assert q.shape==(NHOP,7) and valid.all()
            q=(q-q.mean(0)).T.astype("f")
            corr=np.zeros(self.length,"f")
            count=np.zeros(self.length,"u1")
            sl=slice(20*j,20*j+self.length)
            for query,band,norm in zip(q,self.bands,self.norms,strict=True):
                x_norm=float(np.linalg.norm(query))
                if x_norm<1e-4:
                    continue
                m=norm[sl]>1e-4
                local=np.correlate(band[20*j:20*j+self.length+NHOP-1],query,mode="valid")
                corr+=np.divide(local,x_norm*norm[sl],out=np.zeros_like(local),where=m)
                count+=m
            table[j%2]+=np.divide(corr,count,out=np.zeros_like(corr),where=count>0)/5
        return table

def wave(query,t0):
    lo=max(0,t0-1)
    y=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-ss",str(lo),"-i",MEDIA,"-t","12",
                    "-ac","1","-ar",str(RATE),"-f","f32le","-"]),"<f4")
    filt=butter(4,[150,3700],btype="bandpass",fs=RATE,output="sos")
    x=sosfiltfilt(filt,query)[round(3.5*RATE):round(6.5*RATE)]
    y=sosfiltfilt(filt,y)
    nominal=round((t0+3.5-lo)*RATE)
    start=nominal-round(.6*RATE)
    area=y[start:nominal+len(x)+round(.6*RATE)]
    energy=np.r_[0.,np.cumsum(area**2)]
    corr=fftconvolve(area,x[::-1],mode="valid")/np.sqrt(np.maximum(1e-12,np.dot(x,x)*(energy[len(x):]-energy[:-len(x)])))
    j=int(np.argmax(abs(corr)))
    r=float(corr[j])
    rival=float(np.max(abs(corr[abs(np.arange(len(corr))-j)>.08*RATE])))
    return dict(r=r,rival=rival,origin_s=lo+(j+start)/RATE-3.5,passed=abs(r)>=.35 and abs(r)-rival>=.12)

def main():
    rt=json.loads((OLD/"full-day-acoustics/archive.json").read_bytes())
    with REF.open("rb") as f:
        assert file_digest(f,"sha256").hexdigest()==rt["sha256"]
    prior=json.loads((HERE.parent/"archive.json").read_bytes())
    archive_start=prior["candidates"]["stream"][0]["wave"]["fitted"]["archive_origin_s"]
    ref=StationArchive(REF)
    scores={}
    for k in ("stream","receiver"):
        pcm,_=source(k)
        rows=[]
        for t in range(0,80,10):
            query=pcm[t*RATE:(t+10)*RATE]
            even,odd=ref.scan(query)
            best=int(even.argmax())
            val=assessment(even,odd,best,STEP)
            baseline=int(round((archive_start+t)/STEP))
            at=assessment(even,odd,baseline,STEP)
            data=dict(start_s=t,placements=len(even),selected=val,at_stream=at)
            if val["qualifies"]:
                data["wave"]=wave(query,val["origin_s"])
            rows.append(data)
            print(k,t,val["origin_s"],round(val["discovery"],3),round(val["held"],3),val["qualifies"],
                  round(at["discovery"],3),round(at["held"],3),flush=True)
        scores[k]=rows
    report=dict(protocol=sha((HERE/"protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                sources=sha((HERE.parent/"results.json").read_bytes()),prior=sha((HERE.parent/"archive.json").read_bytes()),
                archive_feature_sha256=rt["sha256"],archive_sha256=rt["source_sha256"],scores=scores)
    (HERE/"daily.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
