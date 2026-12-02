"""Select spaced archive speech excerpts without reading any held IQ or AM."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/".git").is_dir())
FIELD = ROOT/"work/dec02-spectrum"
OUT = FIELD/"station-adaptation"
DAY = FIELD/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"
PIN = "993b0ce8dfb289f2800a157b37e5b847772efc50226a58c73f856a48f9f3a299"
PIN15 = "53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
AC = ROOT/"examples/dec01/direct-acoustics"
SPARSE = FIELD/"march-signon/references"


def digest(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def save(p, row):
    p.write_text(json.dumps(row,indent=2,allow_nan=False,ensure_ascii=False)+"\n")


def load(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pcm(path, t):
    cmd = ["ffmpeg","-nostdin","-v","error","-ss",str(t),"-i",str(path),"-t","24","-ac","1","-ar","32000","-f","s16le","-"]
    p = subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    assert not p.stderr and len(p.stdout) == 24*32000*2
    return np.frombuffer(p.stdout,"<i2")


def spectra(wave):
    x = wave.astype(float).reshape(-1,3200)
    s = abs(np.fft.rfft(x * np.hanning(3200),axis=1))**2
    f = np.fft.rfftfreq(3200,1/32000)
    edges = np.geomspace(100,6400,13)
    bins = np.column_stack([10*np.log10(1 + s[:,(f>=a)&(f<b)].mean(axis=1)) for a,b in zip(edges,edges[1:])])
    return np.diff(bins,axis=0)


def similarity(a,b):
    result = []
    for shift in range(-30,31):
        i,j = max(shift,0),max(-shift,0)
        n = len(a)-abs(shift)
        x,y = a[i:i+n].ravel(),b[j:j+n].ravel()
        denom = np.linalg.norm(x)*np.linalg.norm(y)
        result.append(float(x@y/denom) if denom>0 else 0.)
    return max(result)


def sparse_has(path,t,intervals):
    cmd = ["ffprobe","-v","error","-select_streams","a:0","-show_entries","packet=pts_time,pos,size",
           "-read_intervals",f"{t-2}%+28","-of","json",str(path)]
    records = json.loads(subprocess.check_output(cmd))["packets"]
    return (len(records)>500 and float(records[0]["pts_time"])<=t and float(records[-1]["pts_time"])>=t+24
            and all(any(a<=int(r["pos"]) and int(r["pos"])+int(r["size"])<=b for a,b in intervals) for r in records))


def screen():
    assert digest(HERE/"protocol.md")==PIN and digest(DAY)==PIN15
    sys.path.append(str(FIELD/"open-speech/python"))
    v=load("station_pinned_vosk",AC/"open-korean-recognition/recognize.py")
    model_path=FIELD/"open-speech/vosk-model-small-ko-0.22"
    v.model_check(model_path)
    v.SetLogLevel(-1)
    model=v.Model(str(model_path))
    ref=load("station_archive_ranges",ROOT/"examples/receiver-control/repeated-programme/archive_audio.py")
    trials, selected, fingerprints = [], [], []
    def test(path,day,t,role):
        wave=pcm(path,t)
        model_pcm=np.clip(np.rint(resample_poly(wave.astype(float),1,2)),-32768,32767).astype("<i2")
        rec=v.KaldiRecognizer(model,16000)
        rec.SetWords(True)
        words=[]
        for i in range(0,len(model_pcm),4000):
            if rec.AcceptWaveform(model_pcm[i:i+4000].tobytes()):
                words.extend(json.loads(rec.Result()).get("result",[]))
        words.extend(json.loads(rec.FinalResult()).get("result",[]))
        keep=[w for w in words if w["conf"]>=.75 and re.fullmatch("[가-힣]{2,}",w["word"])]
        distinct=len({w["word"] for w in keep})
        quarters=len({int((w["start"]+w["end"])/12) for w in keep})
        fingerprint=spectra(wave)
        clone=max((similarity(fingerprint,h) for h in fingerprints),default=0)
        ok=distinct>=6 and quarters>=3 and clone<.70
        info=dict(day=day,t=t,role=role,words=len(keep),types=distinct,quarters=quarters,
                  comparison_max=clone,pcm=hashlib.sha256(wave.tobytes()).hexdigest(),accepted=ok)
        trials.append(info)
        if ok:
            selected.append(info)
            fingerprints.append(fingerprint)
        print(day,t,role,distinct,quarters,ok,flush=True)
        return ok
    def count(role):
        return sum(r["role"]==role for r in selected)
    for offset in (0,510):
        if offset and count("train")>=6 and count("nov15-validation")>=2:
            break
        for i in range(45):
            t=1020+1800*i+offset
            if any(abs(t-u)<624 for u in (56563.75,64551.35)):
                continue
            hold=i%4==3
            role="nov15-validation" if hold else "train"
            if count(role)<(3 if hold else 8):
                test(DAY,15,t,role)
            if count("train")==8 and count("nov15-validation")==3:
                break
    more={}
    for day in (19,20):
        source,meta=ref.get_source(str(day),SPARSE,False)
        more[day]=meta
        for t in (180,300,420,540,660,780,900,1020,2790,2820):
            if sparse_has(source,t,((0,10500001),(24000000,32000001))) and test(source,day,t,f"nov{day}-validation"):
                break
    save(HERE/"screen.json",dict(protocol=PIN,code=digest(Path(__file__)),source=PIN15,
         vosk=v.ZIP_SHA,dated_sparse=more,selected=selected,trials=trials))
    assert count("train")>=2


if __name__=="__main__":
    screen()
