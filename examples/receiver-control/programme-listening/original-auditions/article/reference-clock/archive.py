"""Compare only the article MP3 fingerprints against the signed full-day station archive."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

from register import HERE, INPUT, RATE, source, sha

DAY = HERE.parents[1] / "nov15-reference/full-day-fingerprint"
sys.path.insert(0,str(DAY))
from scan import ARCHIVE, OUT, fp, profiles

def best_peaks(errors, step, bits):
    remaining = np.ones(len(errors),dtype=bool)
    picks = []
    while remaining.any():
        allowed = np.flatnonzero(remaining)
        j = int(allowed[np.argmin(errors[allowed])])
        error = int(errors[j])
        if len(picks)>=2 and error>bits*.25:
            break
        picks.append(dict(index=j, stream_s=j*step, errors=error, rate=error/bits))
        remaining[max(0,j-int(20/step)):j+int(20/step)+1] = False
    return picks


def physical(data, origin, archive):
    base=max(0,origin-3)
    raw=subprocess.check_output(["ffmpeg","-v","error","-ss",f"{base:.8f}","-i",archive,"-t","87","-ac","1",
                                 "-ar",str(RATE),"-f","f32le","-acodec","pcm_f32le","-"])
    band=butter(4,[150,3700],btype="bandpass",fs=RATE,output="sos")
    a=sosfiltfilt(band,data)
    b=sosfiltfilt(band,np.frombuffer(raw,"<f4"))
    n=3*RATE
    search=[]
    for i in range(0,77,4):
        x=a[round((i+.5)*RATE):round((i+.5)*RATE)+n]
        nominal=round((origin+i+.5-base)*RATE)
        first=max(0,nominal-round(.6*RATE))
        y=b[first:nominal+round(.6*RATE)+n]
        p=np.r_[0,np.cumsum(y*y)]
        norm=np.sqrt(np.maximum((p[n:]-p[:-n])*np.dot(x,x),1e-15))
        corr=fftconvolve(y,x[::-1],"valid")/norm
        j=int(np.argmax(abs(corr)))
        r=float(corr[j])
        rival=float(np.max(abs(corr[abs(np.arange(len(corr))-j)>.08*RATE])))
        t=base+(j+first)/RATE-.5
        search.append(dict(article_s=i,archive_s=t,r=r,rival_abs=rival,qualifies=abs(r)>=.4 and abs(r)-rival>=.12))
    fit=[row for j,row in enumerate(search) if j%2==0 and row["qualifies"]]
    model=None
    if len(fit)>=2:
        x=np.array([r["article_s"]+2 for r in fit]);y=np.array([r["archive_s"]-r["article_s"] for r in fit])
        slope,offset=np.polyfit(x,y,1)
        model=dict(archive_origin_s=float(offset),clock_ppm=float(slope*1e6),max_fit_error_s=float(max(abs(y-offset-slope*x))))
        for r in search:
            r["clock_residual_s"]=float(r["archive_s"]-r["article_s"]-offset-slope*(r["article_s"]+2))
    return dict(fitted=model,anchors=search)


def main():
    receipt=json.loads((DAY/"profile-seal.json").read_bytes())
    codes=fp.checked(OUT/"daily-codes.npy",receipt["daily_codes"])
    ref=np.load(codes,allow_pickle=False)
    step=fp.clock()["step_seconds"]
    queries={}
    pcm={}
    for k in ("stream","receiver"):
        pcm[k],_=source(k)
        queries[k]=fp.fingerprint(path=INPUT/(k+".mp3"))
        for t in (0,20,40,60):
            queries[f"{k}-{t}"]=fp.fingerprint(samples=32768*pcm[k][t*RATE:(t+20)*RATE],sr=RATE)
    found=profiles(ref,queries)
    out={}
    for k, q in queries.items():
        errors=found[k]
        peaks=best_peaks(errors,step,32*len(q))
        for row in peaks:
            ix=row["index"]
            direct=np.bitwise_count(q^ref[ix:ix+len(q)]).sum()
            assert int(direct)==row["errors"]
        out[k]=dict(bits=32*len(q),placements=len(errors),peaks=peaks,
                    qualified=peaks[0]["rate"]<=.25 and peaks[1]["rate"]-peaks[0]["rate"]>=.03)
    align={}
    for k in pcm:
        source_origins=[]
        for peak in out[k]["peaks"]:
            if peak["rate"]>.25:
                continue
            checks=[]
            for t in (0,20,40,60):
                row=out[f"{k}-{t}"]
                checks.append(any(abs(p["stream_s"]-t-peak["stream_s"])<=1 and p["rate"]<=.25
                                  for p in row["peaks"]))
            if sum(checks)>=2:
                source_origins.append(dict(origin=peak["stream_s"],agrees=checks,
                    wave=physical(pcm[k],peak["stream_s"],fp.checked(ARCHIVE,receipt["archive_sha256"]))))
        align[k]=source_origins
    result=dict(protocol=sha((HERE/"landmark-protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                signed_codes=receipt["daily_codes"],archive_sha256=receipt["archive_sha256"],archive=ARCHIVE.name,
                archive_seconds=receipt["duration_seconds"],chromaprint=fp.clock(),scores=out,candidates=align)
    (HERE/"archive.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    for k,r in out.items():
        print(k,[(round(p["stream_s"],3),round(p["rate"],4)) for p in r["peaks"][:3]],r["qualified"])
    print({k:[x["wave"]["fitted"] for x in v] for k,v in align.items()})

if __name__=="__main__":
    main()
