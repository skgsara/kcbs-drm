"""Confirm a two-song finding by acoustic changes, then export its held archive time."""
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal
from scipy.io import wavfile

from prepare import HERE,OUT,fp,read,source

RATE=8000
HOP=160


def decode(path,start,duration):
    if start<0:
        raise ValueError("Archive interval starts before the source")
    pcm=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror","-ss",f"{start:.9f}","-i",path,
             "-t",f"{duration:.9f}","-map","0:a:0","-ac","1","-ar",str(RATE),"-f","s16le","-"])
    if len(pcm)!=2*round(duration*RATE):
        raise ValueError("Incomplete comparison window")
    return np.frombuffer(pcm,"<i2")


def features(x):
    windows=np.lib.stride_tricks.sliding_window_view(x,320)[::HOP]*np.hanning(320)
    power=np.abs(np.fft.rfft(windows,axis=1))**2
    freq=np.fft.rfftfreq(320,1/RATE)
    bins=np.geomspace(180,3350,13)
    return np.column_stack([np.log1p(power[:,(freq>=a)&(freq<b)].mean(axis=1)) for a,b in zip(bins,bins[1:])])


def corr(a,b):
    a=a-a.mean(axis=0); b=b-b.mean(axis=0)
    return float(np.sum(a*b)/max(np.linalg.norm(a)*np.linalg.norm(b),1e-20))


def compare(ref,archive,a,b,t):
    x=decode(ref,a,b-a)
    y=decode(archive,t+a-.8,b-a+1.6)
    e,f=features(x),features(y)
    measured=[]
    for j in range(len(f)-len(e)+1):
        v=f[j:j+len(e)]
        envelope=corr(e,v)
        change=corr(np.diff(e,axis=0),np.diff(v,axis=0))
        measured.append((.5*(envelope+change),envelope,change,(j-40)*.02))
    score,envelope,change,d= max(measured)
    u=y[round((.8+d)*RATE):round((.8+d)*RATE)+len(x)]
    sos=signal.butter(4,[200,3300],btype="bandpass",fs=RATE,output="sos")
    r=signal.sosfilt(sos,x); h=signal.sosfilt(sos,u)
    wave=signal.correlate(h,r,mode="full",method="fft")/max(1e-10,np.linalg.norm(h)*np.linalg.norm(r))
    center=len(x)-1
    return dict(avg=score,envelope=envelope,spectral_change=change,seconds=d,
                peak_abs_waveform_correlation_within_20ms=float(np.max(abs(wave[center-160:center+161]))),
                reference_pcm=sha256(x.tobytes()).hexdigest(),archive_pcm=sha256(y.tobytes()).hexdigest())


def main():
    r=read(HERE/"results.json")
    pair=r["accepted_clock"]
    if pair is None:
        fp.write(HERE/"confirmation.json",dict(source=fp.digest(HERE/"results.json"),code=fp.digest(Path(__file__)),
             protocol=fp.digest(HERE/"acoustic-gate.md"),
                 pair=None,qualified_speech_seconds=0,reason="Registered two-performance same-clock gate unavailable"))
        return
    stamp,found=pair
    path=source(stamp)
    controls={}
    for k,key,windows in (("170940","duet",((24,34),(36,46))),("173139","solo",((183,207),(223,247)))):
        ref=fp.sources()[k]
        rows=[]
        for a,b in windows:
            correct=compare(ref,path,a,b,found[key])
            wrong=[compare(ref,path,a,b,found[key]+off)["avg"] for off in (-30,30)]
            rows.append(dict(interval=[a,b],proper=correct,wrong_30=wrong,
                             qualified=correct["envelope"]>=.55 and correct["spectral_change"]>=.25 and correct["avg"]>max(wrong)+.12))
        controls[key]=rows
    accepted=all(e["qualified"] for v in controls.values() for e in v)
    held={}
    if accepted:
        for name,t,dur in (("weak",found["duet"]-544.05,49.60),
                           ("solo160",found["solo"]+147.95+160,19),
                           ("solo210",found["solo"]+147.95+210,19)):
            data=decode(path,t,dur)
            file=OUT/(name+"-predicted-archive.wav")
            wavfile.write(file,RATE,data)
            held[name]=dict(archive_start=t,duration=dur,pcm=sha256(data.tobytes()).hexdigest(),wav=fp.digest(file))
    fp.write(HERE/"confirmation.json",dict(source=fp.digest(HERE/"results.json"),code=fp.digest(Path(__file__)),
             protocol=fp.digest(HERE/"acoustic-gate.md"),
             pair=found,acoustic_controls=controls,acoustically_confirmed=accepted,predicted_held=held))


if __name__=="__main__":
    main()
