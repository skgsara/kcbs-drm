"""Registered, mask-aware, eight-band comparison on native 20 ms coordinates."""
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path
import subprocess

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import resample_poly
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/"work/dec02-spectrum/march-signon"
LISTEN=WORK/"listen"
BASE=25463983*60
WIDTH=256
EDGES=(150,300,500,750,1000,1400,2000,2800,3600)
PROTO="f5a095cacfb4b66a8f25110b76e1209a4cae687392e0c504abb74b817a07f38e"
CONTROL="c88ac16e85e06796fb31457c29265d8a1ee68b64e2c0a2db0de00227dbd6a860"


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def reference(path, rate=12800, duration=None):
    cmd=["ffmpeg","-nostdin","-loglevel","error","-i",str(path)]
    if duration is not None:
        cmd.extend(["-t",str(duration)])
    proc=subprocess.run([*cmd,"-vn","-ac","1","-ar",str(rate),"-f","f32le","pipe:1"],
                        stdout=subprocess.PIPE,check=True)
    return np.frombuffer(proc.stdout,"<f4").astype(float)


def features(wave, mask=None):
    """At hop center i+.5 frames use [i-1,i+2); do not cross a reception gap."""
    frames=len(wave)//WIDTH
    trimmed=np.asarray(wave,dtype=float)[:frames*WIDTH]
    if mask is None:
        mask=np.ones(frames,bool)
    if mask.shape!=(frames,): raise ValueError("invalid input coverage")
    valid=np.zeros(frames,bool)
    valid[1:-1]=mask[:-2]&mask[1:-1]&mask[2:]
    energy=np.zeros((frames,len(EDGES)-1),float)
    view=np.lib.stride_tricks.sliding_window_view(trimmed,3*WIDTH)[::WIDTH]
    hz=np.fft.rfftfreq(3*WIDTH,1/12800)
    idx=[(hz>=lo)&(hz<hi) for lo,hi in zip(EDGES,EDGES[1:])]
    for i in range(0,len(view),512):
        spec=np.abs(rfft(view[i:i+512]*np.hanning(3*WIDTH),axis=1))**2
        block=energy[i+1:i+1+len(spec)]
        for b,keep in enumerate(idx):
            block[:,b]=10*np.log10(1e-12+spec[:,keep].mean(axis=1))
    return energy, valid


def sums(x, length):
    acc=np.concatenate((np.zeros_like(x[:1]),np.cumsum(x,axis=0)),axis=0)
    return acc[length:]-acc[:-length]


class Scorer:
    def __init__(self, features, valid, n):
        x=features.copy()
        mask=valid.astype(float)
        x-=x[valid].mean(axis=0)
        x*=mask[:,None]
        self.n=n
        self.length=next_fast_len(len(x)+n-1)
        self.nstarts=len(x)-n+1
        self.count=sums(mask,n).astype(int)
        self.denom=np.maximum(self.count[:,None],1)
        self.sx=sums(x,n)
        self.vx=np.maximum(0,sums(x*x,n)-self.sx**2/self.denom)
        self.fx=rfft(x,self.length,axis=0)
        self.fm=rfft(mask,self.length)[:,None]
        self.allowed=self.count>=int(np.ceil(.8*n))

    def corr(self, ft, values):
        result=irfft(ft*rfft(values[::-1],self.length,axis=0),self.length,axis=0)
        return result[self.n-1:self.n-1+self.nstarts]

    def apply(self, fragment):
        y=fragment-fragment.mean(axis=0)
        sy=self.corr(self.fm,y)
        vy=np.maximum(0,self.corr(self.fm,y*y)-sy*sy/self.denom)
        cross=self.corr(self.fx,y)-self.sx*sy/self.denom
        den=np.sqrt(self.vx*vy)
        coeff=np.divide(cross,den,out=np.zeros_like(cross),where=den>1e-5*self.count[:,None])
        score=np.mean(coeff,axis=1)
        score[~self.allowed]=-np.inf
        return score


