"""Score disjoint held chips after training piecewise clocks on the other chips."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from register import INPUT,RATE,ROOT,feature_scores,levels,sha,source

EDIT=(30,40,20,30,0,10,60,70)
HOP_S=.02
TOOL=ROOT/"work/evs_gcc_independent"

def stock():
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",INPUT/"stream.mp3","-ac","1","-ar","32000","-f","f32le","-"])
    x=np.frombuffer(raw,"<f4")[:80*32000].astype(float)
    gain=.5/abs(x).max()
    pcm=np.rint(x*32768*gain).astype("<i2")
    with TemporaryDirectory() as t:
        f=Path(t)
        pcm.tofile(f/"in.pcm")
        subprocess.run([TOOL/"EVS_cod","-q","-max_band","SWB","13200","32",f/"in.pcm",f/"bits.192"],capture_output=True,check=True)
        subprocess.run([TOOL/"EVS_dec","-q","32",f/"bits.192",f/"out.pcm"],capture_output=True,check=True)
        bits=(f/"bits.192").read_bytes()
        y=np.fromfile(f/"out.pcm","<i2")
    assert len(y)==len(pcm) and len(bits)==4000*266*2
    result=dict(gain=float(gain),input_pcm=sha(pcm.tobytes()),g192=sha(bits),decoded=sha(y.tobytes()),
                encoder=sha((TOOL/"EVS_cod").read_bytes()),decoder=sha((TOOL/"EVS_dec").read_bytes()))
    return resample_poly(y.astype(float)/32768,3,8),result


def panel_grid(query,reference):
    chips=[]
    for second in range(80):
        first=second*50
        chips.append(feature_scores(query[:,first:first+49],reference))
    # Last time step of the last 1 s chip's 40 ms window ends exactly 10 s after origin.
    length=min(len(chips[k])-50*(k%10) for k in range(80))
    return [(np.mean([chips[start+j][j*50:j*50+length] for j in range(parity,10,2)],0))
            for start in range(0,80,10) for parity in (0,1)]


def path(discovery):
    n=len(discovery[0])
    positions=np.arange(n)
    prev=discovery[0].copy()
    history=[]
    for new in discovery[1:]:
        global_best=int(prev.argmax())
        score=np.full(n,prev[global_best]-.10)
        back=np.full(n,global_best,dtype=int)
        for d in range(500-8,500+9):
            i=positions[d:]
            better=prev[:-d]>score[d:]
            score[i[better]]=prev[i[better]-d]
            back[i[better]]=i[better]-d
        history.append(back)
        prev=score+new
    j=int(prev.argmax())
    selected=[j]
    for b in reversed(history):
        j=int(b[j]); selected.append(j)
    return selected[::-1]


def assessment(discovery,held,index,step):
    delta=abs(np.arange(len(held))-index)*step
    other=delta>1
    j,k=int(discovery.argmax()),int(held.argmax())
    d,h=float(discovery[index]),float(held[index])
    dm,hm=float(d-discovery[other].max()),float(h-held[other].max())
    return dict(origin_s=float(index*step),discovery=d,held=h,discovery_best_s=j*step,held_best_s=k*step,
                discovery_margin=dm,held_margin=hm,
                qualifies=min(d,h)>=.2 and abs(k-index)*step<=.20000001 and min(dm,hm)>=.08)


def compare(ref,q):
    curves=panel_grid(levels(q),ref)
    d,h=curves[::2],curves[1::2]
    route=path(d)
    return [dict(start_s=i*10,path=assessment(d[i],h[i],j,HOP_S),
                 unrestricted=assessment(d[i],h[i],int(d[i].argmax()),HOP_S)) for i,j in enumerate(route)]


def main():
    s,_=source("stream")
    rx,_=source("receiver")
    good,stock_receipt=stock()
    ref=levels(s)
    edited=np.concatenate([good[t*RATE:(t+10)*RATE] for t in EDIT])
    scores={}
    for k,q,times in (("stock",good,range(0,80,10)),("edited_stock",edited,EDIT),("receiver",rx,None)):
        rows=compare(ref,q)
        if times is not None:
            for r,t in zip(rows,times,strict=True):
                r["expected_s"]=t
                r["sensitivity_passed"]=r["path"]["qualifies"] and abs(t-r["path"]["origin_s"])<=.2000001
        scores[k]=rows
        print(k,[(r["start_s"],r["path"]["origin_s"],round(r["path"]["held"],2),r["path"]["qualifies"]) for r in rows])
    report=dict(protocol=sha((HERE/"protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                sources=sha((HERE.parent/"results.json").read_bytes()),stock=stock_receipt,scores=scores)
    (HERE/"edits.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
