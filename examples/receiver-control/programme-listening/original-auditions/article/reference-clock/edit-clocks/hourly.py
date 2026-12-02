"""Check the article's sole shared landmark against the same station at other hours."""
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

from edits import HERE, RATE, ROOT, feature_scores, levels, sha, source

MEDIA=ROOT/"work/dec02-spectrum/original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"

def measurement(y,level,ref,archive,expected,base):
    start=round((expected-base)*50)
    grid=feature_scores(level[:,:199],ref)
    left=max(0,start-300)
    right=min(len(grid),start+301)
    pick=left+int(np.argmax(grid[left:right]))
    chips=[]
    for i in range(4):
        values=feature_scores(level[:,50*i:50*i+49],ref)
        chips.append(float(values[pick+50*i]))
    filt=butter(4,[150,3700],btype="bandpass",fs=RATE,output="sos")
    x=sosfiltfilt(filt,y)[:RATE]
    b=sosfiltfilt(filt,archive)
    first=round((expected-base-.6)*RATE); last=first+round(1.2*RATE)
    signal=b[first:last+RATE]
    p=np.r_[0.,np.cumsum(signal**2)]
    corr=fftconvolve(signal,x[::-1],"valid")/np.sqrt(np.maximum(1e-12,np.dot(x,x)*(p[RATE:]-p[:-RATE])))
    k=int(np.argmax(abs(corr)))
    return dict(envelope=float(grid[pick]),envelope_start_s=base+.02*pick,chips=chips,
                waveform=float(corr[k]),waveform_start_s=base+(k+first)/RATE)

def main():
    prior=json.loads((HERE.parent/"archive.json").read_bytes())
    origin=prior["candidates"]["stream"][0]["wave"]["fitted"]["archive_origin_s"]+24
    queries={k:source(k)[0][24*RATE:28*RATE] for k in ("stream","receiver")}
    query_levels={k:levels(x) for k,x in queries.items()}
    rows=[]
    for d in range(-23,24):
        t=origin+d*3600
        start=t-8
        if start<0 or start+22>prior["archive_seconds"]:
            continue
        raw=subprocess.check_output(["ffmpeg","-v","error","-ss",str(start),"-i",MEDIA,"-t","22","-ac","1","-ar",str(RATE),"-f","f32le","-"])
        x=np.frombuffer(raw,"<f4")
        ref=levels(x)
        rows.append(dict(hour_delta=d,**{k:measurement(q,query_levels[k],ref,x,t-(.24 if k=="receiver" else 0),start)
                                         for k,q in queries.items()}))
    result=dict(protocol=sha((HERE/"hourly-protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                prior=sha((HERE.parent/"archive.json").read_bytes()),hours=rows)
    print([(r["hour_delta"],round(r["stream"]["envelope"],2),round(r["receiver"]["envelope"],2),round(r["receiver"]["waveform"],2)) for r in rows])
    (HERE/"hourly.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