def load_radio():
    report=read(LISTEN/"report.json")
    first=min(r["first_native_tick"]*20+r["first_slot"] for r in report["music"]["files"])
    end=max(r["first_native_tick"]*20+r["first_slot"]+r["timeline_slots"] for r in report["music"]["files"])
    start=min(BASE,first)
    grid=np.zeros((end-start,640),np.float32)
    valid=np.zeros(end-start,bool)
    for f in report["music"]["files"]:
        path=LISTEN/f["file"]
        if digest(path)!=f["sha256"]: raise ValueError("stale music WAV")
        rate,w=wavfile.read(path)
        if rate!=32000 or w.dtype!=np.int16 or w.size!=640*f["timeline_slots"]: raise ValueError("invalid receiver WAV")
        at=f["first_native_tick"]*20+f["first_slot"]-start
        array=w.reshape(-1,640)
        for begin,count in f["received_ranges"]:
            sel=slice(at+begin,at+begin+count)
            if valid[sel].any(): raise ValueError("overlapping receiver output files")
            grid[sel]=array[begin:begin+count].astype(float)/32768.0
            valid[sel]=True
    # Resample each valid contiguous run separately. Invalid input slots remain
    # silent and are masked before any window can contribute to matching.
    audio=np.zeros((len(grid),WIDTH),np.float32)
    transitions=np.flatnonzero(np.diff(np.r_[False,valid,False]))
    for left,right in transitions.reshape(-1,2):
        audio[left:right]=resample_poly(grid[left:right].ravel(),2,5).reshape(-1,WIDTH)
    return report,start,audio.ravel(),valid


def freeze():
    if digest(HERE/"protocol.md")!=PROTO or digest(HERE/"controls.md")!=CONTROL:
        raise ValueError("unregistered search")
    report,start,audio,received=load_radio()
    radio=read(LISTEN/report["receiver_report"])
    assert digest(LISTEN/report["receiver_report"])==report["receiver_report_sha256"]
    assert report["iq_sha256"]=="11b057d569cfc2e803d6bf1799c99f12693f56aa36cf7bb47d09a47267633beb"
    proj=LISTEN/"radio"/radio["diversity"]["direct_slots"]["file"]
    with np.load(proj,allow_pickle=False) as z:
        direct=np.arange(33)%3!=1
        m=z["direct_octet_mask"]
        rr,ss=np.nonzero(m[:,:,direct].all(axis=2))
        native=20*z["ticks"][rr].astype(np.int64)+ss
        if np.any(np.diff(native)<=0):raise ValueError("unordered projection")
        np.testing.assert_array_equal(np.flatnonzero(received)+start,native)
    x,valid=features(audio,received)
    dest=WORK/"frozen.npz"
    np.savez_compressed(dest,features=x,valid=valid,received=received,native_origin=np.int64(start))
    exposure=[]
    for a in range(220*50,len(x)+start-BASE,60*50):
        b=min(a+60*50,len(x)+start-BASE)
        sel=slice(a+BASE-start,b+BASE-start)
        exposure.append(dict(relative_seconds=[a/50,b/50],slots=b-a,
                             received_words=int(received[sel].sum()),three_word_windows=int(valid[sel].sum())))
    summary=dict(protocol_sha256=PROTO,controls_sha256=CONTROL,iq_sha256=report["iq_sha256"],
                 iq_samples=radio["consumed_sample_pairs"],services=radio["services"],
                 verified_complete_words=report["verified_audio_words"],projection_sha256=digest(proj),
                 listen_report_sha256=digest(LISTEN/"report.json"),native_report_sha256=report["receiver_report_sha256"],
                 wav_sha256={k:{r["file"]:r["sha256"] for r in report[k]["files"]} for k in ("music","speech")},
                 frozen_sha256=digest(dest),native_origin=start,first_received=int(native[0]),last_received=int(native[-1]),
                 received_words=len(native),post_tone_exposure=exposure)
    save(WORK/"frozen.json",summary)
    save(HERE/"reception.json",summary)


if __name__=="__main__":
    freeze()
